#!/usr/bin/env python3
"""Auditable pinned fetchngs controller with v0.4 readiness, v0.5 lifecycle, and v0.6 recovery."""

from __future__ import annotations

import argparse, csv, ctypes, errno, hashlib, json, os, pathlib, platform, re, shutil, subprocess, sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import SimpleNamespace

from delivery_core import (RECONCILIATION_FIELDS, SCHEMA, GateError, artifact_reconciliation_rows,
                           canonical_project_files, complete_delivered_srrs, expected_file_facts, expansion_gate,
                           parse_resolved_sets, read_expected_artifacts, reconcile_files,
                           validate_approved, write_execution_input)
from run_summary import PRODUCT_VERSION, write_run_summary
from run_topology import delivery_completeness_rows, write_delivery_completeness
from v04_readiness import build_sample_readiness, write_sample_readiness
from snapshot_lifecycle import (SNAPSHOT_COMPARISON_FIELDS, SNAPSHOT_IDENTITY_FIELDS,
                                LifecycleError, accepted_payload_digest, classify_candidate, compare_scope,
                                current_scope, discover_prior_candidates, discover_resumable_candidates, new_occurrence_id,
                                requalify_inherited_artifacts, select_prior_head, snapshot_identity_row,
                                utc_now as lifecycle_utc, write_snapshot_comparison, write_snapshot_identity,
                                validate_recovery_manifest, select_resumable_candidate)

SUCCESS, STOPPED, FAILURE = "SUCCESS", "STOPPED_FOR_REVIEW", "FAILURE"
EXIT_CODES = {SUCCESS: 0, STOPPED: 2, FAILURE: 1}
WORKFLOW_SCHEMA = "0.6.0-dev"


def _dependency_manifest_path(root=None):
    configured = os.environ.get("SOP_GEO_002_PRODUCT_ROOT", "")
    base = pathlib.Path(configured) if configured else pathlib.Path(root or pathlib.Path(__file__).resolve().parents[1])
    candidate = base / "config" / "product_dependencies.tsv"
    if not candidate.is_file() and (base / "releases").is_dir():
        active = os.environ.get("SOP_GEO_002_ACTIVE_RELEASE", "")
        if not active:
            manifest = base / "INSTALL_MANIFEST.json"
            if manifest.is_file():
                try: active = json.loads(manifest.read_text(encoding="utf-8")).get("active_release", "")
                except (OSError, json.JSONDecodeError): active = ""
        if active:
            candidate = base / "releases" / active / "config" / "product_dependencies.tsv"
    return candidate


def _product_platform():
    machine = platform.machine().lower()
    if sys.platform.startswith("linux") and machine in {"x86_64", "amd64"}:
        return "linux-x86_64"
    if sys.platform == "darwin" and machine in {"arm64", "aarch64"}:
        return "darwin-arm64"
    return f"unsupported-{sys.platform}-{machine}"


def _wget_version_is_compatible(version, constraint):
    match = re.fullmatch(r">=([0-9]+\.[0-9]+\.[0-9]+),<([0-9]+\.[0-9]+(?:\.[0-9]+)?)", constraint)
    if not match or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        return False
    parts = lambda value: tuple(int(part) for part in value.split(".")) + (0,) * (3 - len(value.split(".")))
    return parts(match.group(1)) <= parts(version) < parts(match.group(2))


def load_dependency_records(root=None):
    """Load this host's rows from the single product-owned dependency record."""
    path = _dependency_manifest_path(root)
    if not path.is_file():
        raise RuntimeError("PRODUCT_DEPENDENCY_MANIFEST_MISSING")
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    rows = [row for row in rows if row.get("platform") == _product_platform()]
    if len({row.get("component", "") for row in rows}) != len(rows):
        raise RuntimeError("PRODUCT_DEPENDENCY_MANIFEST_DUPLICATE_COMPONENT")
    return rows


def load_dependency_expectations(root=None):
    """Load runtime pins from the single product-owned dependency record."""
    rows = load_dependency_records(root)
    values = {}
    component_keys = {"R": "r", "GEOquery": "geoquery", "Biobase": "biobase", "Python": "python", "Java": "java", "Conda": "conda", "Nextflow": "nextflow", "fetchngs": "fetchngs", "GNU-coreutils": "coreutils", "GNU-wget": "wget", "fetchngs_commit": "fetchngs_commit"}
    for row in rows:
        component = row.get("component", "")
        if component in component_keys:
            values[component_keys[component]] = row.get("version", "")
    required = {"nextflow", "java", "conda", "python", "r", "geoquery", "biobase", "coreutils", "wget", "fetchngs", "fetchngs_commit"}
    if set(values) != required or any(not values[key] for key in required):
        raise RuntimeError("PRODUCT_DEPENDENCY_MANIFEST_INCOMPLETE")
    return values


EXPECTED = load_dependency_expectations()
PHASE_II_MAX_SRRS = 8
PHASE_II_MAX_FASTQS = 16
PHASE_II_MAX_BYTES = 10 * 1024**3
PROCEED_HANDOFF_NAME = ".proceed_handoff"
INVOCATION_OWNERSHIP_MARKER_NAME = ".sop_geo_002_invocation_owner"


def java_home(tool_root):
    tool_root=pathlib.Path(tool_root)
    fixture_home=tool_root/"java-env"
    if (fixture_home/"bin/java").is_file():
        return fixture_home
    darwin_home=tool_root/"lib/jvm"
    return darwin_home if (darwin_home/"bin/java").is_file() else tool_root


def java_executable(tool_root):
    return java_home(tool_root)/"bin/java"


def emit_stage(description):
    """Emit the small human-facing progress surface used by the routine path."""
    print(f"[STAGE] {description}", file=sys.stderr, flush=True)


def toolchain_parameter_hash():
    payload = {"toolchain": EXPECTED, "profile": "conda", "download_method": "ftp", "max_memory": "12.GB", "nextflow_resume_policy": "CONTROLLER_ONLY"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class ReviewStop(Exception):
    def __init__(self, reasons, negative=None, file_rows=None): super().__init__(";".join(reasons)); self.reasons=reasons; self.negative=negative or []; self.file_rows=file_rows or []


class TechnicalFailure(Exception):
    def __init__(self, reasons, observations=None, file_rows=None): super().__init__(";".join(reasons)); self.reasons=reasons; self.observations=observations or []; self.file_rows=file_rows or []


class AtomicRenameError(OSError):
    def __init__(self, reason, source, target, error_number):
        super().__init__(error_number, f"{reason}: {source} -> {target}")
        self.reason=reason


def atomic_rename_noreplace(source, target):
    """Atomically move source to an absent target on supported platforms."""
    source=pathlib.Path(source); target=pathlib.Path(target)
    try:
        libc=ctypes.CDLL(None,use_errno=True)
        machine=platform.machine().lower()
        if sys.platform.startswith("linux"):
            rename=libc.renameat2
            rename.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
            rename.restype=ctypes.c_int
            result=rename(-100,os.fsencode(source),-100,os.fsencode(target),1)
        elif sys.platform == "darwin" and machine in {"arm64", "aarch64"}:
            rename=libc.renamex_np
            rename.argtypes=(ctypes.c_char_p,ctypes.c_char_p,ctypes.c_uint)
            rename.restype=ctypes.c_int
            result=rename(os.fsencode(source),os.fsencode(target),0x00000004)
        else:
            raise AtomicRenameError("ATOMIC_NOREPLACE_UNAVAILABLE",source,target,errno.ENOSYS)
    except (AttributeError, OSError) as error:
        raise AtomicRenameError("ATOMIC_NOREPLACE_UNAVAILABLE",source,target,errno.ENOSYS) from error
    if result==0: return
    error_number=ctypes.get_errno()
    reason={errno.EEXIST:"PUBLICATION_TARGET_EXISTS",errno.EXDEV:"PUBLICATION_CROSS_FILESYSTEM",errno.ENOSYS:"ATOMIC_NOREPLACE_UNAVAILABLE",errno.EINVAL:"ATOMIC_NOREPLACE_UNAVAILABLE"}.get(error_number,"PUBLICATION_RENAME_FAILED")
    raise AtomicRenameError(reason,source,target,error_number)


@dataclass
class Context:
    gse: str; identity: pathlib.Path; candidate: pathlib.Path; work: pathlib.Path; formal: pathlib.Path; project: pathlib.Path; tool_root: pathlib.Path
    metadata: pathlib.Path | None = None; authorized: bool = False
    stages: dict = field(default_factory=lambda:{"identity_state":SUCCESS,"preflight_state":"NOT_STARTED","authorization_state":"NOT_STARTED","download_state":"NOT_STARTED","reconciliation_state":"NOT_STARTED","publication_state":"NOT_STARTED"})
    start: str = ""; preflight_exit: str = ""; download_exit: str = ""; approved: dict | None = None; observations: list = field(default_factory=list); input_hash: str = ""; preflight_resolved: list = field(default_factory=list); full_resolved: list = field(default_factory=list)
    expected_rows: list = field(default_factory=list); expected_hash: str = ""; publication_srrs: list = field(default_factory=list); audit_file_rows: list = field(default_factory=list); attempts: list = field(default_factory=list)
    formal_root: pathlib.Path | None = None; lifecycle_current: dict = field(default_factory=dict); lifecycle_prior: dict | None = None
    lifecycle_candidates: list = field(default_factory=list); lifecycle_rows: list = field(default_factory=list); lifecycle_decision: dict = field(default_factory=dict)
    comparison_id: str = ""; observation_id: str = ""; snapshot_id: str = ""; delta_srrs: list = field(default_factory=list)
    inherited_rows: list = field(default_factory=list); execution_input_path: pathlib.Path | None = None
    physical_execution_mode: str = ""; physical_execution_input_hash: str = ""; physical_execution_checksum_path: pathlib.Path | None = None
    operation_occurrence_id: str = ""; checkpoint_stage: str = ""; checkpoint_utc: str = ""
    original_authorization_source: str = ""; active_attempt: str = ""; last_attempt: str = ""
    last_failure_code: str = ""; last_failure_evidence_ref: str = ""; resume_mode: bool = False
    runtime_root: pathlib.Path | None = None; cache_root: pathlib.Path | None = None
    authorization_handoff: pathlib.Path | None = None; authorization_requested: bool = False


def utc(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def file_hash(path, algorithm="sha256"):
    digest=hashlib.new(algorithm)
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""): digest.update(block)
    return digest.hexdigest()


def tree_file_bytes(root):
    root=pathlib.Path(root)
    if not root.is_dir() or root.is_symlink():
        return 0
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file() and not path.is_symlink())


def write_execution_checksum(path):
    path = pathlib.Path(path)
    digest = file_hash(path)
    checksum_path = path.with_suffix(".sha256")
    temporary = checksum_path.with_name(checksum_path.name + ".tmp")
    temporary.write_text(f"{digest}  {path.name}\n", encoding="ascii", newline="\n")
    temporary.replace(checksum_path)
    return checksum_path, digest


def verify_execution_evidence(root, mode, expected_hash):
    if mode != "ADDITIVE_DELTA":
        return
    root = pathlib.Path(root) / "09_manifest"
    input_path = root / "additive_execution_input.csv"
    checksum_path = root / "additive_execution_input.sha256"
    if not input_path.is_file() or not checksum_path.is_file():
        raise TechnicalFailure(["PHYSICAL_EXECUTION_INPUT_RETENTION_FAILED"])
    tokens = checksum_path.read_text(encoding="ascii").strip().split()
    if len(tokens) != 2 or tokens[1] != input_path.name or tokens[0] != expected_hash or file_hash(input_path) != expected_hash:
        raise TechnicalFailure(["PHYSICAL_EXECUTION_INPUT_RETENTION_FAILED"])


def validate_proceed_handoff(ctx):
    """Validate the launcher's transient Proceed handoff without authorizing it alone."""
    handoff = pathlib.Path(ctx.authorization_handoff or "")
    expected = ctx.candidate / PROCEED_HANDOFF_NAME
    if handoff != expected or handoff.is_symlink() or not handoff.is_file():
        raise TechnicalFailure(["PROCEED_HANDOFF_INVALID"])
    candidate_prefix = f".{ctx.gse}.candidate."
    if not ctx.candidate.name.startswith(candidate_prefix):
        raise TechnicalFailure(["PROCEED_HANDOFF_INVALID"])
    run_identifier = ctx.candidate.name[len(candidate_prefix):]
    if not run_identifier:
        raise TechnicalFailure(["PROCEED_HANDOFF_INVALID"])
    try:
        values = {}
        for line in handoff.read_text(encoding="ascii").splitlines():
            key, separator, value = line.partition("=")
            if not separator or key in values:
                raise ValueError
            values[key] = value
    except (OSError, UnicodeError, ValueError) as error:
        raise TechnicalFailure(["PROCEED_HANDOFF_INVALID"]) from error
    required = {
        "schema": "SOP_GEO_002_PROCEED_HANDOFF_V0.7",
        "gse_accession": ctx.gse,
        "candidate": str(ctx.candidate),
        "run_identifier": run_identifier,
    }
    if any(values.get(key) != value for key, value in required.items()) or not values.get("token"):
        raise TechnicalFailure(["PROCEED_HANDOFF_INVALID"])
    ctx.authorization_requested = True
    ctx.original_authorization_source = "Proceed"
def write_tsv(path, fields, rows):
    path=pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True); temporary=path.with_name(path.name+".tmp")
    with temporary.open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fields,delimiter="\t",lineterminator="\n",extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    temporary.replace(path)
def read_tsv(path):
        with pathlib.Path(path).open(encoding="utf-8",newline="") as handle: return list(csv.DictReader(handle,delimiter="\t"))
def copytree_contents(source,destination):
    destination.mkdir(parents=True,exist_ok=True)
    for child in pathlib.Path(source).iterdir():
        target=destination/child.name
        if child.is_dir(): shutil.copytree(child,target,dirs_exist_ok=True)
        else: shutil.copy2(child,target)


def _relative_to_occurrence(ctx, path):
    if not path:
        return ""
    try:
        return str(pathlib.Path(path).resolve().relative_to(ctx.candidate.parent.resolve()))
    except ValueError:
        return str(pathlib.Path(path).resolve())


def _workflow_record(ctx, top, reasons=()):
    """Build the operational recovery projection from current controller facts."""
    selected_hash = ctx.lifecycle_current.get("selected_gsm_set_sha256", "")
    identity_hash = ctx.lifecycle_current.get("identity_scope_sha256", "")
    physical_input = pathlib.Path(ctx.execution_input_path) if ctx.execution_input_path else None
    physical_hash = ctx.physical_execution_input_hash or (file_hash(physical_input) if physical_input and physical_input.is_file() else "")
    complete_srrs = complete_delivered_srrs(ctx.approved["srrs"], ctx.audit_file_rows or []) if ctx.approved else []
    selected_gsms = ctx.lifecycle_current.get("selected_gsms", [])
    return {
        "schema_version": WORKFLOW_SCHEMA, "gse_accession": ctx.gse, "run_identifier": ctx.candidate.name,
        "run_mode": "RESUME" if ctx.resume_mode else "AUTHORIZED_DELIVERY", "start_utc": ctx.start,
        "end_utc": utc(), **ctx.stages, "download_authorized": str(ctx.authorized).upper(),
        "approved_srr_count": len(ctx.approved["srrs"]) if ctx.approved else 0,
        "preflight_resolved_srr_count": len(ctx.preflight_resolved), "full_resolved_srr_count": len(ctx.full_resolved),
        "delivered_srr_count": len(complete_srrs), "publication_approved_srr_count": len(ctx.publication_srrs),
        "selected_gsm_count": len(selected_gsms), "expected_artifact_hash": ctx.expected_hash,
        "delivery_completeness": "", "acquisition_attempt_count": len(ctx.attempts),
        "acquisition_attempts_json": json.dumps(ctx.attempts, sort_keys=True, separators=(",", ":")),
        "attempt_history_json": json.dumps(ctx.attempts, sort_keys=True, separators=(",", ":")),
        "expected_file_count": len(ctx.expected_rows), "delivered_file_count": sum(row.get("state") == "DELIVERED" for row in ctx.audit_file_rows),
        "expected_bytes": sum(int(item.get("expected_bytes", 0) or 0) for item in ctx.expected_rows),
        "delivered_bytes": sum(int(item.get("actual_bytes", 0) or 0) for item in ctx.audit_file_rows if item.get("state") == "DELIVERED"),
        "preflight_exit_code": ctx.preflight_exit, "download_exit_code": ctx.download_exit,
        "top_level_result": top, "failure_stage": next((name for name, value in ctx.stages.items() if value in {FAILURE, STOPPED}), ""),
        "reason_codes": ";".join(sorted(set(reasons))), "candidate_relative_path": _relative_to_occurrence(ctx, ctx.candidate),
        "work_relative_path": _relative_to_occurrence(ctx, ctx.work), "formal_relative_path": _relative_to_occurrence(ctx, ctx.formal),
        "archive_change_class": ctx.lifecycle_decision.get("change_class", ""), "acquisition_action": ctx.lifecycle_decision.get("action", ""),
        "previous_snapshot_id": (ctx.lifecycle_prior or {}).get("snapshot_id", ""), "snapshot_id": ctx.snapshot_id,
        "snapshot_comparison_id": ctx.comparison_id, "physical_execution_mode": ctx.physical_execution_mode,
        "physical_execution_input_file": physical_input.name if physical_input else "",
        "physical_execution_input_sha256": physical_hash,
        # v0.6 recovery facts.  They extend workflow_manifest.tsv only.
        "operation_occurrence_id": ctx.operation_occurrence_id or ctx.observation_id,
        "observation_id": ctx.observation_id, "comparison_id": ctx.comparison_id,
        "checkpoint_stage": ctx.checkpoint_stage, "checkpoint_utc": ctx.checkpoint_utc or utc(),
        "original_authorization_source": ctx.original_authorization_source or ("--execute-download" if ctx.authorized else ""),
        "original_acquisition_authorization": str(ctx.authorized).upper(),
        "selected_gsm_set_sha256": selected_hash, "identity_scope_sha256": identity_hash,
        "approved_srrs_sha256": ctx.approved.get("sha256", "") if ctx.approved else "",
        "expected_artifacts_sha256": ctx.expected_hash,
        "toolchain_parameter_sha256": toolchain_parameter_hash(),
        "full_execution_input_sha256": ctx.input_hash, "physical_input_sha256": physical_hash,
        "max_acquisition_attempts": "3", "active_attempt": ctx.active_attempt, "last_attempt": ctx.last_attempt,
        "owned_work_root_relative_path": _relative_to_occurrence(ctx, ctx.work),
        "owned_runtime_root_relative_path": _relative_to_occurrence(ctx, ctx.runtime_root),
        "owned_cache_root_relative_path": _relative_to_occurrence(ctx, ctx.cache_root),
        "terminal_record_state": "COMPLETE" if ctx.checkpoint_stage in {"TERMINAL_RECORDS_COMPLETE", "PUBLICATION_READY", "ACCEPTED_FORMAL_CLOSE"} else "IN_PROGRESS",
        "formal_publication_state": ctx.stages.get("publication_state", "NOT_STARTED"),
        "last_failure_code": ctx.last_failure_code, "last_failure_evidence_ref": ctx.last_failure_evidence_ref,
    }


def write_workflow_checkpoint(ctx, stage, top=FAILURE, reasons=()):
    """Atomically persist a recoverable checkpoint before/after material transitions."""
    ctx.checkpoint_stage = stage
    ctx.checkpoint_utc = utc()
    manifests = ctx.candidate / "09_manifest"
    manifests.mkdir(parents=True, exist_ok=True)
    row = _workflow_record(ctx, top, reasons)
    write_tsv(manifests / "workflow_manifest.tsv", sorted(row), [row])


def lifecycle_formal_root(ctx):
    configured = ctx.formal_root or pathlib.Path(os.environ.get("SOP_GEO_002_FORMAL_ROOT", pathlib.Path.home() / "Lab_Project/Public_GEO_RNAseq_FASTQ"))
    root = pathlib.Path(configured).expanduser().resolve()
    formal = pathlib.Path(ctx.formal).resolve()
    try:
        formal.relative_to(root)
    except ValueError:
        # Tests and explicit non-formal output roots remain safe: discovery is
        # bounded to the configured root, while the requested target is still
        # protected by the atomic no-replace gate.
        pass
    return root


def read_identity_scope(ctx):
    return current_scope(ctx.gse, ctx.identity, ctx.metadata, ctx.audit_file_rows)


class CommandRunner:
    def run(self, command, env, cwd, stdout_path, stderr_path):
        stdout_path.parent.mkdir(parents=True,exist_ok=True); start=utc()
        with stdout_path.open("wb") as out, stderr_path.open("wb") as err: code=subprocess.run(command,cwd=cwd,env=env,stdout=out,stderr=err,check=False).returncode
        return start,utc(),code
    def probe(self, command, env, cwd):
        result=subprocess.run(command,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)
        return result.returncode,result.stdout.strip()


def observed_version(label, expected, executable, command, pattern, runner, env, cwd):
    code,raw=runner.probe(command,env,cwd); match=re.search(pattern,raw)
    observed=match.group(1) if match else "UNPARSED"
    row={"schema_version":SCHEMA,"component":label,"expected":expected,"observed":observed,"executable_path":str(pathlib.Path(executable).resolve()),"probe_exit_code":code,"sanitized_raw_evidence":raw[:500].replace("\t"," ").replace("\n"," | ")}
    return row


def probe_runtime(ctx, runner, env):
    runtime_bin=ctx.tool_root/"java-env/bin"
    if not runtime_bin.is_dir(): runtime_bin=ctx.tool_root/"bin"
    nextflow=ctx.tool_root/"nextflow"; conda=pathlib.Path(shutil.which("conda",path=env.get("PATH")) or "")
    executables={"nextflow":nextflow,"java":java_executable(ctx.tool_root),"date":runtime_bin/"date","conda":conda,"python":pathlib.Path(sys.executable)}
    if any(not path.is_file() for path in executables.values()): raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"])
    if "NXF_SYNTAX_PARSER" in env: raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"])
    rows=[]; mismatch=False
    rows.append(observed_version("nextflow",EXPECTED["nextflow"],nextflow,[nextflow,"-version"],r"version\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("java",EXPECTED["java"],executables["java"],[executables["java"],"-version"],r'version "([0-9.]+)',runner,env,ctx.work))
    rows.append(observed_version("conda",EXPECTED["conda"],conda,[conda,"--version"],r"conda\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("python",EXPECTED["python"],executables["python"],[executables["python"],"--version"],r"Python\s+([0-9.]+)",runner,env,ctx.work))
    rows.append(observed_version("coreutils",EXPECTED["coreutils"],executables["date"],[executables["date"],"--version"],r"coreutils\)\s+([0-9.]+)",runner,env,ctx.work))
    mismatch=any(row["probe_exit_code"] or row["observed"]!=row["expected"] for row in rows)
    code,millis=runner.probe([executables["date"],"+%s%3N"],env,ctx.work)
    rows.append({"schema_version":SCHEMA,"component":"date_milliseconds","expected":"13_DIGITS","observed":millis,"executable_path":str(executables["date"].resolve()),"probe_exit_code":code,"sanitized_raw_evidence":millis})
    mismatch=mismatch or bool(code) or not bool(re.fullmatch(r"[0-9]{13}",millis))
    passed={"r":os.environ.get("SOP_GEO_002_R_VERSION",""),"geoquery":os.environ.get("SOP_GEO_002_GEOQUERY_VERSION",""),"biobase":os.environ.get("SOP_GEO_002_BIOBASE_VERSION","")}
    for name,value in passed.items():
        rows.append({"schema_version":SCHEMA,"component":name,"expected":EXPECTED[name],"observed":value,"executable_path":"R_UNIFIED_ENTRY","probe_exit_code":0,"sanitized_raw_evidence":value})
        mismatch=mismatch or value != EXPECTED[name]
    if mismatch: raise TechnicalFailure(["RUNTIME_VERSION_MISMATCH"],rows)
    asset=pathlib.Path(env["NXF_HOME"])/"assets/nf-core/fetchngs"
    commit_marker=asset/".sop_geo_002_fetchngs_commit"
    if commit_marker.is_file():
        version_command=[str(nextflow),"run",str(asset),"-profile","conda","--version"]
        commit_code,commit=0,commit_marker.read_text(encoding="ascii").strip()
        commit_evidence=commit_marker
    else:
        version_command=[str(nextflow),"run","nf-core/fetchngs","-r",EXPECTED["fetchngs"],"-profile","conda","--version"]
        commit_code,commit=runner.probe(["git","-C",str(asset),"rev-parse","HEAD"],env,ctx.work)
        commit_evidence=asset/".git"
    code,raw=runner.probe(version_command,env,ctx.work)
    version_match=re.search(r"fetchngs\s+v([0-9]+(?:\.[0-9]+)+)",raw,re.I)
    observed=version_match.group(1) if version_match else "UNPARSED"
    rows.append({"schema_version":SCHEMA,"component":"fetchngs","expected":EXPECTED["fetchngs"],"observed":observed,"executable_path":str(asset),"probe_exit_code":code,"sanitized_raw_evidence":raw[:500].replace("\n"," | ")})
    rows.append({"schema_version":SCHEMA,"component":"fetchngs_commit","expected":EXPECTED["fetchngs_commit"],"observed":commit,"executable_path":str(commit_evidence),"probe_exit_code":commit_code,"sanitized_raw_evidence":commit})
    if code or commit_code or observed != EXPECTED["fetchngs"] or commit != EXPECTED["fetchngs_commit"]: raise TechnicalFailure(["FETCHNGS_REVISION_MISMATCH"],rows)
    return rows,executables


def full_override_config_text():
    """Disable upstream task retries for a formal full-download acceptance."""
    return """process {
    maxRetries = 0
    withLabel: 'error_retry' {
        errorStrategy = 'finish'
        maxRetries = 0
    }
}

trace {
    fields = 'task_id,hash,native_id,name,status,exit,submit,duration,realtime,%cpu,peak_rss,peak_vmem,rchar,wchar,attempt'
}
"""


def write_full_override_config(root):
    path=pathlib.Path(root)/"full_download_override.config"
    temporary=path.with_name(path.name+".tmp")
    temporary.write_text(full_override_config_text(),encoding="utf-8",newline="\n")
    temporary.replace(path)
    return path,file_hash(path)


def validate_execution_trace(trace_path, row_filter=None, allow_operators=True,
                             invalid_reason="FETCHNGS_TASK_TRACE_MISSING_OR_INVALID",
                             retry_reason="FETCHNGS_TASK_RETRY_OBSERVED",
                             duplicate_reason="FETCHNGS_DUPLICATE_TASK_SUBMISSION"):
    """Validate explicit fresh-execution trace facts without filling omissions."""
    try:
        with pathlib.Path(trace_path).open(encoding="utf-8",newline="") as handle:
            rows=list(csv.DictReader(handle,delimiter="\t"))
    except (OSError,csv.Error) as error:
        raise TechnicalFailure([invalid_reason]) from error
    required={"task_id","hash","native_id","name","status","exit","attempt"}
    if not rows or not required.issubset(set(rows[0])):
        raise TechnicalFailure([invalid_reason])
    selected=[row for row in rows if row_filter is None or row_filter(row)]
    if not selected:
        raise TechnicalFailure([invalid_reason])
    identities=[]
    for row in selected:
        attempt=row.get("attempt","").strip()
        if not re.fullmatch(r"[0-9]+",attempt) or int(attempt)<1:
            raise TechnicalFailure([invalid_reason])
        if int(attempt)>1:
            raise TechnicalFailure([retry_reason])
        native_id=row.get("native_id","").strip(); exit_value=row.get("exit","").strip()
        operator=allow_operators and native_id=="-" and exit_value=="-"
        executable=(native_id not in {"","-","NA","N/A","null","NULL"}
                    and bool(re.fullmatch(r"-?[0-9]+",exit_value)) and int(exit_value)==0)
        if (row.get("status","").strip()!="COMPLETED" or not (operator or executable)
                or not row.get("task_id","").strip() or not row.get("hash","").strip()
                or not row.get("name","").strip()):
            raise TechnicalFailure([invalid_reason])
        identities.append(row["name"])
    if len(identities)!=len(set(identities)):
        raise TechnicalFailure([duplicate_reason])
    return selected


def validate_zero_retry_trace(trace_path):
    return validate_execution_trace(trace_path)


def validate_retries_count(log_path):
    try:
        text=pathlib.Path(log_path).read_text(encoding="utf-8",errors="replace")
    except OSError as error:
        raise TechnicalFailure(["FETCHNGS_RETRY_EVIDENCE_MISSING"]) from error
    matches=re.findall(r"retriesCount=([^\s;\],)]+)",text)
    if not matches or any(value!="0" for value in matches):
        raise TechnicalFailure(["FETCHNGS_TASK_RETRY_OBSERVED"])
    return 0


def validate_wget_runtime_version(root):
    expected = EXPECTED["wget"]
    evidence = []
    for path in sorted(pathlib.Path(root).rglob("*.yml")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(rf"(?m)^\s*wget:\s*['\"]?{re.escape(expected)}['\"]?\s*$", text):
            evidence.append(path)
    if not evidence:
        raise TechnicalFailure(["WGET_TASK_VERSION_MISMATCH"])
    return evidence


class FetchngsRuntimeRunner:
    """Shared sanitized runtime preparation for metadata and full fetchngs runs."""
    def __init__(self,tool_root,command_runner=None):
        self.tool_root=pathlib.Path(tool_root).resolve()
        self.command_runner=command_runner or CommandRunner()
        self.prepared=None
        self.occurrence_root=None
        self.resume_mode=False

    def _prepare_workflow_environment(self,root,probe_env,executables):
        runtime_bin=(self.tool_root/"java-env/bin" if (self.tool_root/"java-env/bin").is_dir() else self.tool_root/"bin").resolve()
        host_bin=pathlib.Path(root)/"host-runtime-bin"; host_bin.mkdir(parents=True, exist_ok=True)
        links={}
        for name in ("java","conda","date"):
            target=pathlib.Path(executables[name]).resolve(strict=True)
            link=host_bin/name
            if link.exists() or link.is_symlink():
                if not link.is_file() or link.is_symlink() or file_hash(link) != file_hash(target):
                    raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
            else:
                temporary=host_bin/(name+".tmp"); shutil.copy2(target,temporary); temporary.replace(link)
            links[name]={"resolved_target":target.as_posix(),"target_sha256":file_hash(target)}
        if sorted(path.name for path in host_bin.iterdir()) != ["conda","date","java"]:
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        if any((host_bin/name).exists() for name in ("python","python3","pip")):
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        launcher_bin=pathlib.Path(root)/"conda-launcher-bin"; launcher_bin.mkdir(parents=True, exist_ok=True)
        launcher_python=launcher_bin/"python"
        if launcher_python.exists() or launcher_python.is_symlink():
            if (not launcher_python.is_file() or launcher_python.is_symlink()
                    or file_hash(launcher_python) != file_hash(pathlib.Path(executables["python"]))):
                raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        else:
            shutil.copy2(pathlib.Path(executables["python"]),launcher_python)
        if sorted(path.name for path in launcher_bin.iterdir()) != ["python"]:
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        inherited_prefix=probe_env.get("CONDA_PREFIX","")
        inherited_entries={os.path.join(inherited_prefix,name) for name in ("bin","condabin")} if inherited_prefix else set()
        removed_entries=[]; retained=[]
        for entry in probe_env.get("PATH","").split(os.pathsep):
            if entry==str(runtime_bin) or entry in inherited_entries: removed_entries.append(entry)
            else: retained.append(entry)
        workflow_env=probe_env.copy()
        active_keys={"CONDA_PREFIX","CONDA_DEFAULT_ENV","CONDA_PROMPT_MODIFIER","CONDA_SHLVL"}
        active_keys.update(key for key in workflow_env if re.fullmatch(r"CONDA_PREFIX_[0-9]+",key))
        removed_state={key:workflow_env.pop(key) for key in sorted(active_keys) if key in workflow_env}
        workflow_env["PATH"]=os.pathsep.join([str(host_bin),str(launcher_bin)]+retained)
        provenance={"probe_path":probe_env["PATH"],"workflow_path":workflow_env["PATH"],
                    "workflow_path_sha256":hashlib.sha256(workflow_env["PATH"].encode()).hexdigest(),
                    "validation_root":str(pathlib.Path(root).resolve()),"host_runtime_bin":str(host_bin),
                    "host_runtime_links":links,"conda_launcher_bin":str(launcher_bin),
                    "conda_launcher_shim":str(launcher_python),
                    "conda_launcher_purpose":"PINNED_CONDA_CLI_INTERPRETER",
                    "conda_launcher_python":str(pathlib.Path(executables["python"])),
                    "conda_launcher_target_source":"probe_runtime.executables.python",
                    "inherited_conda_prefix":inherited_prefix,
                    "inherited_conda_state_present":bool(removed_state),
                    "removed_workflow_path_entries":removed_entries,"removed_active_conda_state":removed_state}
        return workflow_env,provenance

    def probe(self,validation_root):
        root=pathlib.Path(validation_root); runtime_bin=self.tool_root/"java-env/bin" if (self.tool_root/"java-env/bin").is_dir() else self.tool_root/"bin"
        self.occurrence_root = root.resolve()
        env=os.environ.copy(); env["PATH"]=str(runtime_bin)+os.pathsep+env["PATH"]
        env["NXF_HOME"]=str(root/"nxf-home"); env["NXF_CONDA_CACHEDIR"]=str(root/"conda-cache")
        env["CONDA_PKGS_DIRS"]=str(root/"conda-pkgs")
        env["NXF_VER"]=EXPECTED["nextflow"]; env.pop("NXF_SYNTAX_PARSER",None)
        env["JAVA_HOME"]=str(java_home(self.tool_root))
        condarc=root/"condarc"; condarc.write_text("channels:\n  - conda-forge\n  - bioconda\n  - defaults\nchannel_priority: flexible\n")
        env["CONDARC"]=str(condarc)
        bundled_framework=self.tool_root/"nxf-home/framework"/EXPECTED["nextflow"]
        run_framework=root/"nxf-home/framework"/EXPECTED["nextflow"]
        if not bundled_framework.is_dir():
            raise TechnicalFailure(["NEXTFLOW_FRAMEWORK_ASSET_MISSING"])
        if not run_framework.exists():
            run_framework.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(bundled_framework, run_framework, symlinks=False)
        bundled_asset=self.tool_root/"nxf-home/assets/nf-core/fetchngs"
        run_asset=root/"nxf-home/assets/nf-core/fetchngs"
        if bundled_asset.is_dir() and not run_asset.exists():
            run_asset.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(bundled_asset, run_asset, symlinks=False)
        observations,executables=probe_runtime(SimpleNamespace(tool_root=self.tool_root,work=root),self.command_runner,env)
        if _product_platform() in {"darwin-arm64", "linux-x86_64"}:
            records = {row["component"]: row for row in load_dependency_records()}
            wget = records.get("GNU-wget", {})
            compatibility = records.get("GNU-wget-compatibility", {})
            wget_lock = records.get("GNU-wget-lock", {})
            expected_subdir = "osx-arm64" if _product_platform() == "darwin-arm64" else "linux-64"
            lock_name = pathlib.PurePosixPath(wget.get("lock_path", "")).name
            source_lock = self.tool_root / "task-locks" / lock_name
            source_runtime = self.tool_root / "task-runtimes" / "wget"
            expected_lock_hash = wget_lock.get("expected_sha256", "")
            expected_package = f'{wget.get("source_url", "")}#{wget.get("expected_sha256", "")}'
            projected_line = '    conda "${projectDir}/../../../../task-runtimes/wget"'
            module = run_asset / "modules" / "local" / "sra_fastq_ftp" / "main.nf"
            try:
                lock_lines = source_lock.read_text(encoding="utf-8").splitlines()
                module_text = module.read_text(encoding="utf-8")
                runtime_records = [json.loads(path.read_text(encoding="utf-8"))
                                   for path in sorted((source_runtime / "conda-meta").glob("*.json"))]
            except (OSError, json.JSONDecodeError) as error:
                raise TechnicalFailure(["WGET_TASK_LOCK_INVALID"]) from error
            package_lines = [line for line in lock_lines if line and not line.startswith("#") and line != "@EXPLICIT"]
            runtime_packages = {f'{record.get("url", "")}#{record.get("sha256", "")}' for record in runtime_records}
            runtime_wget = [record for record in runtime_records if record.get("name") == "wget"]
            wget_binary = source_runtime / "bin" / "wget"
            if _product_platform() == "linux-x86_64":
                upstream_line = '    conda "conda-forge::wget=1.20.1"'
                if module_text.count(upstream_line) != 1 or module_text.count(projected_line) != 0:
                    raise TechnicalFailure(["WGET_TASK_PROJECTION_INVALID"])
                module_text = module_text.replace(upstream_line, projected_line)
                module.write_text(module_text, encoding="utf-8")
            if not source_runtime.is_dir() or source_runtime.is_symlink() or not wget_binary.is_file() or wget_binary.is_symlink():
                raise TechnicalFailure(["WGET_TASK_LOCK_INVALID"])
            code, raw = self.command_runner.probe([wget_binary, "--version"], env, root)
            if (compatibility.get("source") != "development-constraint"
                    or not _wget_version_is_compatible(wget.get("version", ""), compatibility.get("version", ""))
                    or not re.fullmatch(r"[0-9a-f]{64}", expected_lock_hash)
                    or file_hash(source_lock) != expected_lock_hash or lock_lines.count(expected_package) != 1
                    or not package_lines or any(not re.fullmatch(r"https://[^#]+#[0-9a-f]{64}", line) for line in package_lines)
                    or any(f"/{expected_subdir}/" not in line and "/noarch/" not in line for line in package_lines)
                    or module_text.count(projected_line) != 1
                    or len(runtime_records) != len(package_lines) or runtime_packages != set(package_lines) or len(runtime_wget) != 1
                    or runtime_wget[0].get("version") != wget.get("version")
                    or runtime_wget[0].get("build") not in wget.get("source_reference", "")
                    or runtime_wget[0].get("subdir") != expected_subdir or code
                    or not re.search(rf"^GNU Wget {re.escape(wget.get('version', ''))}\b", raw)):
                raise TechnicalFailure(["WGET_TASK_LOCK_INVALID"])
            run_runtime = root / "task-runtimes" / "wget"
            run_runtime.parent.mkdir(parents=True, exist_ok=True)
            if not run_runtime.exists() and not run_runtime.is_symlink():
                run_runtime.symlink_to(source_runtime, target_is_directory=True)
            if not run_runtime.is_symlink() or run_runtime.resolve() != source_runtime.resolve():
                raise TechnicalFailure(["WGET_TASK_LOCK_INVALID"])
            observations.append({"schema_version":SCHEMA,"component":"wget_task_lock","expected":expected_lock_hash,
                                 "observed":file_hash(source_lock),"executable_path":str(source_lock),"probe_exit_code":0,
                                 "sanitized_raw_evidence":f'{wget.get("source_reference", "")};packages={len(package_lines)}'})
            observations.append({"schema_version":SCHEMA,"component":"wget_task_runtime","expected":wget.get("version", ""),
                                 "observed":runtime_wget[0].get("version", ""),"executable_path":str(wget_binary),
                                 "probe_exit_code":code,"sanitized_raw_evidence":raw[:500].replace("\n", " | ")})
        workflow_env,provenance=self._prepare_workflow_environment(root,env,executables)
        python_rows=[row for row in observations if row.get("component")=="python"]
        if len(python_rows)!=1 or pathlib.Path(python_rows[0]["executable_path"]).resolve()!=pathlib.Path(executables["python"]).resolve():
            raise TechnicalFailure(["WORKFLOW_HOST_RUNTIME_INVALID"])
        provenance.update({"conda_launcher_probe_component":"python",
                           "conda_launcher_probe_executable_path":python_rows[0]["executable_path"]})
        self.prepared=(observations,executables,workflow_env,provenance)
        return observations

    def execute_nextflow(self,command,validation_root,stdout_path,stderr_path):
        if self.prepared is None: raise TechnicalFailure(["RUNTIME_PROBE_NOT_COMPLETED"])
        return self.command_runner.run(command,self.prepared[2],pathlib.Path(validation_root),stdout_path,stderr_path)

    def pipeline_arguments(self, validation_root):
        asset=pathlib.Path(validation_root)/"nxf-home/assets/nf-core/fetchngs"
        marker=asset/".sop_geo_002_fetchngs_commit"
        if marker.is_file():
            try:
                commit=marker.read_text(encoding="ascii").strip()
            except OSError as error:
                raise TechnicalFailure(["FETCHNGS_REVISION_MISMATCH"]) from error
            if commit != EXPECTED["fetchngs_commit"]:
                raise TechnicalFailure(["FETCHNGS_REVISION_MISMATCH"])
            return [str(asset)]
        return ["nf-core/fetchngs","-r",EXPECTED["fetchngs"]]

    def run_full(self,execution_input,outdir,validation_root):
        if self.prepared is None: raise TechnicalFailure(["RUNTIME_PROBE_NOT_COMPLETED"])
        observations,executables,_,provenance=self.prepared; root=pathlib.Path(validation_root)
        logs=root/"logs"; reports=root/"reports"; work=(self.occurrence_root or root)/"nextflow-work"; logs.mkdir(); reports.mkdir(); work.mkdir(parents=True, exist_ok=True)
        override,override_hash=write_full_override_config(root)
        provenance.update({"override_config":str(override),"override_config_sha256":override_hash,
                           "retry_policy":"NO_AUTOMATIC_RETRY","expected_max_retries":"0"})
        pipeline_root = self.occurrence_root or root
        command=[str(executables["nextflow"]),"-c",str(override),"run",*self.pipeline_arguments(pipeline_root),
                 "-profile","conda","--input",str(execution_input),"--outdir",str(outdir),
                 "--download_method","ftp","--max_memory","12.GB","-work-dir",str(work),
                 "-with-trace",str(logs/"download.trace.txt"),"-with-report",str(reports/"download.report.html"),
                 "-with-timeline",str(reports/"download.timeline.html"),"-with-dag",str(reports/"download.dag.html")]
        if self.resume_mode:
            command.insert(command.index("-work-dir"), "-resume")
        (logs/"download.command.json").write_text(json.dumps(command,indent=2)+"\n")
        start,end,code=self.execute_nextflow(command,root,logs/"download.stdout.log",logs/"download.stderr.log")
        return {"exit_code":code,"start_utc":start,"end_utc":end,"command":command,
                "observations":observations,"provenance":provenance,"trace_path":logs/"download.trace.txt",
                "nextflow_log":root/".nextflow.log","stdout_path":logs/"download.stdout.log",
                "stderr_path":logs/"download.stderr.log"}


def validate_metadata_authorization(ctx):
    if not (ctx.authorized or ctx.authorization_requested) or ctx.metadata is None:
        raise TechnicalFailure(["DOWNLOAD_NOT_AUTHORIZED"])
    root=pathlib.Path(ctx.metadata)
    summaries=read_tsv(root/"metadata_validation_summary.tsv")
    if len(summaries)!=1: raise TechnicalFailure(["METADATA_AUTHORIZATION_INVALID"])
    summary=summaries[0]
    required={"validation_state":"PASS","download_authorized":"FALSE","preflight_exit_code":"0",
              "approved_srr_count":str(len(ctx.approved["srrs"])),"approved_set_sha256":ctx.approved["sha256"],
              "validated_srr_count":str(len(ctx.approved["srrs"])),"reason_codes":""}
    # Avoid accepting a metadata root from another identity set or an incomplete gate.
    required["validated_srr_count"]=str(len(ctx.approved["srrs"]))
    if any(summary.get(key)!=value for key,value in required.items()):
        raise TechnicalFailure(["METADATA_AUTHORIZATION_INVALID"])
    if (root/"execution_input.csv").read_bytes()!=ctx.approved["bytes"]:
        raise TechnicalFailure(["METADATA_AUTHORIZATION_INVALID"])
    pre=root/"preflight"; resolved,_=parse_resolved_sets(pre)
    if resolved!=ctx.approved["srrs"]: raise ReviewStop(["PREFLIGHT_SET_MISMATCH"])
    facts=expected_file_facts(pre/"samplesheet/samplesheet.csv")
    expected_bytes=sum(row["expected_bytes"] for row in facts)
    if (len(ctx.approved["srrs"])>PHASE_II_MAX_SRRS or len(facts)>PHASE_II_MAX_FASTQS
            or expected_bytes>PHASE_II_MAX_BYTES):
        raise TechnicalFailure(["PHASE_II_DOWNLOAD_BOUNDS_EXCEEDED"])
    try:
        expected_rows, expected_hash = read_expected_artifacts(root, ctx.approved["srrs"])
    except (OSError, GateError) as error:
        raise TechnicalFailure(["EXPECTED_ARTIFACT_FREEZE_INVALID"]) from error
    if summary.get("expected_artifact_hash") != expected_hash or summary.get("expected_artifacts_frozen") != "TRUE":
        raise TechnicalFailure(["EXPECTED_ARTIFACT_FREEZE_INVALID"])
    branches=read_tsv(root/"phase_ii_branch_validation.tsv")
    if (len(expected_rows)!=len(facts) or any(row.get("expectation_disposition")!="EXPECTED" or row.get("reason_codes") for row in expected_rows)
            or not branches or any(row.get("branch_validation_state")!="PASS" or row.get("reason_codes") for row in branches)):
        raise TechnicalFailure(["METADATA_AUTHORIZATION_INVALID"])
    return summary,pre,resolved,facts,branches


def set_mismatch(stage, approved, resolved):
    extra=sorted(set(resolved)-set(approved)); missing=sorted(set(approved)-set(resolved)); reasons=[]; negative=[]
    if extra: reasons.append(f"{stage}_EXTRA_SRR"); negative += [{"srr_accession":srr,"object_kind":"EXTRA","object_role":"IDENTITY_NEGATIVE"} for srr in extra]
    if missing: reasons.append(f"{stage}_MISSING_SRR"); negative += [{"srr_accession":srr,"object_kind":"MISSING","object_role":"IDENTITY_NEGATIVE"} for srr in missing]
    if reasons: raise ReviewStop(reasons,negative)


def file_fact_signature(facts):
    return sorted((row["srr"],row.get("library_layout",""),row.get("remote_path",row.get("url","")),
                   row.get("remote_basename",""),row["basename"],row.get("mate",""),row["remote_md5"],row["expected_bytes"])
                  for row in facts)


def branch_delivery_rows(approved,file_rows):
    rows=[]
    approved_rows=[row for row in approved["manifest"] if row.get("approval_state")=="APPROVED"]
    for gsm,srx in sorted({(row.get("gsm_accession",""),row.get("srx_accession","")) for row in approved_rows}):
        srrs=sorted(row["srr_accession"] for row in approved_rows if row.get("gsm_accession")==gsm and row.get("srx_accession")==srx)
        branch_objects=[row for row in file_rows if row.get("srr") in srrs]
        objects=[row for row in branch_objects if row.get("object_role")=="EXPECTED_OBJECT"]
        delivered=complete_delivered_srrs(srrs,branch_objects)
        reasons=sorted({reason for row in branch_objects for reason in row.get("reasons","").split(";") if reason})
        state="PASS" if delivered==srrs and objects and all(row.get("state")=="DELIVERED" for row in objects) and not reasons else "FAIL"
        rows.append({"schema_version":SCHEMA,"gse_accession":approved["summary"].get("gse_accession",""),
                     "gsm_accession":gsm,"srx_accession":srx,"approved_srr_count":len(srrs),
                     "approved_srrs":";".join(srrs),"delivered_srr_count":len(delivered),
                     "delivered_srrs":";".join(delivered),"expected_fastq_count":len(objects),
                     "delivered_fastq_count":sum(row.get("state")=="DELIVERED" for row in objects),
                     "delivered_bytes":sum(row.get("actual_bytes",0) for row in objects if row.get("state")=="DELIVERED"),
                     "branch_delivery_state":state,"reason_codes":";".join(reasons)})
    return rows


def accession_rows(approved, stages, negative=None, file_rows=None):
    negative=negative or []; file_rows=file_rows or []; rows=[]
    for source in approved["manifest"]:
        row=dict(source); srr=row.get("srr_accession","")
        own=[item for item in file_rows if item.get("srr")==srr and item.get("object_role","EXPECTED_OBJECT" if item.get("state")!="EXTRA" else "NEGATIVE_OBJECT")=="EXPECTED_OBJECT"]
        own_negative=[item for item in file_rows if item.get("srr")==srr and item.get("object_role")=="NEGATIVE_OBJECT"]
        approved_srr=srr in approved["srrs"]
        failed=any(item.get("state") in {"FAILED","MISSING"} for item in own) or bool(own_negative)
        delivery_reasons={reason for item in own+own_negative for reason in item.get("reasons","").split(";") if reason}
        row.update(schema_version=SCHEMA,submitted_for_execution=str(approved_srr).upper(),preflight_resolution_state=stages.get("preflight_state","NOT_STARTED"),full_run_resolution_state=stages.get("download_state","NOT_STARTED"),expected_file_count=len(own),expected_mates=";".join(item.get("mate","") for item in own),expected_bytes=sum(item.get("expected_bytes",0) for item in own),delivered_file_count=sum(item.get("state")=="DELIVERED" for item in own),delivered_mates=";".join(item.get("mate","") for item in own if item.get("state")=="DELIVERED"),delivered_bytes=sum(item.get("actual_bytes",0) for item in own if item.get("state")=="DELIVERED"),delivery_state="FAILED" if failed else "DELIVERED" if own and all(item.get("state")=="DELIVERED" for item in own) else "NOT_STARTED",checksum_verification_state="FAIL" if any(item.get("state") in {"FAILED","MISSING"} for item in own) else "PASS" if own and all(item.get("state")=="DELIVERED" for item in own) else "NOT_RUN",delivery_reason_codes=";".join(sorted(delivery_reasons)),negative_object_basename="",negative_object_relative_path="")
        identity_negative=[item for item in negative if item.get("srr_accession")==srr and item.get("object_role")=="IDENTITY_NEGATIVE"]
        if identity_negative and not own:
            states=sorted({item["object_kind"] for item in identity_negative}); row["delivery_state"]=";".join(states); row["delivery_reason_codes"]=";".join(states)
        rows.append(row)
    for item in negative:
        if item.get("object_role")=="IDENTITY_NEGATIVE" and item.get("srr_accession") in approved["srrs"]: continue
        rows.append({"schema_version":SCHEMA,"gse_accession":approved["summary"].get("gse_accession",""),"gsm_accession":"","srx_accession":"","srr_accession":item.get("srr_accession",""),"assay_eligibility":"","gsm_srx_equality":"","sra_ena_srr_equality":"","identity_state":"","availability_state":"UNKNOWN","approval_state":"WITHHELD","reason_codes":item.get("reason_codes",item["object_kind"]),"submitted_for_execution":"FALSE","preflight_resolution_state":stages.get("preflight_state","NOT_STARTED"),"full_run_resolution_state":stages.get("download_state","NOT_STARTED"),"expected_file_count":0,"expected_bytes":0,"delivered_file_count":0,"delivered_bytes":0,"delivery_state":item["object_kind"],"checksum_verification_state":"NOT_RUN","delivery_reason_codes":item.get("reason_codes",item["object_kind"]),"negative_object_basename":item.get("negative_object_basename",""),"negative_object_relative_path":item.get("negative_object_relative_path","")})
    fields=sorted({key for row in rows for key in row})
    for row in rows:
        for key in fields: row.setdefault(key,"")
    return sorted(rows,key=lambda row:(row.get("srr_accession",""),row.get("approval_state","")!="APPROVED",row.get("negative_object_relative_path",""),row.get("gsm_accession","")))


def persist_status(ctx, top, reasons, negative=None, file_rows=None):
    manifests=ctx.candidate/"09_manifest"; manifests.mkdir(parents=True,exist_ok=True)
    if ctx.lifecycle_rows:
        write_snapshot_comparison(manifests / "snapshot_comparison.tsv", ctx.lifecycle_rows)
    audit_file_rows = ctx.audit_file_rows or file_rows or []
    observed_expected_rows=[item for item in audit_file_rows if item.get("object_role","EXPECTED_OBJECT" if item.get("state")!="EXTRA" else "NEGATIVE_OBJECT")=="EXPECTED_OBJECT"]
    expected_rows = ctx.expected_rows or observed_expected_rows
    complete_srrs=complete_delivered_srrs(ctx.approved["srrs"],audit_file_rows)
    publication_srrs = sorted(set(ctx.publication_srrs or (complete_srrs if top == SUCCESS else [])))
    selected_gsms = []
    selection_path = ctx.identity / "gsm_selection.tsv"
    if selection_path.is_file():
        selected_gsms = [row.get("gsm_accession", "") for row in read_tsv(selection_path) if row.get("gsm_accession")]
    if not selected_gsms:
        selected_gsms = sorted({row.get("gsm_accession", "") for row in ctx.approved.get("manifest", []) if row.get("gsm_accession")})
    if ctx.authorized:
        reconciliation = artifact_reconciliation_rows(ctx.gse, ctx.approved.get("manifest", []), ctx.expected_rows,
                                                      audit_file_rows, ctx.expected_hash, validation_utc=utc(),
                                                      publication_srrs=publication_srrs)
        write_tsv(manifests / "artifact_reconciliation.tsv", RECONCILIATION_FIELDS, reconciliation)
    completeness_rows = delivery_completeness_rows(
            ctx.gse, ctx.approved.get("manifest", []), ctx.expected_rows, audit_file_rows, selected_gsms,
            expected_hash=ctx.expected_hash, acquisition_requested=ctx.authorized,
            publication_srrs=publication_srrs)
    write_delivery_completeness(
        manifests / "delivery_completeness.tsv",
        completeness_rows)
    if ctx.authorized and selected_gsms and (ctx.identity / "library_metadata.tsv").is_file():
        library_rows = read_tsv(ctx.identity / "library_metadata.tsv")
        readiness_rows = build_sample_readiness(selected_gsms, library_rows, completeness_rows,
                                                 ctx.expected_rows, evaluated_utc=utc())
        write_sample_readiness(manifests / "sample_readiness.tsv", readiness_rows)
    complete_row = next((row for row in completeness_rows if row.get("entity_level") == "GSE"), {})
    delivered_expected_rows = [item for item in audit_file_rows
                               if item.get("object_role", "EXPECTED_OBJECT") == "EXPECTED_OBJECT"
                               and item.get("state") == "DELIVERED"]
    physical_input = pathlib.Path(ctx.execution_input_path) if ctx.execution_input_path else None
    physical_hash = ctx.physical_execution_input_hash or (file_hash(physical_input) if physical_input and physical_input.is_file() else "")
    physical_mode = ctx.physical_execution_mode
    physical_name = physical_input.name if physical_input else ""
    workflow = _workflow_record(ctx, top, reasons)
    workflow.update({"delivery_completeness": complete_row.get("completeness", "NOT_EVALUATED"),
                     "delivered_srr_count": len(complete_srrs), "publication_approved_srr_count": len(publication_srrs),
                     "expected_file_count": len(expected_rows), "delivered_file_count": len(delivered_expected_rows),
                     "expected_bytes": sum(int(item.get("expected_bytes", 0) or 0) for item in expected_rows),
                     "delivered_bytes": sum(int(item.get("actual_bytes", 0) or 0) for item in delivered_expected_rows),
                     "terminal_record_state": "COMPLETE" if top == SUCCESS else workflow.get("terminal_record_state", "IN_PROGRESS")})
    write_tsv(manifests/"workflow_manifest.tsv",sorted(workflow),[workflow])
    rows=accession_rows(ctx.approved,ctx.stages,negative,audit_file_rows); write_tsv(manifests/"accession_manifest.tsv",list(rows[0]),rows)
    branches=branch_delivery_rows(ctx.approved,audit_file_rows)
    # Compatibility projection only; delivery_completeness.tsv is the sole
    # completeness authority and is what summaries consume.
    if branches: write_tsv(manifests/"branch_delivery.tsv",list(branches[0]),branches)
    observations=ctx.observations or [{"schema_version":SCHEMA,"component":"runtime_probe","expected":"COMPLETE","observed":"NOT_COMPLETED","executable_path":"","probe_exit_code":"","sanitized_raw_evidence":""}]
    write_tsv(manifests/"configuration_snapshot.tsv",list(observations[0]),observations)
    write_run_summary(ctx.candidate, ctx.identity)


def verify_boundary(root):
    root=pathlib.Path(root)
    if not root.is_dir() or (root/"work").exists() or (root/"conda-cache").exists() or (root/".nextflow").exists(): raise TechnicalFailure(["POST_PUBLICATION_VERIFICATION_FAILED"])


def classify_acquisition_failure(result):
    """Classify only explicit transfer failures as controller-retryable."""
    paths = [result.get("stderr_path"), result.get("stdout_path"), result.get("nextflow_log")]
    text = "\n".join(pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
                         for path in paths if path and pathlib.Path(path).is_file()).lower()
    permanent = ("404", "not found", "403", "restricted", "withdrawn", "checksum mismatch",
                 "gzip", "identity", "unsupported", "disk")
    transient = ("timeout", "timed out", "connection reset", "connection refused", "temporary",
                 "network", "service unavailable", "429", "5xx")
    if any(token in text for token in permanent):
        return False, "NON_RETRYABLE_ACQUISITION_FAILURE"
    if any(token in text for token in transient):
        return True, "TRANSIENT_ACQUISITION_FAILURE"
    # wget exit 4 is its explicit network-failure code. fetchngs reports it
    # through the process trace rather than copying the wording into stderr.
    if "sra_fastq_ftp" in text and re.search(r"command exit status:\s*4", text):
        return True, "TRANSIENT_ACQUISITION_FAILURE"
    return False, "UNCLASSIFIED_ACQUISITION_FAILURE"


class DeliveryController:
    def __init__(self, workflow_runner=None, copier=shutil.copy2, renamer=None, boundary=verify_boundary): self.workflow_runner=workflow_runner; self.copier=copier; self.renamer=renamer or atomic_rename_noreplace; self.boundary=boundary

    def _prepare_lifecycle(self, ctx):
        ctx.comparison_id = ctx.comparison_id or new_occurrence_id("comparison")
        ctx.observation_id = ctx.observation_id or new_occurrence_id("observation")
        ctx.operation_occurrence_id = ctx.operation_occurrence_id or new_occurrence_id("operation")
        ctx.lifecycle_current = current_scope(ctx.gse, ctx.identity, ctx.metadata, ctx.audit_file_rows)
        ctx.lifecycle_candidates = discover_prior_candidates(lifecycle_formal_root(ctx), ctx.gse)
        prior, prior_reason = select_prior_head(ctx.lifecycle_candidates, ctx.gse)
        if prior_reason == "PRIOR_SNAPSHOT_AMBIGUOUS":
            comparison_rows = []
            for dimension in ("PRIOR_SNAPSHOT", "POPULATION", "IDENTITY_SCOPE", "APPROVED_SRR_SCOPE", "EXPECTED_ARTIFACT_SCOPE", "ACCEPTED_PAYLOAD", "PRODUCER_METADATA", "READINESS_CONTEXT", "ARCHIVE_STATUS", "SOURCE_AVAILABILITY"):
                comparison_rows.append({
                    "schema_version": "0.5.0-dev", "comparison_id": ctx.comparison_id, "gse_accession": ctx.gse,
                    "observation_utc": lifecycle_utc(), "previous_snapshot_id": "", "previous_snapshot_provenance": "",
                    "current_observation_id": ctx.observation_id, "dimension": dimension, "entity_level": "GSE",
                    "entity_key": ctx.gse, "previous_value_or_digest": "", "current_value_or_digest": ctx.lifecycle_current.get({
                        "POPULATION": "selected_gsm_set_sha256", "IDENTITY_SCOPE": "identity_scope_sha256",
                        "APPROVED_SRR_SCOPE": "approved_srrs_sha256", "EXPECTED_ARTIFACT_SCOPE": "expected_artifacts_sha256",
                        "ACCEPTED_PAYLOAD": "accepted_payload_sha256",
                    }.get(dimension, ""), ""), "change_class": "UNRESOLVED", "materiality": "UNRESOLVED",
                    "review_disposition": "STOP_FOR_REVIEW", "acquisition_action": "BLOCKED",
                    "reason_code": "PRIOR_SNAPSHOT_AMBIGUOUS", "source_status": "RESOLVED", "evidence_refs": ";".join(str(item.get("path", "")) for item in ctx.lifecycle_candidates),
                })
            decision = {"comparison_id": ctx.comparison_id, "observation_id": ctx.observation_id, "change_class": "UNRESOLVED", "action": "BLOCKED", "review": "STOP_FOR_REVIEW", "reason": "PRIOR_SNAPSHOT_AMBIGUOUS"}
        else:
            comparison_rows, decision = compare_scope(ctx.lifecycle_current, prior, ctx.comparison_id, ctx.observation_id)
        ctx.lifecycle_prior = prior
        ctx.lifecycle_rows = comparison_rows
        ctx.lifecycle_decision = decision
        write_snapshot_comparison(ctx.candidate / "09_manifest" / "snapshot_comparison.tsv", comparison_rows)
        if decision.get("action") == "ADDITIVE_ACQUISITION":
            previous = set((prior or {}).get("approved_srrs", []))
            ctx.delta_srrs = sorted(set(ctx.lifecycle_current.get("approved_srrs", [])) - previous)
            if not ctx.delta_srrs:
                raise ReviewStop(["ADDITIVE_SCOPE_NOT_PURE_SUPERSET"])
        if decision.get("action") == "BLOCKED":
            raise ReviewStop([decision.get("reason", "PRIOR_SNAPSHOT_AMBIGUOUS")])
        if decision.get("action") in {"FULL_ACQUISITION", "ADDITIVE_ACQUISITION"}:
            ctx.snapshot_id = ctx.snapshot_id or new_occurrence_id("snapshot")
        return decision

    def _copy_identity_evidence(self, ctx):
        for name in ("00_source", "01_metadata", "02_fastq", "07_reports", "08_logs", "09_manifest"):
            (ctx.candidate / name).mkdir(parents=True, exist_ok=True)
        source = ctx.identity / "source"
        if source.is_dir():
            copytree_contents(source, ctx.candidate / "00_source/identity")
        for name in ("sample_metadata.tsv", "metadata_evidence.tsv", "supplementary_candidates.tsv", "gsm_selection.tsv", "library_metadata.tsv", "identity_nodes.tsv", "identity_edges.tsv", "identity_evidence.tsv", "identity_summary.tsv", "accession_manifest.tsv"):
            source = ctx.identity / name
            if source.is_file():
                target = ctx.candidate / ("09_manifest" if name == "accession_manifest.tsv" else "01_metadata") / name
                if source.resolve() != target.resolve():
                    shutil.copy2(source, target)
        for name in ("approved_srrs.txt", "approved_srrs.sha256"):
            source = ctx.identity / name
            if source.is_file():
                shutil.copy2(source, ctx.candidate / "09_manifest" / name)
        if ctx.metadata and pathlib.Path(ctx.metadata).is_dir():
            target = ctx.candidate / "00_source/phase_ii_metadata_validation"
            target.mkdir(parents=True, exist_ok=True)
            for name in ("metadata_validation_summary.tsv", "metadata_resolution.tsv", "expected_artifacts.tsv", "expected_artifacts.sha256", "phase_ii_branch_validation.tsv", "run_topology_validation.tsv", "runtime_observations.tsv", "command_manifest.tsv", "source_file_fact_evidence.tsv", "phase_ii_metadata_override.config"):
                source = pathlib.Path(ctx.metadata) / name
                if source.is_file():
                    shutil.copy2(source, target / name)
                    if name in {"expected_artifacts.tsv", "expected_artifacts.sha256"}:
                        shutil.copy2(source, ctx.candidate / "09_manifest" / name)

    def _establish_authorization(self, ctx):
        """Commit and validate the existing v0.6 authorization checkpoint."""
        if ctx.authorization_handoff is None:
            return
        ctx.authorized = True
        try:
            write_workflow_checkpoint(ctx, "SCOPE_AUTH_FROZEN", top=STOPPED)
            validate_recovery_manifest(ctx.candidate, ctx.formal_root or ctx.formal.parent, ctx.gse)
        except (ReviewStop, TechnicalFailure):
            ctx.authorized = False
            ctx.stages["authorization_state"] = "NOT_STARTED"
            raise
        except Exception as error:
            ctx.authorized = False
            ctx.stages["authorization_state"] = "NOT_STARTED"
            raise TechnicalFailure(["AUTHORIZATION_CHECKPOINT_INVALID"]) from error
        ctx.stages["authorization_state"] = SUCCESS
        self._consume_invocation_controls(ctx)

    def _consume_invocation_controls(self, ctx):
        # These files are launcher handoff controls, not project evidence.  They
        # must be consumed before any candidate can be promoted to formal output.
        for name in (PROCEED_HANDOFF_NAME, INVOCATION_OWNERSHIP_MARKER_NAME):
            marker = ctx.candidate / name
            if marker.is_symlink() or (marker.exists() and not marker.is_file()):
                raise TechnicalFailure(["INVOCATION_HANDOFF_MARKER_INVALID"])
            if marker.is_file():
                marker.unlink()

    def _promote_work_root(self, ctx):
        """Move the preauthorization work child to the existing v0.6 sibling root."""
        if ctx.work.parent != ctx.candidate:
            return None
        prefix = f".{ctx.gse}.candidate."
        if not ctx.candidate.name.startswith(prefix):
            raise TechnicalFailure(["INVOCATION_WORK_ROOT_INVALID"])
        invocation_id = ctx.candidate.name[len(prefix):]
        target = ctx.candidate.parent / f".{ctx.gse}.work.{invocation_id}"
        if target.exists() or target.is_symlink():
            raise TechnicalFailure(["INVOCATION_WORK_ROOT_COLLISION"])
        previous = ctx.work
        previous.rename(target)
        ctx.work = target
        return previous

    @staticmethod
    def _restore_work_root(ctx, previous):
        if previous is None or ctx.work == previous:
            return
        if previous.exists() or previous.is_symlink():
            raise TechnicalFailure(["INVOCATION_WORK_ROOT_RESTORE_FAILED"])
        ctx.work.rename(previous)
        ctx.work = previous

    def _publish_observation(self, ctx):
        self._copy_identity_evidence(ctx)
        prior = ctx.lifecycle_prior or {}
        prior_completeness = prior.get("delivery_completeness", "NOT_EVALUATED")
        approved = ctx.approved or {"srrs": [], "sha256": "", "manifest": [], "summary": {"gse_accession": ctx.gse}}
        workflow = {
            "schema_version": WORKFLOW_SCHEMA, "gse_accession": ctx.gse, "run_identifier": ctx.candidate.name,
            "start_utc": ctx.start or utc(), "end_utc": utc(), "run_mode": "OBSERVATION_ONLY",
            "identity_state": SUCCESS, "preflight_state": "NOT_EVALUATED", "authorization_state": "NOT_AUTHORIZED",
            "download_state": "REUSED_EXISTING", "reconciliation_state": "REUSED_EXISTING", "publication_state": "OBSERVATION_ONLY",
            "download_authorized": "FALSE", "approved_srr_count": len(approved.get("srrs", [])),
            "preflight_resolved_srr_count": 0, "full_resolved_srr_count": 0, "delivered_srr_count": len(approved.get("srrs", [])),
            "publication_approved_srr_count": len(approved.get("srrs", [])), "selected_gsm_count": len(ctx.lifecycle_current.get("selected_gsms", [])),
            "expected_artifact_hash": ctx.lifecycle_current.get("expected_artifacts_sha256", ""), "delivery_completeness": prior_completeness,
            "acquisition_attempt_count": 0, "acquisition_attempts_json": "[]", "expected_file_count": len(ctx.lifecycle_current.get("expected_rows", [])),
            "delivered_file_count": len(ctx.lifecycle_current.get("expected_rows", [])) if prior_completeness == "COMPLETE" else 0,
            "expected_bytes": sum(int(row.get("expected_bytes", 0) or 0) for row in ctx.lifecycle_current.get("expected_rows", [])),
            "delivered_bytes": 0, "preflight_exit_code": "NOT_RUN", "download_exit_code": "NOT_RUN",
            "top_level_result": SUCCESS, "failure_stage": "", "reason_codes": "MATERIAL_SCOPE_UNCHANGED",
            "candidate_relative_path": ctx.candidate.name, "work_relative_path": ctx.work.name, "formal_relative_path": ctx.formal.name,
            "archive_change_class": ctx.lifecycle_decision.get("change_class", "UNCHANGED"),
            "acquisition_action": ctx.lifecycle_decision.get("action", "REUSED_EXISTING"),
            "previous_snapshot_id": prior.get("snapshot_id", ""), "snapshot_id": "", "snapshot_comparison_id": ctx.comparison_id,
        }
        write_tsv(ctx.candidate / "09_manifest/workflow_manifest.tsv", list(workflow), [workflow])
        write_run_summary(ctx.candidate, ctx.identity)
        try:
            self.renamer(ctx.candidate, ctx.formal)
            self.boundary(ctx.formal)
            return SUCCESS
        except Exception:
            return FAILURE

    def _prepare_snapshot_identity(self, ctx, file_rows, delivery_completeness="COMPLETE"):
        if not ctx.snapshot_id:
            return
        approved_srrs = set(ctx.approved.get("srrs", [])) if ctx.approved else set()
        complete_srrs = set(complete_delivered_srrs(sorted(approved_srrs), file_rows))
        if approved_srrs and complete_srrs != approved_srrs:
            return
        ctx.lifecycle_current["accepted_payload_sha256"] = accepted_payload_digest(file_rows)
        relation = "ADDITIVE" if ctx.lifecycle_decision.get("action") == "ADDITIVE_ACQUISITION" else "ROOT"
        relation_reason = "PURE_SUPPORTED_SUPERSET" if relation == "ADDITIVE" else "FIRST_ACCEPTED_V05_SNAPSHOT"
        row = snapshot_identity_row(
            ctx.lifecycle_current, ctx.snapshot_id, ctx.start or utc(), utc(),
            parent=ctx.lifecycle_prior, relation=relation, relation_reason=relation_reason,
            top_level_status=SUCCESS, delivery_completeness=delivery_completeness, formal_location=str(ctx.formal),
            software_version=os.environ.get("SOP_GEO_002_PRODUCT_VERSION", PRODUCT_VERSION),
            toolchain_refs="00_source/phase_ii_metadata_validation/command_manifest.tsv" if ctx.metadata else "",
            supporting_refs="snapshot_comparison.tsv;approved_srrs.sha256;expected_artifacts.sha256;artifact_reconciliation.tsv;delivery_completeness.tsv",
        )
        write_snapshot_identity(ctx.candidate / "09_manifest" / "snapshot_identity.tsv", row)

    def run(self, ctx):
        ctx.start=utc(); ctx.candidate.mkdir(parents=True,exist_ok=True); ctx.work.mkdir(parents=True,exist_ok=True)
        try:
            if ctx.formal_root is None:
                ctx.formal_root = ctx.formal.parent
            if ctx.authorization_handoff is not None:
                validate_proceed_handoff(ctx)
            if ctx.formal.exists(): raise TechnicalFailure(["PUBLICATION_TARGET_EXISTS"])
            if not (ctx.identity / "approved_srrs.txt").is_file():
                if not (ctx.authorized or ctx.authorization_requested):
                    raise TechnicalFailure(["DOWNLOAD_NOT_AUTHORIZED"])
                if ctx.authorization_handoff is not None:
                    ctx.authorized = True
                    self._consume_invocation_controls(ctx)
                self._prepare_lifecycle(ctx)
                if ctx.lifecycle_decision.get("action") == "REUSED_EXISTING":
                    return self._publish_observation(ctx)
                return self._publish_none(ctx)
            ctx.approved=validate_approved(ctx.identity); input_path=ctx.work/"execution_input.csv"; ctx.input_hash=write_execution_input(input_path,ctx.approved)
            summary,pre,resolved,facts,_=validate_metadata_authorization(ctx)
            ctx.expected_rows, ctx.expected_hash = read_expected_artifacts(ctx.metadata, ctx.approved["srrs"])
            self._prepare_lifecycle(ctx)
            if ctx.lifecycle_decision.get("action") == "REUSED_EXISTING":
                return self._publish_observation(ctx)
            ctx.preflight_exit=summary["preflight_exit_code"]; ctx.preflight_resolved=resolved
            ctx.stages["preflight_state"]=SUCCESS
            if ctx.authorized and ctx.authorization_handoff is None:
                # Explicit in-process controller fixtures are the only path
                # allowed to provide an already-authorized context.
                ctx.stages["authorization_state"] = SUCCESS
            expected_bytes=sum(item["expected_bytes"] for item in facts); free=shutil.disk_usage(ctx.work).free
            # v0.6 owns one stable runtime/cache/work root for this occurrence;
            # each acquisition attempt gets a fresh output/log root underneath it.
            full=ctx.work/"full-out"; runtime_root=ctx.work/"runtime"
            ctx.runtime_root=runtime_root; ctx.cache_root=runtime_root/"conda-cache"
            if (ctx.work/"full-out").exists() or (ctx.work/"full-runtime").exists() or runtime_root.exists():
                raise TechnicalFailure(["FRESH_FULL_RUN_ROOT_REQUIRED"])
            runner=self.workflow_runner or FetchngsRuntimeRunner(ctx.tool_root)
            execution_srrs = ctx.delta_srrs or ctx.approved["srrs"]
            execution_input = input_path
            if ctx.delta_srrs:
                execution_input = ctx.work/"additive_execution_input.csv"
                delta_bytes = "".join(srr + "\n" for srr in ctx.delta_srrs).encode("ascii")
                write_execution_input(execution_input, {"bytes": delta_bytes})
                checksum_path, physical_hash = write_execution_checksum(execution_input)
                ctx.physical_execution_mode = "ADDITIVE_DELTA"
                ctx.physical_execution_checksum_path = checksum_path
                ctx.physical_execution_input_hash = physical_hash
            else:
                ctx.physical_execution_mode = "FULL_APPROVED"
                ctx.physical_execution_input_hash = ctx.input_hash
            ctx.execution_input_path = execution_input
            self._copy_identity_evidence(ctx)
            manifest_root = ctx.candidate / "09_manifest"
            shutil.copy2(input_path, manifest_root / "execution_input.csv")
            input_checksum, _ = write_execution_checksum(input_path)
            shutil.copy2(input_checksum, manifest_root / "execution_input.sha256")
            if ctx.delta_srrs:
                shutil.copy2(execution_input, manifest_root / "additive_execution_input.csv")
                shutil.copy2(ctx.physical_execution_checksum_path, manifest_root / "additive_execution_input.sha256")
            self._establish_authorization(ctx)
            control_observations=[]
            for component,expected,observed in (("profile","conda","conda"),("download_method","ftp","ftp"),("max_memory","12.GB","12.GB"),("approved_sha256",ctx.approved["sha256"],ctx.approved["sha256"]),("execution_input_sha256",ctx.approved["sha256"],ctx.input_hash),("physical_execution_input_sha256",ctx.physical_execution_input_hash,ctx.physical_execution_input_hash),("physical_execution_mode",ctx.physical_execution_mode,ctx.physical_execution_mode),("physical_execution_input_file",ctx.execution_input_path.name,ctx.execution_input_path.name),("metadata_validation_state","PASS",summary["validation_state"]),("metadata_download_authorized","FALSE",summary["download_authorized"]),("b2_download_authorization","EXPLICIT","EXPLICIT"),("max_retries","0","0"),("resume","FALSE","FALSE")):
                control_observations.append({"schema_version":SCHEMA,"component":component,"expected":expected,"observed":observed,"executable_path":"","probe_exit_code":0,"sanitized_raw_evidence":observed})
            runtime_estimate_bytes=tree_file_bytes(ctx.metadata)
            required_free_bytes=3*expected_bytes+runtime_estimate_bytes
            for component,value in (("safety_limit_bytes",PHASE_II_MAX_BYTES),("expected_fastq_count",len(facts)),("expected_fastq_bytes",expected_bytes),("preflight_runtime_footprint_bytes",runtime_estimate_bytes),("preflight_free_bytes",free),("required_free_bytes",required_free_bytes)):
                control_observations.append({"schema_version":SCHEMA,"component":component,"expected":str(value),"observed":str(value),"executable_path":"","probe_exit_code":0,"sanitized_raw_evidence":str(value)})
            if expected_bytes>PHASE_II_MAX_BYTES or free<required_free_bytes: raise TechnicalFailure(["DISK_GATE_FAILED"])
            write_workflow_checkpoint(ctx, "ACQUISITION_PREFLIGHT_PASSED", top=STOPPED)
            result = None; code = 1; run_root = None
            # The production runner writes occurrence-local probe controls
            # (CONDARC, framework, asset, and cache roots) immediately.  Own
            # the fresh runtime directory before handing it to the runner;
            # mkdir is no-replace and therefore preserves the fresh-root gate
            # under a concurrent target creation.
            runtime_root.mkdir()
            ctx.observations = (runner.probe(runtime_root) if hasattr(runner, "probe") else []) + control_observations
            if hasattr(runner, "resume_mode"):
                runner.resume_mode = ctx.resume_mode
            emit_stage("FASTQ acquisition")
            for attempt in range(1, 4):
                attempt_root = ctx.work if attempt == 1 else ctx.work / f"attempt-{attempt}"
                attempt_full = full if attempt == 1 else attempt_root / "full-out"
                if attempt_full.exists():
                    raise TechnicalFailure(["FRESH_FULL_RUN_ROOT_REQUIRED"])
                attempt_root.mkdir(parents=True, exist_ok=True)
                ctx.active_attempt = str(attempt)
                ctx.attempts.append({"attempt": attempt, "start_utc": "", "end_utc": "", "approved_set_sha256": ctx.approved["sha256"], "expected_artifact_hash": ctx.expected_hash, "physical_input_sha256": ctx.physical_execution_input_hash, "outcome": "STARTED", "retryable": "", "reason": ""})
                write_workflow_checkpoint(ctx, "ACQUISITION_ATTEMPT_STARTED", top=STOPPED)
                result = runner.run_full(execution_input, attempt_full, attempt_root)
                code = result["exit_code"]
                ctx.download_exit = str(code)
                retryable, retry_reason = (False, "") if code == 0 else classify_acquisition_failure(result)
                ctx.attempts[-1].update({"start_utc": result.get("start_utc", ""), "end_utc": result.get("end_utc", ""),
                                         "outcome": "SUCCESS" if code == 0 else "FAILURE", "retryable": "YES" if retryable else "NO",
                                         "reason": "" if code == 0 else retry_reason})
                ctx.last_attempt = str(attempt); ctx.active_attempt = ""
                if code == 0:
                    full = attempt_full; run_root = attempt_root
                    write_workflow_checkpoint(ctx, "ACQUISITION_OUTPUT_AVAILABLE", top=STOPPED)
                    break
                ctx.last_failure_code = retry_reason; ctx.last_failure_evidence_ref = str(result.get("stderr_path", ""))
                write_workflow_checkpoint(ctx, "ACQUISITION_ATTEMPT_FAILED", top=FAILURE, reasons=[retry_reason])
                if not retryable or attempt == 3:
                    ctx.stages["download_state"] = FAILURE
                    reasons = ["FETCHNGS_EXIT_NONZERO"]
                    if retryable and attempt == 3:
                        reasons.append("ACQUISITION_RETRY_EXHAUSTED")
                    raise TechnicalFailure(reasons)
            provenance=result.get("provenance",{})
            for component,value in (("full_override_sha256",provenance.get("override_config_sha256","")),
                                    ("full_workflow_path_sha256",provenance.get("workflow_path_sha256","")),
                                    ("conda_launcher_shim",provenance.get("conda_launcher_shim","")),
                                    ("conda_launcher_python",provenance.get("conda_launcher_python","")),
                                    ("inherited_conda_state_present",str(provenance.get("inherited_conda_state_present",False)).upper()),
                                    ("removed_active_conda_state",json.dumps(provenance.get("removed_active_conda_state",{}),sort_keys=True,separators=(",",":"))),
                                    ("removed_workflow_path_entries",json.dumps(provenance.get("removed_workflow_path_entries",[]),separators=(",",":")))):
                ctx.observations.append({"schema_version":SCHEMA,"component":component,"expected":value,"observed":value,"executable_path":"","probe_exit_code":0,"sanitized_raw_evidence":value})
            if code: ctx.stages["download_state"]=FAILURE; raise TechnicalFailure(["FETCHNGS_EXIT_NONZERO"])
            validate_zero_retry_trace(result["trace_path"]); validate_retries_count(result["nextflow_log"])
            validate_wget_runtime_version(full)
            full_resolved,_=parse_resolved_sets(full); set_mismatch("FULL_RUN",execution_srrs,full_resolved); ctx.full_resolved=full_resolved; ctx.stages["download_state"]=SUCCESS
            write_workflow_checkpoint(ctx, "QUALIFICATION_IN_PROGRESS", top=STOPPED)
            emit_stage("Artifact qualification and reconciliation")
            full_facts=expected_file_facts(full/"samplesheet/samplesheet.csv")
            expected_execution_facts = [row for row in facts if row.get("srr") in set(execution_srrs)]
            if file_fact_signature(full_facts)!=file_fact_signature(expected_execution_facts): raise TechnicalFailure(["FULL_RUN_FILE_FACT_MISMATCH"])
            source_rows,source_delivered,source_state=reconcile_files(execution_srrs,full_facts,full)
            if ctx.delta_srrs:
                try:
                    ctx.inherited_rows = requalify_inherited_artifacts(ctx.expected_rows, ctx.lifecycle_prior or {}, ctx.gse, ctx.delta_srrs)
                except LifecycleError as error:
                    raise ReviewStop([str(error)]) from error
                source_rows = ctx.inherited_rows + source_rows
                source_delivered = sorted(set(source_delivered) | {row.get("srr") for row in ctx.inherited_rows if row.get("state") == "DELIVERED"})
            ctx.audit_file_rows = source_rows
            negative_rows = [row for row in source_rows if row.get("object_role") == "NEGATIVE_OBJECT" or row.get("state") == "EXTRA"]
            if negative_rows:
                self._delivery_failure(source_rows)
            if not source_delivered:
                if any(row.get("state") == "MISSING" for row in source_rows):
                    self._delivery_failure(source_rows)
                raise TechnicalFailure(sorted({reason for row in source_rows for reason in row.get("reasons", "").split(";") if reason}) or ["NO_QUALIFIED_FASTQ"] , file_rows=source_rows)
            write_workflow_checkpoint(ctx, "QUALIFICATION_COMPLETE", top=STOPPED)
            for name in ("00_source","01_metadata","02_fastq","07_reports","08_logs","09_manifest"): (ctx.candidate/name).mkdir(parents=True,exist_ok=True)
            copytree_contents(ctx.identity/"source",ctx.candidate/"00_source/identity")
            copytree_contents(pre,ctx.candidate/"00_source/fetchngs_preflight")
            metadata_evidence=ctx.candidate/"00_source/phase_ii_metadata_validation"; metadata_evidence.mkdir(parents=True, exist_ok=True)
            for name in ("metadata_validation_summary.tsv","metadata_resolution.tsv","expected_artifacts.tsv","expected_artifacts.sha256",
                         "phase_ii_branch_validation.tsv","run_topology_validation.tsv","runtime_observations.tsv",
                         "command_manifest.tsv","phase_ii_metadata_override.config"):
                source=pathlib.Path(ctx.metadata)/name
                if source.is_file(): shutil.copy2(source,metadata_evidence/name)
            for sub in ("metadata","samplesheet","pipeline_info"):
                if (full/sub).exists(): copytree_contents(full/sub,ctx.candidate/"00_source/fetchngs_full"/sub)
            copytree_contents(run_root/"logs",ctx.candidate/"08_logs")
            copytree_contents(run_root/"reports",ctx.candidate/"07_reports")
            shutil.copy2(run_root/"full_download_override.config",ctx.candidate/"08_logs/full_download_override.config")
            shutil.copy2(run_root/".nextflow.log",ctx.candidate/"08_logs/.nextflow.log")
            for name in ("sample_metadata.tsv","metadata_evidence.tsv","supplementary_candidates.tsv","gsm_selection.tsv","library_metadata.tsv","identity_nodes.tsv","identity_edges.tsv","identity_evidence.tsv","identity_summary.tsv"):
                source = ctx.identity / name
                target = ctx.candidate / "01_metadata" / name
                if source.is_file() and source.resolve() != target.resolve():
                    shutil.copy2(source, target)
            for name in ("approved_srrs.txt","approved_srrs.sha256"): shutil.copy2(ctx.identity/name,ctx.candidate/"09_manifest"/name)
            for name in ("expected_artifacts.tsv", "expected_artifacts.sha256"):
                source = pathlib.Path(ctx.metadata) / name
                if source.is_file(): shutil.copy2(source, ctx.candidate / "09_manifest" / name)
            shutil.copy2(input_path,ctx.candidate/"09_manifest/execution_input.csv")
            if ctx.delta_srrs:
                shutil.copy2(ctx.execution_input_path, ctx.candidate / "09_manifest/additive_execution_input.csv")
                shutil.copy2(ctx.physical_execution_checksum_path, ctx.candidate / "09_manifest/additive_execution_input.sha256")
                verify_execution_evidence(ctx.candidate, ctx.physical_execution_mode, ctx.physical_execution_input_hash)
            fastq=ctx.candidate/"02_fastq"; fastq.mkdir(parents=True,exist_ok=True)
            complete_srrs = sorted(source_delivered)
            ctx.publication_srrs = complete_srrs
            publish_facts = [row for row in full_facts if row.get("srr") in complete_srrs]
            for row in source_rows:
                if row.get("artifact_origin", "CURRENT_ACQUISITION") == "CURRENT_ACQUISITION" and row.get("object_role") == "EXPECTED_OBJECT" and row.get("state") == "DELIVERED" and row.get("srr") in complete_srrs:
                    self.copier(pathlib.Path(row["path"]),fastq/row["basename"])
            candidate_current_rows,candidate_delivered,candidate_state=reconcile_files(ctx.delta_srrs or complete_srrs,publish_facts,fastq)
            candidate_rows = (ctx.inherited_rows + candidate_current_rows) if ctx.delta_srrs else candidate_current_rows
            if candidate_state!=SUCCESS or (ctx.delta_srrs and sorted(set(candidate_delivered) | {row.get("srr") for row in ctx.inherited_rows if row.get("state") == "DELIVERED"})!=complete_srrs) or (not ctx.delta_srrs and candidate_delivered!=complete_srrs): self._delivery_failure(candidate_rows)
            ctx.stages["reconciliation_state"]=SUCCESS
            self._prepare_snapshot_identity(ctx, candidate_rows)
            previous_work = self._promote_work_root(ctx)
            try:
                write_workflow_checkpoint(ctx, "TERMINAL_RECORDS_COMPLETE", top=STOPPED)
            except Exception:
                self._restore_work_root(ctx, previous_work)
                raise
            write_workflow_checkpoint(ctx, "PUBLICATION_READY", top=STOPPED)
            emit_stage("Formal publication")
            persist_status(ctx,STOPPED,["PUBLICATION_NOT_COMPLETED"],file_rows=candidate_rows)
            identity_relative = None
            try:
                identity_relative = ctx.identity.resolve().relative_to(ctx.candidate.resolve())
            except ValueError:
                pass
            try: self.renamer(ctx.candidate,ctx.formal)
            except Exception as error:
                reason=getattr(error,"reason","PUBLICATION_RENAME_FAILED"); ctx.stages["publication_state"]=FAILURE; ctx.checkpoint_stage="PUBLICATION_FAILED_CANDIDATE_RETAINED"; ctx.last_failure_code=reason; ctx.last_failure_evidence_ref=str(ctx.candidate)
                persist_status(ctx,FAILURE,[reason],file_rows=candidate_rows); raise TechnicalFailure([reason],file_rows=candidate_rows) from error
            try:
                self.boundary(ctx.formal)
                formal_current_rows,formal_delivered,formal_state=reconcile_files(ctx.delta_srrs or complete_srrs,publish_facts,ctx.formal/"02_fastq")
                formal_rows = (ctx.inherited_rows + formal_current_rows) if ctx.delta_srrs else formal_current_rows
                if formal_state!=SUCCESS or (ctx.delta_srrs and sorted(set(formal_delivered) | {row.get("srr") for row in ctx.inherited_rows if row.get("state") == "DELIVERED"})!=complete_srrs) or (not ctx.delta_srrs and formal_delivered!=complete_srrs): raise TechnicalFailure(["POST_PUBLICATION_VERIFICATION_FAILED"])
                verify_execution_evidence(ctx.formal, ctx.physical_execution_mode, ctx.physical_execution_input_hash)
                ctx.candidate=ctx.formal; ctx.stages["publication_state"]=SUCCESS
                if identity_relative is not None:
                    ctx.identity = ctx.formal / identity_relative
                ctx.checkpoint_stage = "ACCEPTED_FORMAL_CLOSE"
                persist_status(ctx,SUCCESS,[],file_rows=formal_rows)
                self._inventory(ctx,formal_rows)
            except Exception as error:
                reasons=["POST_PUBLICATION_VERIFICATION_FAILED"]
                if ctx.formal.exists():
                    recovered=False
                    for attempt in range(3):
                        recovery=ctx.work.parent/("."+ctx.gse+".recovery."+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+f".{attempt}")
                        try:
                            self.renamer(ctx.formal,recovery); ctx.candidate=recovery
                            if identity_relative is not None:
                                ctx.identity = recovery / identity_relative
                            recovered=True; break
                        except AtomicRenameError as recovery_error:
                            if recovery_error.errno!=errno.EEXIST: break
                    if not recovered: reasons.append("RECOVERY_RENAME_FAILED")
                ctx.stages["publication_state"]=FAILURE
                ctx.last_failure_code = reasons[0] if reasons else "POST_PUBLICATION_VERIFICATION_FAILED"
                ctx.last_failure_evidence_ref = str(ctx.candidate)
                ctx.checkpoint_stage = "PUBLICATION_FAILED_CANDIDATE_RETAINED"
                if ctx.candidate.exists(): persist_status(ctx,FAILURE,reasons,file_rows=formal_rows if "formal_rows" in locals() else [])
                raise TechnicalFailure(reasons,file_rows=formal_rows if "formal_rows" in locals() else []) from error
            return SUCCESS
        except ReviewStop as error:
            ctx.last_failure_code = error.reasons[0] if error.reasons else "REVIEW_STOP"
            ctx.last_failure_evidence_ref = str(ctx.candidate)
            if not ctx.checkpoint_stage:
                ctx.checkpoint_stage = "ACQUISITION_ATTEMPT_FAILED" if ctx.attempts else "SCOPE_AUTH_FROZEN"
            stage="preflight_state" if any(code.startswith("PREFLIGHT") for code in error.reasons) else "download_state" if any(code.startswith("FULL_RUN") for code in error.reasons) else "reconciliation_state"; ctx.stages[stage]=STOPPED
            if ctx.approved:
                persist_status(ctx,STOPPED,error.reasons,error.negative,error.file_rows)
            return STOPPED
        except TechnicalFailure as error:
            ctx.last_failure_code = error.reasons[0] if error.reasons else "TECHNICAL_FAILURE"
            ctx.last_failure_evidence_ref = str(ctx.candidate)
            if not ctx.checkpoint_stage:
                ctx.checkpoint_stage = "ACQUISITION_ATTEMPT_FAILED" if ctx.attempts else "SCOPE_AUTH_FROZEN"
            if error.observations: ctx.observations=error.observations
            if ctx.approved: persist_status(ctx,FAILURE,error.reasons,file_rows=error.file_rows); return FAILURE
            return FAILURE
        except Exception:
            if ctx.approved: persist_status(ctx,FAILURE,["UNEXPECTED_TECHNICAL_FAILURE"])
            return FAILURE

    def resume(self, formal_root, project_root, gse_accession="", tool_root=None):
        """Resume one recorded unfinished occurrence or complete its publication.

        All scientific scope and input facts come from the immutable candidate
        records and workflow_manifest.tsv.  No discovery, selection or new
        expected-artifact computation is performed here.
        """
        root = pathlib.Path(formal_root).expanduser().resolve()
        candidates = discover_resumable_candidates(root, gse_accession or None)
        selected = select_resumable_candidate(candidates, gse_accession or None)
        if selected.get("status") != "RESUMABLE":
            return FAILURE if selected.get("status") == "AMBIGUOUS" else STOPPED
        record = selected["candidate"]["record"]
        row = record["row"]; paths = record["paths"]; candidate = paths["candidate"]
        manifests = candidate / "09_manifest"
        try:
            if row.get("toolchain_parameter_sha256") != toolchain_parameter_hash():
                raise TechnicalFailure(["RECOVERY_TOOLCHAIN_OR_PARAMETER_DRIFT"])
            for owned in (paths.get("owned_runtime_root"), paths.get("owned_cache_root")):
                if owned is not None:
                    try: owned.relative_to(paths["work"])
                    except ValueError: raise TechnicalFailure(["RECOVERY_OWNED_ROOT_INVALID"])
            approved_path = manifests / "approved_srrs.txt"
            approved_bytes = approved_path.read_bytes()
            approved_srrs = approved_bytes.decode("ascii").splitlines()
            checksum = (manifests / "approved_srrs.sha256").read_text(encoding="ascii").strip().split()
            if checksum != [row["approved_srrs_sha256"], "approved_srrs.txt"] or file_hash(approved_path) != row["approved_srrs_sha256"]:
                raise TechnicalFailure(["RECOVERY_APPROVED_HASH_INVALID"])
            if approved_srrs != sorted(set(approved_srrs)):
                raise TechnicalFailure(["RECOVERY_APPROVED_SET_INVALID"])
            manifest_rows = read_tsv(manifests / "accession_manifest.tsv")
            summary_rows = read_tsv(candidate / "01_metadata" / "identity_summary.tsv")
            if len(summary_rows) != 1:
                raise TechnicalFailure(["RECOVERY_IDENTITY_RECORD_INVALID"])
            approved = {"srrs": approved_srrs, "sha256": row["approved_srrs_sha256"], "bytes": approved_bytes,
                        "manifest": manifest_rows, "summary": summary_rows[0]}
            expected_rows, expected_hash = read_expected_artifacts(manifests, approved_srrs)
            if expected_hash != row["expected_artifacts_sha256"]:
                raise TechnicalFailure(["RECOVERY_EXPECTED_HASH_INVALID"])
            canonical_scope = current_scope(row["gse_accession"], candidate / "01_metadata", manifests, [])
            for field in ("selected_gsm_set_sha256", "identity_scope_sha256", "approved_srrs_sha256", "expected_artifacts_sha256"):
                if canonical_scope.get(field) != row.get(field):
                    raise TechnicalFailure(["RECOVERY_CANONICAL_SCOPE_DRIFT"])
            execution_inputs = record["execution_inputs"]
            physical_input = execution_inputs["physical_input"]
            selected_gsms = canonical_scope.get("selected_gsms", [])
            ctx = Context(row["gse_accession"], candidate / "01_metadata", candidate, paths["work"], paths["formal"], pathlib.Path(project_root).resolve(), pathlib.Path(tool_root or os.environ.get("SOP_GEO_002_TOOL_ROOT", ".")).resolve(), manifests, True)
            ctx.resume_mode = True; ctx.start = row.get("start_utc", "") or utc(); ctx.formal_root = root
            for stage in ("identity_state", "preflight_state", "authorization_state", "download_state", "reconciliation_state", "publication_state"):
                if row.get(stage):
                    ctx.stages[stage] = row[stage]
            ctx.operation_occurrence_id = row["operation_occurrence_id"]; ctx.observation_id = row["observation_id"]; ctx.comparison_id = row["comparison_id"]
            ctx.approved = approved; ctx.expected_rows = expected_rows; ctx.expected_hash = expected_hash
            ctx.input_hash = execution_inputs["full_hash"]; ctx.execution_input_path = physical_input
            ctx.physical_execution_mode = execution_inputs["mode"]; ctx.physical_execution_input_hash = execution_inputs["physical_hash"]
            ctx.lifecycle_current = {"gse_accession": ctx.gse, "selected_gsms": sorted(set(selected_gsms)),
                                     "selected_gsm_set_sha256": row.get("selected_gsm_set_sha256", ""),
                                     "identity_scope_sha256": row.get("identity_scope_sha256", ""),
                                     "approved_srrs_sha256": row.get("approved_srrs_sha256", ""),
                                     "expected_artifacts_sha256": row.get("expected_artifacts_sha256", ""),
                                     "expected_rows": expected_rows, "approved_srrs": approved_srrs}
            ctx.lifecycle_decision = {"action": row.get("acquisition_action", ""), "change_class": row.get("archive_change_class", "")}
            ctx.snapshot_id = row.get("snapshot_id", ""); ctx.runtime_root = paths["owned_runtime_root"]; ctx.cache_root = paths["owned_cache_root"]
            try:
                ctx.attempts = json.loads(row.get("attempt_history_json", "[]"))
            except json.JSONDecodeError as error:
                raise TechnicalFailure(["RECOVERY_ATTEMPT_HISTORY_INVALID"]) from error
            ctx.last_attempt = row.get("last_attempt", "")
            ctx.lifecycle_rows = read_tsv(manifests / "snapshot_comparison.tsv") if (manifests / "snapshot_comparison.tsv").is_file() else []
            facts = [{"srr": item.get("srr_accession", ""), "basename": item.get("expected_local_basename", ""),
                      "remote_md5": item.get("source_md5", ""), "expected_bytes": int(item.get("expected_bytes", 0) or 0),
                      "url": item.get("source_url", ""), "remote_path": item.get("fetchngs_remote_path", "") or item.get("source_url", ""),
                      "remote_basename": item.get("source_basename", ""), "local_basename": item.get("expected_local_basename", ""),
                      "library_layout": item.get("library_layout", ""), "mate": item.get("artifact_role", "")}
                     for item in expected_rows]
            ctx.audit_file_rows, delivered, state = reconcile_files(approved_srrs, facts, candidate / "02_fastq")
            complete_srrs = complete_delivered_srrs(approved_srrs, ctx.audit_file_rows)
            max_attempt = max([int(item.get("attempt", 0)) for item in ctx.attempts] or [0])
            if complete_srrs != approved_srrs:
                if max_attempt >= 3:
                    ctx.last_failure_code = "ACQUISITION_RETRY_EXHAUSTED"; ctx.checkpoint_stage = "TERMINAL_NON_RESUMABLE"
                    write_workflow_checkpoint(ctx, "TERMINAL_NON_RESUMABLE", top=FAILURE, reasons=[ctx.last_failure_code])
                    persist_status(ctx, FAILURE, [ctx.last_failure_code], file_rows=ctx.audit_file_rows)
                    return FAILURE
                runner = self.workflow_runner or FetchngsRuntimeRunner(ctx.tool_root)
                ctx.stages.update({"preflight_state": SUCCESS, "authorization_state": SUCCESS})
                expected_bytes = sum(int(item.get("expected_bytes", 0) or 0) for item in facts)
                if expected_bytes > PHASE_II_MAX_BYTES or shutil.disk_usage(paths["work"]).free < 3 * expected_bytes:
                    raise TechnicalFailure(["DISK_GATE_FAILED"])
                if ctx.runtime_root is None: raise TechnicalFailure(["RECOVERY_RUNTIME_ROOT_INVALID"])
                ctx.runtime_root.mkdir(parents=True, exist_ok=True)
                ctx.observations = runner.probe(ctx.runtime_root) if hasattr(runner, "probe") else []
                if hasattr(runner, "resume_mode"): runner.resume_mode = True
                emit_stage("FASTQ acquisition")
                execution_srrs = [item for item in (physical_input.read_text(encoding="ascii").splitlines()) if item]
                for attempt in range(max_attempt + 1, 4):
                    attempt_root = paths["work"] if attempt == 1 else paths["work"] / f"attempt-{attempt}"
                    attempt_full = paths["work"] / "full-out" if attempt == 1 else attempt_root / "full-out"
                    if attempt_full.exists(): raise TechnicalFailure(["FRESH_FULL_RUN_ROOT_REQUIRED"])
                    attempt_root.mkdir(parents=True, exist_ok=True)
                    ctx.active_attempt = str(attempt)
                    ctx.attempts.append({"attempt": attempt, "start_utc": "", "end_utc": "", "approved_set_sha256": ctx.approved["sha256"], "expected_artifact_hash": ctx.expected_hash, "physical_input_sha256": ctx.physical_execution_input_hash, "outcome": "STARTED", "retryable": "", "reason": ""})
                    write_workflow_checkpoint(ctx, "ACQUISITION_ATTEMPT_STARTED", top=STOPPED)
                    result = runner.run_full(physical_input, attempt_full, attempt_root)
                    code = result["exit_code"]; ctx.download_exit = str(code)
                    retryable, retry_reason = (False, "") if code == 0 else classify_acquisition_failure(result)
                    ctx.attempts[-1].update({"start_utc": result.get("start_utc", ""), "end_utc": result.get("end_utc", ""), "outcome": "SUCCESS" if code == 0 else "FAILURE", "retryable": "YES" if retryable else "NO", "reason": "" if code == 0 else retry_reason})
                    ctx.active_attempt = ""; ctx.last_attempt = str(attempt)
                    if code == 0:
                        write_workflow_checkpoint(ctx, "ACQUISITION_OUTPUT_AVAILABLE", top=STOPPED)
                        full_resolved, _ = parse_resolved_sets(attempt_full); set_mismatch("FULL_RUN", execution_srrs, full_resolved); ctx.full_resolved = full_resolved
                        new_facts = expected_file_facts(attempt_full / "samplesheet" / "samplesheet.csv")
                        expected_execution = [item for item in facts if item.get("srr") in set(execution_srrs)]
                        if file_fact_signature(new_facts) != file_fact_signature(expected_execution): raise TechnicalFailure(["FULL_RUN_FILE_FACT_MISMATCH"])
                        new_rows, _, _ = reconcile_files(execution_srrs, new_facts, attempt_full)
                        for item in new_rows:
                            if item.get("state") == "DELIVERED": self.copier(pathlib.Path(item["path"]), candidate / "02_fastq" / item["basename"])
                        ctx.audit_file_rows, delivered, state = reconcile_files(approved_srrs, facts, candidate / "02_fastq")
                        break
                    ctx.last_failure_code = retry_reason; ctx.last_failure_evidence_ref = str(result.get("stderr_path", ""))
                    write_workflow_checkpoint(ctx, "ACQUISITION_ATTEMPT_FAILED", top=FAILURE, reasons=[retry_reason])
                    if not retryable or attempt == 3: raise TechnicalFailure(["FETCHNGS_EXIT_NONZERO"])
                complete_srrs = complete_delivered_srrs(approved_srrs, ctx.audit_file_rows)
            if complete_srrs != approved_srrs:
                raise TechnicalFailure(["RECOVERY_OUTPUT_INCOMPLETE"], file_rows=ctx.audit_file_rows)
            ctx.publication_srrs = sorted(complete_srrs); ctx.stages.update({"download_state": SUCCESS, "reconciliation_state": SUCCESS})
            write_workflow_checkpoint(ctx, "QUALIFICATION_COMPLETE", top=STOPPED)
            previous_work = self._promote_work_root(ctx)
            try:
                write_workflow_checkpoint(ctx, "TERMINAL_RECORDS_COMPLETE", top=STOPPED)
            except Exception:
                self._restore_work_root(ctx, previous_work)
                raise
            write_workflow_checkpoint(ctx, "PUBLICATION_READY", top=STOPPED)
            emit_stage("Formal publication")
            persist_status(ctx, STOPPED, ["PUBLICATION_NOT_COMPLETED"], file_rows=ctx.audit_file_rows)
            self.renamer(candidate, paths["formal"])
            self.boundary(paths["formal"])
            formal_rows, formal_delivered, formal_state = reconcile_files(approved_srrs, facts, paths["formal"] / "02_fastq")
            if formal_state != SUCCESS or formal_delivered != approved_srrs:
                raise TechnicalFailure(["POST_PUBLICATION_VERIFICATION_FAILED"], file_rows=formal_rows)
            ctx.candidate = paths["formal"]; ctx.identity = paths["formal"] / "01_metadata"; ctx.metadata = paths["formal"] / "09_manifest"
            ctx.stages["publication_state"] = SUCCESS; ctx.checkpoint_stage = "ACCEPTED_FORMAL_CLOSE"
            ctx.audit_file_rows = formal_rows; persist_status(ctx, SUCCESS, [], file_rows=formal_rows); self._inventory(ctx, formal_rows)
            return SUCCESS
        except (ReviewStop, TechnicalFailure, LifecycleError, OSError) as error:
            reasons = getattr(error, "reasons", ["RECOVERY_FAILED"])
            ctx = locals().get("ctx")
            if ctx is not None and getattr(ctx, "approved", None) and (ctx.candidate.exists() or paths["formal"].exists()):
                if paths["formal"].exists() and (ctx.candidate == paths["formal"] or not ctx.candidate.exists()):
                    recovery = paths["formal"].parent / ("." + ctx.gse + ".recovery." + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
                    try:
                        self.renamer(paths["formal"], recovery); ctx.candidate = recovery
                    except Exception:
                        reasons = list(reasons) + ["RECOVERY_RENAME_FAILED"]
                ctx.last_failure_code = reasons[0] if reasons else "RECOVERY_FAILED"
                ctx.checkpoint_stage = "TERMINAL_NON_RESUMABLE" if ctx.last_attempt == "3" else "ACQUISITION_ATTEMPT_FAILED"
                persist_status(ctx, FAILURE, reasons, file_rows=getattr(ctx, "audit_file_rows", []))
            return FAILURE

    def _publish_none(self, ctx):
        """Publish a metadata-only NONE project only for conclusive absence."""
        summary_rows = read_tsv(ctx.identity / "identity_summary.tsv")
        manifest = read_tsv(ctx.identity / "accession_manifest.tsv")
        if len(summary_rows) != 1 or summary_rows[0].get("schema_version") != SCHEMA:
            raise TechnicalFailure(["NONE_IDENTITY_RECORD_INVALID"])
        summary = summary_rows[0]
        selected = [row for row in manifest if row.get("selection_state") == "SELECTED"]
        if not selected or any(row.get("srr_accession") for row in selected):
            raise ReviewStop(["NONE_CONCLUSION_NOT_CONCLUSIVE"], file_rows=[])
        if any(row.get("availability_state") != "NOT_AVAILABLE" for row in selected):
            raise ReviewStop(["NONE_CONCLUSION_NOT_CONCLUSIVE"], file_rows=[])
        ctx.approved = {"srrs": [], "sha256": "", "bytes": b"", "manifest": manifest, "summary": summary}
        ctx.expected_rows = []; ctx.expected_hash = ""; ctx.publication_srrs = []
        ctx.input_hash = ""; ctx.preflight_exit = "NOT_RUN"; ctx.download_exit = "NOT_RUN"
        ctx.stages.update({"preflight_state": SUCCESS, "authorization_state": SUCCESS,
                           "download_state": SUCCESS, "reconciliation_state": SUCCESS})
        for name in ("00_source", "01_metadata", "02_fastq", "07_reports", "08_logs", "09_manifest"):
            (ctx.candidate / name).mkdir(parents=True, exist_ok=True)
        if (ctx.identity / "source").is_dir():
            copytree_contents(ctx.identity / "source", ctx.candidate / "00_source/identity")
        for name in ("sample_metadata.tsv", "metadata_evidence.tsv", "supplementary_candidates.tsv", "gsm_selection.tsv", "library_metadata.tsv",
                     "identity_nodes.tsv", "identity_edges.tsv", "identity_evidence.tsv", "identity_summary.tsv", "accession_manifest.tsv"):
            source = ctx.identity / name
            if source.is_file():
                target = ctx.candidate / "01_metadata" / name
                if source.resolve() != target.resolve(): shutil.copy2(source, target)
        self._prepare_snapshot_identity(ctx, [], delivery_completeness="NONE")
        persist_status(ctx, STOPPED, ["PUBLICATION_NOT_COMPLETED"])
        try:
            self.renamer(ctx.candidate, ctx.formal)
            self.boundary(ctx.formal)
            ctx.candidate = ctx.formal; ctx.stages["publication_state"] = SUCCESS
            persist_status(ctx, SUCCESS, [])
            self._inventory(ctx, [])
            return SUCCESS
        except Exception as error:
            reason = getattr(error, "reason", "PUBLICATION_RENAME_FAILED")
            ctx.stages["publication_state"] = FAILURE
            if ctx.candidate.exists():
                persist_status(ctx, FAILURE, [reason])
            return FAILURE
    def _delivery_failure(self, rows):
        reasons=sorted({reason for row in rows for reason in row.get("reasons","").split(";") if reason})
        extras=[{"srr_accession":row.get("srr",""),"object_kind":"DELIVERED_EXTRA_SRR","object_role":"NEGATIVE_OBJECT","reason_codes":row.get("reasons","") or "UNAPPROVED_FASTQ","negative_object_basename":row.get("basename",""),"negative_object_relative_path":row.get("relative_path",row.get("path",""))} for row in rows if row.get("object_role")=="NEGATIVE_OBJECT" or row.get("state")=="EXTRA"]
        missing=[{"srr_accession":row.get("srr","") or "","object_kind":"DELIVERED_MISSING_SRR","object_role":"IDENTITY_NEGATIVE","reason_codes":row.get("reasons","") or "FASTQ_MISSING"} for row in rows if row.get("object_role")!="NEGATIVE_OBJECT" and row.get("state")=="MISSING"]
        if extras or missing:
            review_reasons=(["DELIVERED_EXTRA_SRR"] if extras else [])+(["DELIVERED_MISSING_SRR"] if missing else [])+reasons
            raise ReviewStop(sorted(set(review_reasons)),extras+missing,rows)
        raise TechnicalFailure(reasons or ["DELIVERY_TECHNICAL_FAILURE"],file_rows=rows)
    def _inventory(self,ctx,fastq_rows):
        inventory=ctx.formal/"09_manifest/artifact_inventory.tsv"; known={"02_fastq/"+row["basename"]:row for row in fastq_rows}; rows=[]
        identities={row.get("srr_accession",""):(row.get("gsm_accession",""),row.get("srx_accession","")) for row in ctx.approved["manifest"] if row.get("approval_state")=="APPROVED"}
        for path in canonical_project_files(ctx.formal):
            if not path.is_file() or path==inventory: continue
            relative=str(path.relative_to(ctx.formal)); item=known.get(relative); gsm,srx=identities.get(item.get("srr","") if item else "",("",""))
            rows.append({"schema_version":SCHEMA,"relative_path":relative,"artifact_type":"FASTQ" if item else "EVIDENCE","gse_accession":ctx.gse,"gsm_accession":gsm,"srx_accession":srx,"srr_accession":item.get("srr","") if item else "","library_layout":item.get("library_layout","") if item else "","mate":item.get("mate","") if item else "","remote_path":item.get("remote_path","") if item else "","remote_basename":item.get("remote_basename","") if item else "","local_basename":item.get("basename","") if item else "","file_size":path.stat().st_size,"sha256":file_hash(path),"remote_source_md5":item.get("remote_md5","") if item else "","local_md5":item.get("local_md5","") if item else "","checksum_result":"PASS" if item else "NOT_APPLICABLE","gzip_integrity_result":item.get("gzip","") if item else "NOT_APPLICABLE","provenance_source":"formal post-rename reconciliation" if item else "delivery control layer","creation_retrieval_utc":utc()})
        write_tsv(inventory,list(rows[0]),rows)


def parse_args(argv=None):
    parser=argparse.ArgumentParser()
    for name in ("gse","identity-dir","metadata-validation-dir","candidate","work","formal","project-root","formal-root","resume-candidate"): parser.add_argument("--"+name)
    parser.add_argument("--proceed-handoff")
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args(argv)
    if args.resume:
        if not args.formal_root or not args.project_root:
            parser.error("--resume requires --formal-root and --project-root")
        return args
    required = {"gse": args.gse, "identity_dir": args.identity_dir, "metadata_validation_dir": args.metadata_validation_dir,
                "candidate": args.candidate, "work": args.work, "formal": args.formal, "project_root": args.project_root}
    missing = [name for name, value in required.items() if not value]
    if missing or not args.proceed_handoff:
        parser.error("ordinary delivery requires frozen inputs and the launcher's Proceed handoff")
    return args
def main(argv=None):
    args=parse_args(argv); tool=os.environ.get("SOP_GEO_002_TOOL_ROOT","")
    controller = DeliveryController()
    if args.resume:
        state = controller.resume(args.formal_root, args.project_root, args.gse or "", tool or None)
        print(f"resume status: {state}", file=sys.stderr if state != SUCCESS else sys.stdout)
        return EXIT_CODES[state]
    ctx=Context(args.gse,pathlib.Path(args.identity_dir).resolve(),pathlib.Path(args.candidate).resolve(),pathlib.Path(args.work).resolve(),pathlib.Path(args.formal).resolve(),pathlib.Path(args.project_root).resolve(),pathlib.Path(tool),pathlib.Path(args.metadata_validation_dir).resolve(),False)
    ctx.formal_root = ctx.formal.parent
    ctx.authorization_handoff = pathlib.Path(args.proceed_handoff).resolve()
    state=controller.run(ctx); print(f"delivery status: {state}; candidate={ctx.candidate}; work={ctx.work}",file=sys.stderr if state!=SUCCESS else sys.stdout); return EXIT_CODES[state]
if __name__=="__main__": raise SystemExit(main())
