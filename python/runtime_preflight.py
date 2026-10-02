#!/usr/bin/env python3
"""Capability-based host preflight and controlled workflow environment."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import pathlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass


SCHEMA = "1.1.0"
FETCHNGS_VERSION = "1.13.0"
FETCHNGS_COMMIT = "955c892d80927cee633765e6e390f9cc6b7235c9"
NEXTFLOW_SYNTAX_PARSER = "v1"
NEXTFLOW_SYNTAX_PARSER_REASON = "fetchngs 1.13.0 controlled projection"
PROJECTION_FIELDS = ("schema_version", "path", "mode", "bytes", "sha256")
CAPABILITIES = {
    "Rscript": ("Rscript", ["--version"]),
    "Python": ("python3", ["--version"]),
    "Java": ("java", ["-version"]),
    "Nextflow": ("nextflow", ["-version"]),
    "GNU-wget": ("wget", ["--version"]),
}
REQUIRED_CAPABILITIES = {"Rscript", "Python", "Java", "Nextflow", "GNU-wget", "MD5"}
PYTHON_EPOCH_MILLISECONDS_PROGRAM = "import time; print(time.time_ns() // 1_000_000)"
MIN_PYTHON_VERSION = (3, 11)


class PreflightError(RuntimeError):
    pass


@dataclass(frozen=True)
class Capability:
    component: str
    executable: pathlib.Path
    version: str
    raw: str


def _python_version_parts(version: str) -> tuple[int, ...]:
    match = re.fullmatch(r"([0-9]+)(?:\.([0-9]+))(?:\.([0-9]+))?", str(version).strip())
    if not match:
        return ()
    return tuple(int(part) for part in match.groups("") if part != "")


def require_supported_python(python_executable: pathlib.Path | None = None,
                             version: str | None = None) -> tuple[int, ...]:
    """Fail early for the actual interpreter below the supported minimum."""
    executable = pathlib.Path(python_executable or sys.executable).resolve()
    if version is None:
        info = sys.version_info
        version = f"{info.major}.{info.minor}.{info.micro}"
    parts = _python_version_parts(version)
    if not parts or parts[:2] < MIN_PYTHON_VERSION:
        raise PreflightError(
            f"SOP-GEO-002: Python >= 3.11 is required; found Python {version} at {executable}."
        )
    return parts


def _host_nxf_home() -> str:
    configured = os.environ.get("SOP_GEO_002_NXF_HOME", "") or str(pathlib.Path.home() / ".nextflow")
    path = pathlib.Path(configured).expanduser()
    if path.exists() and not path.is_dir():
        raise PreflightError("NXF_HOME_NOT_DIRECTORY:" + str(path))
    return str(path.resolve())


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _version(component: str, raw: str) -> str:
    patterns = {
        "Rscript": r"Rscript \(R\) version ([0-9]+(?:\.[0-9]+)+)",
        "Python": r"Python ([0-9]+(?:\.[0-9]+)+)",
        "Java": r'version "([0-9]+(?:\.[0-9]+)+)',
        "Nextflow": r"version\s+([0-9]+(?:\.[0-9]+)+)",
        "GNU-wget": r"GNU Wget ([0-9]+(?:\.[0-9]+)+)",
    }
    match = re.search(patterns[component], raw, re.I)
    return match.group(1) if match else "UNPARSED"


def _probe_environment(work_root: pathlib.Path) -> dict[str, str]:
    environment = os.environ.copy()
    for key in list(environment):
        if key.startswith("CONDA_") or key.startswith("NXF_") or key in {"JAVA_HOME", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE"}:
            environment.pop(key, None)
    # A normal Nextflow installation already carries or locates its framework.
    # The host runtime can initialize its own cache. Directory absence does
    # not imply an absent framework (packaged launchers may carry it elsewhere).
    # GEO-002 neither precreates this cache nor installs a framework fallback.
    host_nxf_home = _host_nxf_home()
    if host_nxf_home:
        environment["NXF_HOME"] = host_nxf_home
    # Some host-provided Nextflow launchers select a cached version through
    # NXF_VER. Only an explicit host hint is passed; there is no bundle pin or
    # download fallback.
    host_nxf_version = os.environ.get("SOP_GEO_002_NEXTFLOW_VERSION_HINT", "")
    if host_nxf_version:
        environment["NXF_VER"] = host_nxf_version
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return environment


def _isolated_python_environment(environment: dict[str, str]) -> dict[str, str]:
    isolated = dict(environment)
    for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE"):
        isolated.pop(key, None)
    isolated["PYTHONNOUSERSITE"] = "1"
    isolated["PYTHONDONTWRITEBYTECODE"] = "1"
    return isolated


def _probe(command: list[str], cwd: pathlib.Path, environment: dict[str, str] | None = None) -> tuple[int, str]:
    result = subprocess.run(command, cwd=cwd, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    return result.returncode, result.stdout.strip()


def _probe_md5sum(executable: pathlib.Path, work_root: pathlib.Path, environment: dict[str, str] | None = None) -> tuple[int, str]:
    """Verify the exact ``md5sum -c`` operation used by the FTP process."""
    work_root = pathlib.Path(work_root).resolve()
    probe_input = work_root / ".sop-geo-002-md5sum-probe.input"
    probe_checks = work_root / ".sop-geo-002-md5sum-probe.md5"
    payload = b"SOP-GEO-002 md5sum capability probe\n"
    probe_input.write_bytes(payload)
    probe_checks.write_text(hashlib.md5(payload).hexdigest() + "  " + probe_input.name + "\n", encoding="ascii")
    try:
        code, raw = _probe([str(executable), "-c", str(probe_checks)], work_root, environment)
    finally:
        probe_input.unlink(missing_ok=True)
        probe_checks.unlink(missing_ok=True)
    return code, raw


def portable_epoch_millis(python_executable: pathlib.Path, cwd: pathlib.Path, environment: dict[str, str] | None = None) -> str:
    """Return epoch milliseconds from the resolved host Python capability."""
    executable = pathlib.Path(python_executable).resolve()
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise PreflightError("PYTHON_EPOCH_MILLISECONDS_FAILED:executable unavailable:" + str(executable))
    try:
        result = subprocess.run(
            [str(executable), "-E", "-S", "-c", PYTHON_EPOCH_MILLISECONDS_PROGRAM],
            cwd=pathlib.Path(cwd),
            env=_isolated_python_environment(environment or os.environ.copy()),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    except OSError as error:
        raise PreflightError("PYTHON_EPOCH_MILLISECONDS_FAILED:" + str(error)) from error
    output = result.stdout.splitlines()
    if result.returncode != 0:
        detail = result.stdout.strip().replace("\t", " ").replace("\n", " | ")[:500]
        raise PreflightError(f"PYTHON_EPOCH_MILLISECONDS_FAILED:exit={result.returncode}:{detail}")
    if len(output) != 1 or not re.fullmatch(r"[0-9]{13}", output[0]):
        detail = result.stdout.strip().replace("\t", " ").replace("\n", " | ")[:500]
        raise PreflightError("PYTHON_EPOCH_MILLISECONDS_INVALID:" + detail)
    return output[0]


def resolve_capabilities(work_root: pathlib.Path) -> tuple[dict[str, Capability], list[dict[str, str]]]:
    work_root = pathlib.Path(work_root).resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    environment = _probe_environment(work_root)
    capabilities: dict[str, Capability] = {}
    rows = []
    for component, (program, args) in CAPABILITIES.items():
        found = shutil.which(program)
        if not found:
            rows.append({"schema_version": SCHEMA, "component": component, "status": "MISSING", "version": "", "executable_path": "", "probe_exit_code": "127", "sanitized_raw_evidence": f"{program} not found on PATH"})
            continue
        executable = pathlib.Path(found).resolve()
        code, raw = _probe([str(executable), *args], work_root, environment)
        version = _version(component, raw)
        status = "PASS" if code == 0 and version != "UNPARSED" else "FAIL"
        if component == "Python" and status == "PASS":
            require_supported_python(executable, version)
        rows.append({"schema_version": SCHEMA, "component": component, "status": status, "version": version, "executable_path": str(executable), "probe_exit_code": str(code), "sanitized_raw_evidence": raw[:500].replace("\t", " ").replace("\n", " | ")})
        if status == "PASS":
            capabilities[component] = Capability(component, executable, version, raw)

    md5_program = shutil.which("md5sum")
    if md5_program:
        executable = pathlib.Path(md5_program).resolve()
        version_code, version_raw = _probe([str(executable), "--version"], work_root, environment)
        check_code, check_raw = _probe_md5sum(executable, work_root, environment)
        code = version_code if version_code else check_code
        raw = f"version: {version_raw}; md5sum -c functional probe: {check_raw}"
        rows.append({"schema_version": SCHEMA, "component": "MD5", "status": "PASS" if version_code == 0 and check_code == 0 else "FAIL", "version": "host-md5sum", "executable_path": str(executable), "probe_exit_code": str(code), "sanitized_raw_evidence": raw[:500].replace("\t", " ").replace("\n", " | ")})
        if version_code == 0 and check_code == 0:
            capabilities["MD5"] = Capability("MD5", executable, "host-md5sum", raw)
    else:
        rows.append({"schema_version": SCHEMA, "component": "MD5", "status": "MISSING", "version": "", "executable_path": "", "probe_exit_code": "127", "sanitized_raw_evidence": "md5sum not found on PATH; md5 is not accepted for the fixed md5sum -c process"})

    python = capabilities.get("Python")
    if python:
        imports = "import csv, email.message, hashlib, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree"
        python_environment = _isolated_python_environment(environment)
        code, raw = _probe([str(python.executable), "-E", "-S", "-c", imports], work_root, python_environment)
        rows.append({"schema_version": SCHEMA, "component": "Python-stdlib", "status": "PASS" if code == 0 else "FAIL", "version": python.version, "executable_path": str(python.executable), "probe_exit_code": str(code), "sanitized_raw_evidence": raw[:500].replace("\n", " | ") or imports})
        try:
            epoch = portable_epoch_millis(python.executable, work_root, environment)
        except PreflightError as error:
            rows.append({"schema_version": SCHEMA, "component": "Python-epoch-milliseconds", "status": "FAIL", "version": python.version, "executable_path": str(python.executable), "probe_exit_code": "1", "sanitized_raw_evidence": str(error)[:500].replace("\n", " | ")})
        else:
            rows.append({"schema_version": SCHEMA, "component": "Python-epoch-milliseconds", "status": "PASS", "version": python.version, "executable_path": str(python.executable), "probe_exit_code": "0", "sanitized_raw_evidence": "strict 13-digit UTC epoch milliseconds=" + epoch})
    else:
        rows.append({"schema_version": SCHEMA, "component": "Python-stdlib", "status": "BLOCKED", "version": "", "executable_path": "", "probe_exit_code": "", "sanitized_raw_evidence": "Python capability is unavailable"})
        rows.append({"schema_version": SCHEMA, "component": "Python-epoch-milliseconds", "status": "BLOCKED", "version": "", "executable_path": "", "probe_exit_code": "", "sanitized_raw_evidence": "Python capability is unavailable"})
    return capabilities, rows


def declared_r_packages(release_root: pathlib.Path) -> list[str]:
    path = pathlib.Path(release_root) / "config" / "r_dependencies.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    packages = [row.get("package", "") for row in rows]
    if not packages or any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9.]*", package) for package in packages) or len(packages) != len(set(packages)):
        raise PreflightError("R_DEPENDENCY_DECLARATION_INVALID")
    return packages


def probe_r_packages(release_root: pathlib.Path, capabilities: dict[str, Capability], rows: list[dict[str, str]], environment: dict[str, str] | None = None) -> list[dict[str, str]]:
    rscript = capabilities.get("Rscript")
    if not rscript:
        rows.append({"schema_version": SCHEMA, "component": "R-packages", "status": "BLOCKED", "version": "", "executable_path": "", "probe_exit_code": "", "sanitized_raw_evidence": "Rscript capability is unavailable"})
        return rows
    packages = declared_r_packages(release_root)
    expression = "; ".join([
        "packages <- c(" + ",".join(json.dumps(package) for package in packages) + ")",
        "for (package in packages) {",
        "loaded <- requireNamespace(package, quietly=TRUE)",
        "api <- if (package == 'GEOquery') all(c('getGEO','GSMList') %in% getNamespaceExports(package)) else if (package == 'Biobase') 'MIAME' %in% getNamespaceExports(package) else FALSE",
        "path <- if (loaded) normalizePath(find.package(package), winslash='/', mustWork=FALSE) else ''",
        "version <- if (loaded) as.character(packageVersion(package)) else 'MISSING'",
        "cat(package, '\\t', if (loaded && api) 'LOADABLE' else if (loaded) 'INCOMPATIBLE' else 'MISSING', '\\t', version, '\\t', path, '\\n', sep='')",
        "}",
    ])
    code, raw = _probe([str(rscript.executable), "--vanilla", "-e", expression], pathlib.Path(release_root), environment or _probe_environment(pathlib.Path(release_root)))
    for line in raw.splitlines():
        fields = line.split("\t")
        if len(fields) == 4 and fields[0] in packages:
            rows.append({"schema_version": SCHEMA, "component": f"R-package:{fields[0]}", "status": fields[1] if code == 0 else "FAIL", "version": fields[2], "executable_path": fields[3], "probe_exit_code": str(code), "sanitized_raw_evidence": line})
    if code != 0:
        rows.append({"schema_version": SCHEMA, "component": "R-package-probe", "status": "FAIL", "version": "", "executable_path": str(rscript.executable), "probe_exit_code": str(code), "sanitized_raw_evidence": raw[:500].replace("\n", " | ")})
    return rows


def _python_launcher_content(python_executable: pathlib.Path) -> bytes:
    """Return the minimal occurrence-owned command-name launcher."""
    return ("#!/bin/sh\nexec " + shlex.quote(str(pathlib.Path(python_executable).resolve())) + ' "$@"\n').encode("utf-8")


def _inspect_python_launcher(launcher: pathlib.Path, expected: bytes) -> tuple[pathlib.Path, str]:
    """Validate an existing product launcher without trusting or replacing it."""
    try:
        info = launcher.lstat()
    except FileNotFoundError as error:
        raise PreflightError("PYTHON_LAUNCHER_MISSING:" + str(launcher)) from error
    if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o755 or info.st_nlink != 1:
        raise PreflightError("PYTHON_LAUNCHER_FOREIGN:" + str(launcher))
    try:
        content = launcher.read_bytes()
    except OSError as error:
        raise PreflightError("PYTHON_LAUNCHER_UNREADABLE:" + str(launcher)) from error
    if content != expected:
        raise PreflightError("PYTHON_LAUNCHER_IDENTITY_MISMATCH:" + str(launcher))
    return launcher, hashlib.sha256(content).hexdigest()


def _ensure_python_launcher(work_root: pathlib.Path, python_executable: pathlib.Path) -> tuple[pathlib.Path, str]:
    """Create or verify the product-owned ``bin/python`` for one occurrence."""
    root = pathlib.Path(work_root).resolve()
    executable = pathlib.Path(python_executable).resolve()
    try:
        target_info = executable.stat()
    except OSError as error:
        raise PreflightError("PYTHON_COMMAND_TARGET_UNAVAILABLE:" + str(executable)) from error
    if not stat.S_ISREG(target_info.st_mode) or not os.access(executable, os.X_OK):
        raise PreflightError("PYTHON_COMMAND_TARGET_INVALID:" + str(executable))
    launcher_dir = root / "bin"
    if launcher_dir.is_symlink() or (launcher_dir.exists() and not launcher_dir.is_dir()):
        raise PreflightError("PYTHON_LAUNCHER_DIRECTORY_FOREIGN:" + str(launcher_dir))
    launcher_dir.mkdir(parents=True, exist_ok=True)
    launcher = launcher_dir / "python"
    expected = _python_launcher_content(executable)
    if os.path.lexists(launcher):
        return _inspect_python_launcher(launcher, expected)
    try:
        descriptor = os.open(str(launcher), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o755)
        try:
            view = memoryview(expected)
            while view:
                written = os.write(descriptor, view)
                view = view[written:]
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except FileExistsError:
        return _inspect_python_launcher(launcher, expected)
    except OSError as error:
        raise PreflightError("PYTHON_LAUNCHER_CREATE_FAILED:" + str(launcher)) from error
    return _inspect_python_launcher(launcher, expected)


def controlled_environment(work_root: pathlib.Path, capabilities: dict[str, Capability], additional_paths: tuple[pathlib.Path, ...] = ()) -> tuple[dict[str, str], dict[str, str]]:
    root = pathlib.Path(work_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    python = capabilities.get("Python")
    if python is None:
        raise PreflightError("PYTHON_COMMAND_TARGET_UNAVAILABLE:Python capability is missing")
    python_launcher, python_launcher_sha256 = _ensure_python_launcher(root, python.executable)
    environment = os.environ.copy()
    removed = {}
    for key in sorted(list(environment)):
        if key.startswith("CONDA_") or key.startswith("NXF_") or key in {"JAVA_HOME", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE"}:
            removed[key] = environment.pop(key)
    # Put the resolved host capability directories first because the workflow
    # runs its original Python helpers and the GEO-002 engine directly on
    # host capabilities. The formal command disables all Nextflow environment
    # backends; no Conda or container path is added here.
    # The occurrence-owned command name must win over every inherited or host
    # ``python`` command. The target itself remains the exact preflight-
    # resolved Python 3 executable; no interpreter is copied into the product.
    directories = [str(python_launcher.parent)]
    directories.extend(str(pathlib.Path(path).resolve()) for path in additional_paths if pathlib.Path(path).is_dir() and str(pathlib.Path(path).resolve()) not in directories)
    # The frozen Nextflow task wrapper uses the shell date millisecond format
    # for its trace clock. Keep the product-resolved MD5/toolchain bin ahead
    # of the system bin because its companion date implementation returns
    # millisecond precision for that format; GNU date treats ``%3N`` as a
    # minimum-width nanosecond field and emits a non-13-digit value.
    path_order = ("Python", "Rscript", "Java", "Nextflow", "MD5", "GNU-wget")
    for name in path_order:
        capability = capabilities.get(name)
        if capability is None:
            continue
        directory = str(capability.executable.parent)
        if directory not in directories:
            directories.append(directory)
    for entry in environment.get("PATH", "").split(os.pathsep):
        if entry and entry not in directories:
            directories.append(entry)
    environment["PATH"] = os.pathsep.join(directories)
    host_nxf_home = _host_nxf_home()
    if host_nxf_home:
        environment["NXF_HOME"] = host_nxf_home
    host_nxf_version = os.environ.get("SOP_GEO_002_NEXTFLOW_VERSION_HINT", "")
    if host_nxf_version:
        environment["NXF_VER"] = host_nxf_version
    # The frozen fetchngs 1.13.0 projection keeps the product's controlled
    # parser selection. This product
    # choice is applied after inherited NXF_* variables have been removed and
    # after the explicitly allowed host cache/version values are restored.
    environment["NXF_SYNTAX_PARSER"] = NEXTFLOW_SYNTAX_PARSER
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    resolved = {name: str(capability.executable) for name, capability in capabilities.items()}
    return environment, {
        "controlled_path": environment["PATH"],
        "controlled_path_sha256": hashlib.sha256(environment["PATH"].encode()).hexdigest(),
        "controlled_resolved_executables": json.dumps(resolved, sort_keys=True),
        "product_python_launcher": str(python_launcher),
        "product_python_target": str(python.executable),
        "product_python_launcher_mode": format(python_launcher.stat().st_mode & 0o777, "o"),
        "product_python_launcher_sha256": python_launcher_sha256,
        "removed_environment": json.dumps(removed, sort_keys=True),
        "nextflow_syntax_parser": NEXTFLOW_SYNTAX_PARSER,
        "nextflow_syntax_parser_authority": "product",
        "nextflow_syntax_parser_reason": NEXTFLOW_SYNTAX_PARSER_REASON,
    }


def probe_fetchngs_config(release_root: pathlib.Path, capabilities: dict[str, Capability], environment: dict[str, str], work_root: pathlib.Path) -> dict[str, str]:
    """Parse the frozen local projection with the final product environment."""
    release_root = pathlib.Path(release_root).resolve()
    vendor = release_root / "vendor" / f"fetchngs-{FETCHNGS_VERSION}"
    if not vendor.is_dir():
        raise PreflightError("FETCHNGS_PROJECTION_MISSING:" + str(vendor))
    if environment.get("NXF_SYNTAX_PARSER") != NEXTFLOW_SYNTAX_PARSER:
        raise PreflightError("NEXTFLOW_SYNTAX_PARSER_AUTHORITY_INVALID")
    executable = capabilities["Nextflow"].executable
    command = [str(executable), "config", str(vendor)]
    try:
        result = subprocess.run(
            command,
            cwd=pathlib.Path(work_root).resolve(),
            env=environment,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    except OSError as error:
        raise PreflightError("NEXTFLOW_FETCHNGS_CONFIG_PROBE_FAILED:" + str(error)) from error
    if result.returncode:
        detail = next((line.strip() for line in result.stdout.splitlines() if line.strip()), "exit=" + str(result.returncode))
        error = PreflightError("NEXTFLOW_FETCHNGS_CONFIG_PARSE_FAILED:" + detail[:300])
        error.observations = [{
            "schema_version": SCHEMA,
            "component": "Nextflow-fetchngs-config",
            "status": "FAIL",
            "version": capabilities["Nextflow"].version,
            "executable_path": str(executable),
            "probe_exit_code": str(result.returncode),
            "sanitized_raw_evidence": "parser=v1; authority=product; reason=" + NEXTFLOW_SYNTAX_PARSER_REASON + "; " + detail[:300].replace("\t", " "),
        }]
        raise error
    return {
        "schema_version": SCHEMA,
        "component": "Nextflow-fetchngs-config",
        "status": "PASS",
        "version": capabilities["Nextflow"].version,
        "executable_path": str(executable),
        "probe_exit_code": "0",
        "sanitized_raw_evidence": "parser=v1; authority=product; reason=" + NEXTFLOW_SYNTAX_PARSER_REASON + "; config=" + str(vendor),
    }


def validate_projection(release_root: pathlib.Path) -> list[dict[str, str]]:
    release_root = pathlib.Path(release_root).resolve()
    vendor = release_root / "vendor" / f"fetchngs-{FETCHNGS_VERSION}"
    inventory_path = release_root / "config" / "fetchngs_projection_inventory.tsv"
    provenance_path = release_root / "config" / "fetchngs_provenance.tsv"
    if not vendor.is_dir() or not inventory_path.is_file() or not provenance_path.is_file():
        raise PreflightError("FETCHNGS_PROJECTION_MISSING")
    with inventory_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames != list(PROJECTION_FIELDS):
            raise PreflightError("FETCHNGS_PROJECTION_INVENTORY_SCHEMA_INVALID")
        expected = list(reader)
    actual = []
    for path in sorted(vendor.rglob("*"), key=lambda item: item.relative_to(vendor).as_posix()):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(vendor).as_posix()
        actual.append({"schema_version": SCHEMA, "path": relative, "mode": format(path.stat().st_mode & 0o777, "o"), "bytes": str(path.stat().st_size), "sha256": sha256_file(path)})
    if expected != actual:
        raise PreflightError("FETCHNGS_PROJECTION_INVENTORY_MISMATCH")
    projection_bytes = "".join(f"{row['path']}\t{row['mode']}\t{row['sha256']}\n" for row in actual).encode("utf-8")
    projection_hash = hashlib.sha256(projection_bytes).hexdigest()
    provenance = {}
    with provenance_path.open(encoding="utf-8", newline="") as handle:
        provenance = {row["field"]: row["value"] for row in csv.DictReader(handle, delimiter="\t")}
    if provenance.get("upstream_release") != FETCHNGS_VERSION or provenance.get("upstream_commit") != FETCHNGS_COMMIT or provenance.get("license") != "MIT" or provenance.get("projection_sha256") != projection_hash:
        raise PreflightError("FETCHNGS_PROVENANCE_MISMATCH")
    if not (vendor / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"):
        raise PreflightError("FETCHNGS_LICENSE_MISSING")
    forbidden = [path for path in vendor.rglob("*") if (path.is_dir() and path.name in {".git", ".github", "docs", "tests"}) or (path.is_file() and (path.name.endswith((".png", ".svg")) or (path.suffix == ".md" and path.name != "LICENSE")))]
    if forbidden:
        raise PreflightError("FETCHNGS_PROJECTION_CONTAINS_NON_RUNTIME_FILES")
    override = (release_root / "config" / "nextflow_override.config").read_text(encoding="utf-8")
    workflow = (vendor / "workflows" / "fetchngs.nf").read_text(encoding="utf-8")
    upstream_config = (vendor / "nextflow.config").read_text(encoding="utf-8")
    if "params.download_method = 'ftp'" not in override or "download_method" not in override:
        raise PreflightError("GEO002_ROUTE_OVERRIDE_INVALID")
    if "includeConfig" in upstream_config and "nf-core/configs" in upstream_config:
        raise PreflightError("REMOTE_NFCORE_CONFIG_FORBIDDEN")
    if "download_method == 'sratools'" not in workflow or "download_method == 'aspera'" not in workflow:
        raise PreflightError("FETCHNGS_ROUTE_AUDIT_INCOMPLETE")
    return [
        {"schema_version": SCHEMA, "component": "fetchngs-projection", "status": "PASS", "version": FETCHNGS_VERSION, "executable_path": str(vendor), "probe_exit_code": "0", "sanitized_raw_evidence": f"commit={FETCHNGS_COMMIT}; projection_sha256={projection_hash}; files={len(actual)}"},
        {"schema_version": SCHEMA, "component": "fetchngs-route", "status": "PASS", "version": "DIRECT_FASTQ_FTP", "executable_path": str(release_root / "config" / "nextflow_override.config"), "probe_exit_code": "0", "sanitized_raw_evidence": "controller fixed --download_method ftp; alternate source branches not reachable for direct-FTP-gated input"},
    ]


def run_preflight(release_root: pathlib.Path, work_root: pathlib.Path, report_path: pathlib.Path | None = None) -> tuple[dict[str, Capability], list[dict[str, str]], dict[str, str]]:
    capabilities, rows = resolve_capabilities(work_root)
    rows = probe_r_packages(release_root, capabilities, rows, _probe_environment(pathlib.Path(work_root)))
    rows.extend(validate_projection(release_root))
    required = REQUIRED_CAPABILITIES
    missing = sorted(required - set(capabilities))
    incompatible = sorted(row["component"] for row in rows if row["component"] in required and row["status"] == "FAIL")
    bad_r = [row for row in rows if row["component"].startswith("R-package:") and row["status"] != "LOADABLE"]
    if missing:
        raise PreflightError("HOST_CAPABILITY_MISSING:" + ",".join(missing))
    if incompatible:
        raise PreflightError("HOST_CAPABILITY_INCOMPATIBLE:" + ",".join(incompatible))
    if any(row["component"] == "Python-stdlib" and row["status"] != "PASS" for row in rows):
        raise PreflightError("PYTHON_STDLIB_PROBE_FAILED")
    if any(row["component"] == "Python-epoch-milliseconds" and row["status"] != "PASS" for row in rows):
        raise PreflightError("PYTHON_EPOCH_MILLISECONDS_PROBE_FAILED")
    if bad_r:
        raise PreflightError("R_PACKAGE_CAPABILITY_INVALID:" + ",".join(row["component"] for row in bad_r))
    vendor_bin = pathlib.Path(release_root) / "vendor" / f"fetchngs-{FETCHNGS_VERSION}" / "bin"
    environment, metadata = controlled_environment(work_root, capabilities, (vendor_bin,))
    try:
        config_probe = probe_fetchngs_config(release_root, capabilities, environment, work_root)
    except PreflightError as error:
        error.observations = rows + getattr(error, "observations", [])
        raise
    rows.append(config_probe)
    rows.extend({"schema_version": SCHEMA, "component": key, "status": "PASS", "version": "", "executable_path": "", "probe_exit_code": "0", "sanitized_raw_evidence": value} for key, value in metadata.items())
    if report_path:
        report_path = pathlib.Path(report_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with report_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=("schema_version", "component", "status", "version", "executable_path", "probe_exit_code", "sanitized_raw_evidence"), delimiter="\t", lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
    return capabilities, rows, environment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-root", required=True)
    parser.add_argument("--report-root", required=True)
    parser.add_argument("--maintain", action="store_true")
    args = parser.parse_args(argv)
    report_root = pathlib.Path(args.report_root).resolve()
    try:
        require_supported_python()
        _, rows, _ = run_preflight(pathlib.Path(args.release_root), report_root, report_root / "runtime_preflight.tsv")
    except PreflightError as error:
        (report_root / "runtime_preflight.tsv").parent.mkdir(parents=True, exist_ok=True)
        (report_root / "runtime_preflight_status.txt").write_text(f"FAIL\t{error}\n", encoding="utf-8")
        print(f"FAIL: {error}", file=sys.stderr)
        return 2
    (report_root / "runtime_preflight_status.txt").write_text("PASS\n", encoding="utf-8")
    print("PASS: capability preflight, R package probes, projection identity, and route boundary")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
