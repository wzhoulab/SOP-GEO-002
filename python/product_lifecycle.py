#!/usr/bin/env python3
"""Small, transaction-oriented installer for the SOP-GEO-002 product bundle.

This module deliberately owns only product lifecycle concerns.  Scientific,
identity, delivery, and readiness records remain owned by their existing
modules.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, timezone


PRODUCT = "SOP-GEO-002"
VERSION = "1.0.0"
RELEASE_SCHEMA = "sop-geo-002-release-manifest-v1"
INSTALL_SCHEMA = "sop-geo-002-install-manifest-v1"
ARCHIVE_PATTERN = re.compile(r"^SOP-GEO-002-v(?P<version>[0-9]+\.[0-9]+\.[0-9]+)-(?P<platform>[A-Za-z0-9_.-]+)\.tar\.gz$")
SAFE_RELATIVE = re.compile(r"^[^/][^\0]*$")
BOOTSTRAP_COMPONENT = "Conda-bootstrap"
RELEASE_DOCUMENTS = (
    "docs/scientific_contract.md",
    "docs/geo_discovery.md",
    "docs/identity_resolution.md",
    "docs/download_delivery.md",
    "docs/architecture_decisions.md",
    "docs/phase_ii_multi_srr.md",
)


class LifecycleError(RuntimeError):
    def __init__(self, reason: str, detail: str = ""):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def epoch_millis() -> str:
    return str(time.time_ns() // 1_000_000).zfill(13)


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def write_json(path: pathlib.Path, value: object) -> None:
    temporary = path.with_name(path.name + f".tmp-{os.getpid()}-{uuid.uuid4().hex}")
    temporary.write_bytes(canonical_json(value))
    os.replace(temporary, path)


def mode_string(path: pathlib.Path) -> str:
    return format(stat.S_IMODE(path.lstat().st_mode), "04o")


def ensure_relative(value: str) -> pathlib.PurePosixPath:
    if not SAFE_RELATIVE.fullmatch(value):
        raise LifecycleError("UNSAFE_BUNDLE_PATH", value)
    path = pathlib.PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "." in path.parts:
        raise LifecycleError("UNSAFE_BUNDLE_PATH", value)
    return path


def platform_label() -> str:
    machine = platform.machine().lower()
    if sys.platform.startswith("linux") and machine in {"x86_64", "amd64"}:
        return "linux-x86_64"
    if sys.platform == "darwin" and machine in {"arm64", "aarch64"}:
        return "darwin-arm64"
    return f"unsupported-{sys.platform}-{machine}"


def atomic_noreplace(source: pathlib.Path, target: pathlib.Path) -> None:
    """Publish a new path atomically without replacing an existing path."""
    import ctypes
    import errno

    try:
        libc = ctypes.CDLL(None, use_errno=True)
        if sys.platform.startswith("linux"):
            rename = libc.renameat2
            rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
            rename.restype = ctypes.c_int
            result = rename(-100, os.fsencode(source), -100, os.fsencode(target), 1)
        elif sys.platform == "darwin" and platform.machine().lower() in {"arm64", "aarch64"}:
            rename = libc.renamex_np
            rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
            rename.restype = ctypes.c_int
            result = rename(os.fsencode(source), os.fsencode(target), 0x00000004)
        else:
            raise LifecycleError("ATOMIC_NOREPLACE_UNAVAILABLE", platform_label())
    except (AttributeError, OSError) as error:
        raise LifecycleError("ATOMIC_NOREPLACE_UNAVAILABLE", str(error)) from error
    if result == 0:
        return
    number = ctypes.get_errno()
    reasons = {
        errno.EEXIST: "PUBLICATION_TARGET_EXISTS",
        errno.EXDEV: "PUBLICATION_CROSS_FILESYSTEM",
        errno.ENOSYS: "ATOMIC_NOREPLACE_UNAVAILABLE",
        errno.EINVAL: "ATOMIC_NOREPLACE_UNAVAILABLE",
    }
    raise LifecycleError(reasons.get(number, "PUBLICATION_RENAME_FAILED"), f"{source} -> {target}")


def read_dependency_manifest(path: pathlib.Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise LifecycleError("DEPENDENCY_MANIFEST_MISSING", str(path))
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise LifecycleError("DEPENDENCY_MANIFEST_EMPTY", str(path))
    fields = lines[0].split("\t")
    required = {"schema_version", "component", "version", "platform", "source", "source_reference", "source_url", "expected_sha256", "install_role", "runtime_probe", "lock_path"}
    if set(fields) != required or len(fields) != len(required):
        raise LifecycleError("DEPENDENCY_MANIFEST_SCHEMA_INVALID", str(path))
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        values = line.split("\t")
        if len(values) != len(fields):
            raise LifecycleError("DEPENDENCY_MANIFEST_ROW_INVALID", line)
        rows.append(dict(zip(fields, values)))
    identities = [(row["platform"], row["component"]) for row in rows]
    if len(identities) != len(set(identities)):
        raise LifecycleError("DEPENDENCY_MANIFEST_DUPLICATE_COMPONENT", str(path))
    selected = [row for row in rows if row["platform"] == platform_label()]
    if not selected:
        raise LifecycleError("PLATFORM_DEPENDENCIES_UNAVAILABLE", platform_label())
    return selected


def _tree_files(root: pathlib.Path) -> list[pathlib.Path]:
    result = []
    for path in sorted(root.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        result.append(path)
    return result


def _member_type(path: pathlib.Path) -> str:
    mode = path.lstat().st_mode
    if stat.S_ISREG(mode):
        return "file"
    if stat.S_ISLNK(mode):
        raise LifecycleError("UNSAFE_BUNDLE_MEMBER_TYPE", str(path))
    raise LifecycleError("UNSAFE_BUNDLE_MEMBER_TYPE", str(path))


def _content_tree_hash(root: pathlib.Path) -> str:
    rows = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        rows.append(f"{path.relative_to(root).as_posix()}\t{path.stat().st_mode & 0o777:04o}\t{sha256_file(path)}")
    return hashlib.sha256(("\n".join(rows) + "\n").encode("utf-8")).hexdigest()


def _dependency_row(dependencies: list[dict[str, str]], component: str) -> dict[str, str]:
    rows = [row for row in dependencies if row.get("component") == component]
    if len(rows) != 1:
        raise LifecycleError("DEPENDENCY_COMPONENT_INVALID", component)
    return rows[0]


def _wget_version_is_compatible(version: str, constraint: str) -> bool:
    match = re.fullmatch(r">=([0-9]+\.[0-9]+\.[0-9]+),<([0-9]+\.[0-9]+(?:\.[0-9]+)?)", constraint)
    if not match or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        return False

    def parts(value: str) -> tuple[int, ...]:
        result = tuple(int(part) for part in value.split("."))
        return result + (0,) * (3 - len(result))

    return parts(match.group(1)) <= parts(version) < parts(match.group(2))


def _validate_wget_contract(dependencies: list[dict[str, str]]) -> tuple[dict[str, str], dict[str, str]]:
    wget = _dependency_row(dependencies, "GNU-wget")
    compatibility = _dependency_row(dependencies, "GNU-wget-compatibility")
    if compatibility.get("source") != "development-constraint" or not _wget_version_is_compatible(
            wget.get("version", ""), compatibility.get("version", "")):
        raise LifecycleError("WGET_COMPATIBILITY_CONTRACT_INVALID", wget.get("version", ""))
    return wget, compatibility


def _wget_platform_subdir() -> str:
    platform = platform_label()
    if platform == "linux-x86_64":
        return "linux-64"
    if platform == "darwin-arm64":
        return "osx-arm64"
    raise LifecycleError("WGET_PLATFORM_UNSUPPORTED", platform)


def _conda_lock_relative(dependencies: list[dict[str, str]]) -> pathlib.PurePosixPath:
    relative = ensure_relative(_dependency_row(dependencies, "R")["lock_path"])
    if not relative.parts or relative.parts[0] != "config":
        raise LifecycleError("DEPENDENCY_LOCK_PATH_INVALID", relative.as_posix())
    return relative


def _dependency_lock_relatives(dependencies: list[dict[str, str]]) -> list[pathlib.PurePosixPath]:
    locks = set()
    for row in dependencies:
        value = row.get("lock_path", "")
        if not value or value == "NONE":
            continue
        relative = ensure_relative(value)
        if not relative.parts or relative.parts[0] != "config":
            raise LifecycleError("DEPENDENCY_LOCK_PATH_INVALID", relative.as_posix())
        locks.add(relative)
    return sorted(locks, key=lambda item: item.as_posix())


def _wget_task_lock_relative(dependencies: list[dict[str, str]]) -> pathlib.PurePosixPath:
    wget, _ = _validate_wget_contract(dependencies)
    lock_row = _dependency_row(dependencies, "GNU-wget-lock")
    relative = ensure_relative(wget["lock_path"])
    if (relative != ensure_relative(lock_row["lock_path"])
            or relative.name != lock_row["source_reference"]):
        raise LifecycleError("WGET_TASK_LOCK_INVALID", relative.as_posix())
    return relative


def _validate_wget_task_lock(root: pathlib.Path, dependencies: list[dict[str, str]]) -> pathlib.Path:
    relative = _wget_task_lock_relative(dependencies)
    lock = root / pathlib.Path(*relative.parts)
    wget = _dependency_row(dependencies, "GNU-wget")
    lock_row = _dependency_row(dependencies, "GNU-wget-lock")
    if (not lock.is_file() or sha256_file(lock) != lock_row["expected_sha256"]
            or lock.read_text(encoding="utf-8").splitlines().count(
                f'{wget["source_url"]}#{wget["expected_sha256"]}') != 1):
        raise LifecycleError("WGET_TASK_LOCK_INVALID", str(lock))
    _wget_lock_identities(lock, _wget_platform_subdir())
    return lock


def _wget_lock_identities(lock: pathlib.Path, platform_subdir: str) -> set[str]:
    lines = lock.read_text(encoding="utf-8").splitlines()
    packages = [line for line in lines if line and not line.startswith("#") and line != "@EXPLICIT"]
    if (not packages or len(set(packages)) != len(packages)
            or any(not re.fullmatch(r"https://[^#]+#[0-9a-f]{64}", line) for line in packages)
            or any(f"/{platform_subdir}/" not in line and "/noarch/" not in line for line in packages)):
        raise LifecycleError("WGET_TASK_LOCK_INVALID", str(lock))
    return set(packages)


def _validate_wget_task_runtime(runtime: pathlib.Path, lock: pathlib.Path, dependencies: list[dict[str, str]]) -> None:
    wget, _ = _validate_wget_contract(dependencies)
    expected = _wget_lock_identities(lock, _wget_platform_subdir())
    records = []
    try:
        for path in sorted((runtime / "conda-meta").glob("*.json")):
            records.append(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as error:
        raise LifecycleError("WGET_TASK_RUNTIME_INVALID", str(runtime)) from error
    observed = {f'{record.get("url", "")}#{record.get("sha256", "")}' for record in records}
    wget_records = [record for record in records if record.get("name") == "wget"]
    binary = runtime / "bin" / "wget"
    if (len(records) != len(expected) or observed != expected or len(wget_records) != 1
            or not binary.is_file() or binary.is_symlink()
            or wget_records[0].get("version") != wget["version"]
            or wget_records[0].get("build") not in wget.get("source_reference", "")
            or wget_records[0].get("subdir") != _wget_platform_subdir()
            or f'{wget_records[0].get("url", "")}#{wget_records[0].get("sha256", "")}'
               != f'{wget.get("source_url", "")}#{wget.get("expected_sha256", "")}'):
        raise LifecycleError("WGET_TASK_RUNTIME_INVALID", str(runtime))
    result = subprocess.run([str(binary), "--version"], text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=False)
    if result.returncode or not re.search(rf"^GNU Wget {re.escape(wget['version'])}\b", result.stdout):
        raise LifecycleError("WGET_TASK_RUNTIME_INVALID", str(runtime))


def _framework_asset_path(assets: pathlib.Path, dependencies: list[dict[str, str]]) -> pathlib.Path:
    row = _dependency_row(dependencies, "Nextflow-framework")
    return assets / "nextflow-framework" / row["version"] / str(ensure_relative(row["source_reference"]))


def _download_verified_bootstrap(row: dict[str, str], destination: pathlib.Path) -> pathlib.Path:
    source_url = row.get("source_url", "")
    expected = row.get("expected_sha256", "")
    if not source_url.startswith("https://") or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise LifecycleError("BOOTSTRAP_MANIFEST_INVALID", row.get("component", ""))
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + f".tmp-{os.getpid()}-{uuid.uuid4().hex}")
    try:
        request = urllib.request.Request(source_url, headers={"User-Agent": f"{PRODUCT}/{VERSION} installer"})
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        if sha256_file(temporary) != expected:
            raise LifecycleError("BOOTSTRAP_CHECKSUM_MISMATCH", row["component"])
        os.chmod(temporary, 0o755)
        os.replace(temporary, destination)
        return destination
    except LifecycleError:
        raise
    except Exception as error:
        raise LifecycleError("BOOTSTRAP_DOWNLOAD_FAILED", str(error)) from error
    finally:
        if temporary.exists():
            temporary.unlink()


def release_identity(members: list[dict[str, str]]) -> str:
    rows = []
    for member in sorted(members, key=lambda item: item["bundle_path"]):
        rows.append("\t".join((member["bundle_path"], member["type"], member["mode"], member["sha256"])))
    return hashlib.sha256(("\n".join(rows) + "\n").encode("utf-8")).hexdigest()


def _run_bootstrap_create(bootstrap: pathlib.Path, bootstrap_root: pathlib.Path, package_cache: pathlib.Path, lock: pathlib.Path, target: pathlib.Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for key in ("CONDA_EXE", "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "CONDA_PROMPT_MODIFIER", "CONDA_SHLVL"):
        env.pop(key, None)
    env["MAMBA_ROOT_PREFIX"] = str(bootstrap_root)
    env["CONDA_PKGS_DIRS"] = str(package_cache)
    return subprocess.run([str(bootstrap), "--no-rc", "--root-prefix", str(bootstrap_root), "create", "--yes", "--prefix", str(target), "--file", str(lock)], env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)


def _bundle_members(bundle_root: pathlib.Path) -> list[dict[str, str]]:
    manifest = bundle_root / "RELEASE_MANIFEST.json"
    if not manifest.is_file():
        raise LifecycleError("RELEASE_MANIFEST_MISSING", str(manifest))
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise LifecycleError("RELEASE_MANIFEST_INVALID", str(error)) from error
    if data.get("schema_version") != RELEASE_SCHEMA or data.get("product") != PRODUCT:
        raise LifecycleError("RELEASE_MANIFEST_SCHEMA_INVALID", str(manifest))
    members = data.get("members")
    if not isinstance(members, list) or not members:
        raise LifecycleError("RELEASE_MANIFEST_MEMBERS_INVALID", str(manifest))
    seen = set()
    for member in members:
        required = {"bundle_path", "type", "mode", "sha256", "install_disposition", "installed_relative_path", "required"}
        if set(member) != required:
            raise LifecycleError("RELEASE_MANIFEST_MEMBER_SCHEMA_INVALID", str(member))
        path = str(ensure_relative(member["bundle_path"]))
        if path in seen:
            raise LifecycleError("RELEASE_MANIFEST_DUPLICATE_MEMBER", path)
        seen.add(path)
        candidate = bundle_root / path
        if not candidate.is_file() or candidate.is_symlink() or member["type"] != "file":
            raise LifecycleError("RELEASE_MEMBER_MISSING_OR_UNSAFE", path)
        if mode_string(candidate) != member["mode"] or sha256_file(candidate) != member["sha256"]:
            raise LifecycleError("RELEASE_MEMBER_CHECKSUM_MISMATCH", path)
        if member["install_disposition"] not in {"bundle-only", "installed"}:
            raise LifecycleError("RELEASE_MEMBER_DISPOSITION_INVALID", path)
        if member["install_disposition"] == "installed":
            ensure_relative(member["installed_relative_path"])
    if data.get("release_identity") != release_identity(members):
        raise LifecycleError("RELEASE_IDENTITY_MISMATCH", str(manifest))
    return members


def validate_bundle(bundle_root: pathlib.Path) -> dict:
    bundle_root = bundle_root.resolve()
    members = _bundle_members(bundle_root)
    manifest = json.loads((bundle_root / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    actual = {path.relative_to(bundle_root).as_posix() for path in _tree_files(bundle_root)}
    declared = {member["bundle_path"] for member in members} | {"RELEASE_MANIFEST.json", "SHA256SUMS"}
    if actual != declared:
        raise LifecycleError("RELEASE_MEMBER_SET_MISMATCH", ",".join(sorted(actual ^ declared)))
    sidecar = bundle_root / "SHA256SUMS"
    if not sidecar.is_file():
        raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_MISSING", str(sidecar))
    checks = {}
    for line in sidecar.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        value, _, name = line.partition("  ")
        if not name or name in checks:
            raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_INVALID", line)
        checks[name] = value
    for name in sorted(actual - {"RELEASE_MANIFEST.json", "SHA256SUMS"}):
        if checks.get(name) != sha256_file(bundle_root / name):
            raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_MISMATCH", name)
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", str(manifest.get("version", ""))):
        raise LifecycleError("RELEASE_VERSION_UNSUPPORTED", str(manifest.get("version")))
    if manifest.get("platform") != platform_label():
        raise LifecycleError("RELEASE_PLATFORM_MISMATCH", str(manifest.get("platform")))
    return manifest


def _copy_regular(source: pathlib.Path, target: pathlib.Path) -> None:
    if source.is_symlink() or not source.is_file():
        raise LifecycleError("BUNDLE_SOURCE_NOT_REGULAR", str(source))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _find_external_asset(name: str) -> pathlib.Path | None:
    root = pathlib.Path(__file__).resolve().parents[2] / "_toolchains"
    matches = sorted(root.glob(f"SOP-GEO-002/*/{name}"))
    return matches[0] if matches else None


def _find_external_fetchngs() -> pathlib.Path | None:
    root = pathlib.Path(__file__).resolve().parents[2] / "_toolchains"
    matches = sorted(root.glob("SOP-GEO-002/*/evidence/*/nxf-home/assets/nf-core/fetchngs"))
    return matches[0] if matches else None


def _find_external_nextflow_jar() -> pathlib.Path | None:
    root = pathlib.Path(__file__).resolve().parents[2] / "_toolchains"
    manifest_path = pathlib.Path(__file__).resolve().parents[1] / "config" / "product_dependencies.tsv"
    try:
        framework = _dependency_row(read_dependency_manifest(manifest_path), "Nextflow-framework")
        version = ensure_relative(framework["version"])
        filename = ensure_relative(framework["source_reference"])
    except (LifecycleError, OSError):
        return None
    matches = sorted(root.glob(f"SOP-GEO-002/*/evidence/*/nxf-home/framework/{version}/{filename}"))
    return matches[0] if matches else None


FETCHNGS_RUNTIME_TOP_LEVEL = frozenset({
    "LICENSE", "assets", "bin", "conf", "main.nf", "modules", "modules.json",
    "nextflow.config", "nextflow_schema.json", "subworkflows", "workflows",
})


def _copy_fetchngs_runtime(source: pathlib.Path, destination: pathlib.Path, dependencies: list[dict[str, str]] | None = None) -> None:
    source_root = source.resolve()

    def ignore(path: str, names: list[str]) -> set[str]:
        if pathlib.Path(path).resolve() == source_root:
            return {name for name in names if name not in FETCHNGS_RUNTIME_TOP_LEVEL}
        return {
            name for name in names
            if name in {"tests", "docs", ".github", ".devcontainer"}
            or name.startswith(".git")
            or name.endswith((".md", ".nf.test", ".nf.test.snap"))
        }

    shutil.copytree(source_root, destination, symlinks=False, ignore=ignore)
    if dependencies is None or platform_label() not in {"linux-x86_64", "darwin-arm64"}:
        return
    wget = _dependency_row(dependencies, "GNU-wget")
    lock = _wget_task_lock_relative(dependencies)
    expected_version = "1.20.3" if platform_label() == "darwin-arm64" else "1.20.1"
    expected_lock = ("conda_explicit_spec_osx_arm64_wget_1.20.3.txt"
                     if platform_label() == "darwin-arm64"
                     else "conda_explicit_spec_linux_x86_64_wget_1.20.1.txt")
    if wget["version"] != expected_version or lock.name != expected_lock:
        raise LifecycleError("WGET_TASK_PROJECTION_INVALID", wget.get("version", ""))
    module = destination / "modules" / "local" / "sra_fastq_ftp" / "main.nf"
    original = module.read_text(encoding="utf-8")
    expected = '    conda "conda-forge::wget=1.20.1"'
    projected = '    conda "${projectDir}/../../../../task-runtimes/wget"'
    if original.count(expected) != 1 or original.count("conda-forge::wget=") != 1:
        raise LifecycleError("WGET_TASK_PROJECTION_INVALID", str(module))
    updated = original.replace(expected, projected)
    if updated.count(projected) != 1 or updated.count(expected) != 0:
        raise LifecycleError("WGET_TASK_PROJECTION_INVALID", str(module))
    module.write_text(updated, encoding="utf-8")


def _copy_r_library_runtime(source: pathlib.Path, destination: pathlib.Path) -> None:
    excluded_directories = {"tests", "test", "testthat", "doc", "docs", "vignettes", ".git", ".github"}
    darwin = platform_label() == "darwin-arm64"
    if darwin:
        excluded_directories.add("unittests")

    def ignore(path: str, names: list[str]) -> set[str]:
        return {
            name for name in names
            if name.lower() in excluded_directories
            or name.lower().endswith((".md", ".rmd", ".rnw"))
            or (darwin and name.lower().startswith("test") and name.lower().endswith(".r"))
        }

    shutil.copytree(source, destination, symlinks=False, ignore=ignore)


def _copy_payload(source_root: pathlib.Path, stage: pathlib.Path, version: str, lock: pathlib.Path, nextflow: pathlib.Path, nextflow_jar: pathlib.Path, fetchngs: pathlib.Path, r_library: pathlib.Path | None) -> None:
    release = stage / "release" / version
    release.mkdir(parents=True)
    files = [source_root / "VERSION", source_root / "README.md"]
    files += sorted((source_root / "R").glob("*.R"))
    files += sorted((source_root / "python").glob("*.py"))
    files += sorted((source_root / "config").glob("*.tsv"))
    files += sorted((source_root / "config").glob("*.env"))
    files += [source_root / relative for relative in RELEASE_DOCUMENTS]
    for source in files:
        relative = source.relative_to(source_root)
        _copy_regular(source, release / relative)
    dependencies = read_dependency_manifest(release / "config" / "product_dependencies.tsv")
    framework_path = _framework_asset_path(release / "config" / "toolchain_assets", dependencies)
    _copy_regular(source_root / f"SOP_GEO_002_v{version}.R", release / f"SOP_GEO_002_v{version}.R")
    _copy_regular(lock, release / pathlib.Path(*_conda_lock_relative(dependencies).parts))
    for relative in _dependency_lock_relatives(dependencies):
        target = release / pathlib.Path(*relative.parts)
        if target.exists():
            continue
        _copy_regular(source_root / pathlib.Path(*relative.parts), target)
    _validate_wget_task_lock(release, dependencies)
    _copy_regular(nextflow, release / "config" / "toolchain_assets" / "nextflow")
    _copy_regular(nextflow_jar, framework_path)
    if fetchngs.is_dir():
        destination = release / "config" / "toolchain_assets" / "fetchngs"
        _copy_fetchngs_runtime(fetchngs, destination, dependencies)
        commit = _dependency_row(dependencies, "fetchngs_commit")["version"]
        (destination / ".sop_geo_002_fetchngs_commit").write_text(commit + "\n", encoding="ascii")
    else:
        raise LifecycleError("FETCHNGS_ASSET_MISSING", str(fetchngs))
    if r_library is not None:
        if not r_library.is_dir() or r_library.is_symlink():
            raise LifecycleError("R_PACKAGE_ASSET_MISSING", str(r_library))
        _copy_r_library_runtime(r_library, release / "config" / "r_packages")
    expected = {row["component"]: row["expected_sha256"] for row in dependencies}
    if expected.get("R") != sha256_file(lock) or expected.get("Nextflow") != sha256_file(nextflow) or expected.get("Nextflow-framework") != sha256_file(nextflow_jar):
        raise LifecycleError("DEPENDENCY_ASSET_CHECKSUM_MISMATCH")
    fetch_rows = []
    for path in sorted(p for p in (release / "config" / "toolchain_assets" / "fetchngs").rglob("*") if p.is_file()):
        fetch_rows.append(f"{path.relative_to(release / 'config' / 'toolchain_assets' / 'fetchngs').as_posix()}\t{path.stat().st_mode & 0o777:04o}\t{sha256_file(path)}")
    fetch_hash = hashlib.sha256(("\n".join(fetch_rows) + "\n").encode("utf-8")).hexdigest()
    if expected.get("fetchngs") != fetch_hash or expected.get("fetchngs_commit") != fetch_hash:
        raise LifecycleError("FETCHNGS_ASSET_CHECKSUM_MISMATCH")
    if r_library is not None:
        for package in ("GEOquery", "Biobase"):
            package_root = release / "config" / "r_packages" / package
            if expected.get(package) != _content_tree_hash(package_root):
                raise LifecycleError("R_PACKAGE_ASSET_CHECKSUM_MISMATCH", package)
    _copy_regular(source_root / "bin" / "SOP-GEO-002", stage / "bin" / "SOP-GEO-002")
    _copy_regular(source_root / "python" / "product_lifecycle.py", stage / "python" / "product_lifecycle.py")
    _copy_regular(source_root / "python" / "product_lifecycle.py", stage / "lifecycle.py")
    _copy_regular(source_root / "uninstall.sh", stage / "uninstall.sh")
    _copy_regular(source_root / "SOP-GEO-002", stage / "SOP-GEO-002")
    os.chmod(stage / "bin" / "SOP-GEO-002", 0o755)
    os.chmod(stage / "uninstall.sh", 0o755)
    os.chmod(stage / "SOP-GEO-002", 0o755)


def build_bundle(source_root: pathlib.Path, output: pathlib.Path, lock: pathlib.Path | None = None, nextflow: pathlib.Path | None = None, nextflow_jar: pathlib.Path | None = None, fetchngs: pathlib.Path | None = None, r_library: pathlib.Path | None = None) -> pathlib.Path:
    source_root = source_root.resolve()
    source_dependencies = read_dependency_manifest(source_root / "config" / "product_dependencies.tsv")
    default_lock = source_root / pathlib.Path(*_conda_lock_relative(source_dependencies).parts)
    lock = (lock or pathlib.Path(os.environ.get("SOP_GEO_002_CONDA_LOCK", str(default_lock)))).resolve()
    nextflow = (nextflow or _find_external_asset("nextflow")).resolve() if (nextflow or _find_external_asset("nextflow")) else None
    nextflow_jar = (nextflow_jar or _find_external_nextflow_jar()).resolve() if (nextflow_jar or _find_external_nextflow_jar()) else None
    fetchngs = (fetchngs or _find_external_fetchngs()).resolve() if (fetchngs or _find_external_fetchngs()) else None
    r_library = (r_library or pathlib.Path(os.environ.get("SOP_GEO_002_R_LIBRARY", ""))).resolve() if (r_library or os.environ.get("SOP_GEO_002_R_LIBRARY")) else None
    if not lock or not lock.is_file():
        raise LifecycleError("CONDA_LOCK_REQUIRED", "pass --conda-lock or SOP_GEO_002_CONDA_LOCK")
    if not nextflow or not nextflow.is_file():
        raise LifecycleError("NEXTFLOW_ASSET_REQUIRED", "pass --nextflow")
    if not nextflow_jar or not nextflow_jar.is_file():
        raise LifecycleError("NEXTFLOW_FRAMEWORK_ASSET_REQUIRED", "pass --nextflow-jar")
    if not fetchngs or not fetchngs.is_dir():
        raise LifecycleError("FETCHNGS_ASSET_REQUIRED", "pass --fetchngs")
    if not r_library or not r_library.is_dir():
        raise LifecycleError("R_LIBRARY_REQUIRED", "pass --r-library or SOP_GEO_002_R_LIBRARY")
    output.mkdir(parents=True, exist_ok=True)
    temporary = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-bundle-", dir=str(output)))
    try:
        version = (source_root / "VERSION").read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise LifecycleError("SOURCE_VERSION_INVALID", version)
        stage = temporary / f"{PRODUCT}-v{version}-{platform_label()}"
        stage.mkdir()
        _copy_payload(source_root, stage, version, lock, nextflow, nextflow_jar, fetchngs, r_library)
        members = []
        for path in _tree_files(stage):
            relative = path.relative_to(stage).as_posix()
            disposition = "bundle-only"
            installed = ""
            if relative.startswith(f"release/{version}/"):
                disposition = "installed"
                installed = f".local/share/{PRODUCT}/releases/{version}/{relative[len(f'release/{version}/'):]}"
            elif relative == "bin/SOP-GEO-002":
                disposition, installed = "installed", f".local/bin/{PRODUCT}"
            elif relative == "uninstall.sh":
                disposition, installed = "installed", f".local/share/{PRODUCT}/uninstall.sh"
            elif relative == "lifecycle.py":
                disposition, installed = "installed", f".local/share/{PRODUCT}/lifecycle.py"
            member = {"bundle_path": relative, "type": _member_type(path), "mode": mode_string(path), "sha256": sha256_file(path), "install_disposition": disposition, "installed_relative_path": installed, "required": True}
            members.append(member)
        identity = release_identity(members)
        manifest = {"schema_version": RELEASE_SCHEMA, "product": PRODUCT, "version": version, "platform": platform_label(), "release_identity": identity, "created_utc": utc_now(), "members": sorted(members, key=lambda item: item["bundle_path"])}
        (stage / "RELEASE_MANIFEST.json").write_bytes(canonical_json(manifest))
        checksum_lines = []
        for path in sorted(_tree_files(stage)):
            relative = path.relative_to(stage).as_posix()
            if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS"}:
                continue
            checksum_lines.append(f"{sha256_file(path)}  {relative}")
        (stage / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
        validate_bundle(stage)
        archive = output / f"{PRODUCT}-v{version}-{platform_label()}.tar.gz"
        archive_temporary = temporary / archive.name
        with archive_temporary.open("wb") as raw:
            import gzip
            with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as tar:
                    for path in sorted(_tree_files(stage), key=lambda item: item.relative_to(stage).as_posix()):
                        info = tar.gettarinfo(str(path), arcname=stage.name + "/" + path.relative_to(stage).as_posix())
                        info.uid = info.gid = 0
                        info.uname = info.gname = ""
                        info.mtime = 0
                        with path.open("rb") as handle:
                            tar.addfile(info, handle)
        sidecar_temporary = temporary / (archive.name + ".sha256")
        sidecar_temporary.write_text(f"{sha256_file(archive_temporary)}  {archive.name}\n", encoding="utf-8")
        inventory_temporary = temporary / "release_inventory.tsv"
        inventory_fields = ("bundle_path", "type", "mode", "sha256", "install_disposition", "installed_relative_path", "required")
        inventory_lines = ["\t".join(inventory_fields)]
        for member in sorted(members, key=lambda item: item["bundle_path"]):
            inventory_lines.append("\t".join(str(member[field]) for field in inventory_fields))
        inventory_temporary.write_text("\n".join(inventory_lines) + "\n", encoding="utf-8")
        os.replace(archive_temporary, archive)
        os.replace(sidecar_temporary, archive.with_name(archive.name + ".sha256"))
        os.replace(inventory_temporary, output / "release_inventory.tsv")
        return archive
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def _home_path(home: pathlib.Path, relative: str) -> pathlib.Path:
    path = ensure_relative(relative)
    candidate = home / pathlib.Path(*path.parts)
    if home not in candidate.absolute().parents:
        raise LifecycleError("INSTALL_PATH_ESCAPES_HOME", relative)
    return candidate


def _manifest_path(home: pathlib.Path) -> pathlib.Path:
    return home / ".local" / "share" / PRODUCT / "INSTALL_MANIFEST.json"


def _java_home(toolchain: pathlib.Path) -> pathlib.Path:
    darwin_home = toolchain / "lib" / "jvm"
    return darwin_home if (darwin_home / "bin" / "java").is_file() else toolchain


def _java_executable(toolchain: pathlib.Path) -> pathlib.Path:
    return _java_home(toolchain) / "bin" / "java"


def _validate_parent(path: pathlib.Path) -> None:
    if path.exists() and path.is_symlink():
        raise LifecycleError("INSTALL_PARENT_SYMLINK", str(path))
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise LifecycleError("INSTALL_PARENT_SYMLINK", str(path))


def _copy_installed_members(bundle_root: pathlib.Path, members: list[dict[str, str]], home: pathlib.Path, tx: pathlib.Path) -> None:
    for member in members:
        if member["install_disposition"] != "installed":
            continue
        source = bundle_root / member["bundle_path"]
        relative = member["installed_relative_path"]
        destination = tx / pathlib.Path(*ensure_relative(relative).parts)
        _copy_regular(source, destination)
        if member["mode"]:
            os.chmod(destination, int(member["mode"], 8))


def _toolchain_inventory(root: pathlib.Path) -> list[dict[str, str]]:
    rows = []
    for path in _tree_files(root):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            rows.append({"path": relative, "type": "symlink", "mode": mode_string(path), "target": os.readlink(path)})
        else:
            rows.append({"path": relative, "type": "file", "mode": mode_string(path), "sha256": sha256_file(path)})
    return rows


def _toolchain_identity(rows: list[dict[str, str]], dependencies: list[dict[str, str]]) -> str:
    payload = {"dependencies": sorted(dependencies, key=lambda row: row["component"]), "inventory": sorted(rows, key=lambda row: row["path"])}
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def _runtime_probe(target: pathlib.Path, dependencies: list[dict[str, str]]) -> None:
    expected = {row["component"]: row["version"] for row in dependencies}
    env = os.environ.copy()
    env["PATH"] = str(target / "bin") + os.pathsep + env.get("PATH", "")
    env["JAVA_HOME"] = str(_java_home(target))
    env["NXF_HOME"] = str(target / "nxf-home")
    env["NXF_VER"] = expected.get("Nextflow", "")
    r_library = str(target / "lib" / "R" / "library")
    env["R_LIBS"] = r_library
    env["R_LIBS_USER"] = r_library
    env["R_LIBS_SITE"] = r_library

    def probe(name: str, command: list[pathlib.Path | str], pattern: str) -> None:
        result = subprocess.run([str(value) for value in command], cwd=str(target), env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        if result.returncode != 0 or not re.search(pattern, result.stdout):
            raise LifecycleError("RUNTIME_VERSION_MISMATCH", f"{name}: {result.stdout[-500:]}")

    probe("R", [target / "bin" / "Rscript", "--version"], rf"\b{re.escape(expected['R'])}\b")
    probe("Python", [target / "bin" / "python3", "--version"], rf"\b{re.escape(expected['Python'])}\b")
    probe("Conda", [target / "bin" / "conda", "--version"], rf"\b{re.escape(expected['Conda'])}\b")
    probe("Java", [_java_executable(target), "-version"], rf"\b{re.escape(expected['Java'])}\b")
    probe("Nextflow", [target / "nextflow", "-version"], rf"version\s+{re.escape(expected['Nextflow'])}\b")
    probe("GNU-coreutils", [target / "bin" / "date", "--version"], rf"date \(GNU coreutils\)\s+{re.escape(expected['GNU-coreutils'])}\b")
    for package in ("GEOquery", "Biobase"):
        probe(package, [target / "bin" / "Rscript", "-e", f'cat(as.character(packageVersion("{package}")))'], rf"\b{re.escape(expected[package])}\b")


def planned_toolchain_identity(release_root: pathlib.Path, dependencies: list[dict[str, str]]) -> str:
    assets = release_root / "config" / "toolchain_assets"
    lock = release_root / pathlib.Path(*_conda_lock_relative(dependencies).parts)
    payload = {
        "dependencies": sorted(dependencies, key=lambda row: row["component"]),
        "dependency_lock_sha256": {
            relative.as_posix(): sha256_file(release_root / pathlib.Path(*relative.parts))
            for relative in _dependency_lock_relatives(dependencies)
        },
        "nextflow_sha256": sha256_file(assets / "nextflow"),
        "nextflow_framework_sha256": sha256_file(_framework_asset_path(assets, dependencies)),
        "fetchngs_sha256": _content_tree_hash(assets / "fetchngs"),
        "geoquery_sha256": _content_tree_hash(release_root / "config" / "r_packages" / "GEOquery"),
        "biobase_sha256": _content_tree_hash(release_root / "config" / "r_packages" / "Biobase"),
    }
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def provision_toolchain(stage: pathlib.Path, release_root: pathlib.Path, dependencies: list[dict[str, str]], final_path: pathlib.Path | None = None) -> tuple[str, list[dict[str, str]]]:
    """Create a new product-owned environment from the bundled explicit lock."""
    target = final_path or stage
    target.mkdir(parents=True, exist_ok=True)
    lock = release_root / pathlib.Path(*_conda_lock_relative(dependencies).parts)
    if not lock.is_file():
        raise LifecycleError("CONDA_LOCK_MISSING", str(lock))
    expected = {row["component"]: row for row in dependencies}
    if expected.get("R", {}).get("expected_sha256") != sha256_file(lock):
        raise LifecycleError("DEPENDENCY_ASSET_CHECKSUM_MISMATCH", lock.name)
    bootstrap_row = _dependency_row(dependencies, BOOTSTRAP_COMPONENT)
    transaction_root = stage.parent
    bootstrap = _download_verified_bootstrap(bootstrap_row, transaction_root / "bootstrap" / "micromamba")
    package_cache = transaction_root / "conda-package-cache"
    bootstrap_root = transaction_root / "micromamba-root"
    completed = _run_bootstrap_create(bootstrap, bootstrap_root, package_cache, lock, target)
    if completed.returncode:
        raise LifecycleError("DEPENDENCY_PROVISION_FAILED", completed.stdout[-2000:])
    if platform_label() in {"linux-x86_64", "darwin-arm64"}:
        wget_lock = _validate_wget_task_lock(release_root, dependencies)
        _copy_regular(wget_lock, target / "task-locks" / wget_lock.name)
        wget_runtime = target / "task-runtimes" / "wget"
        completed = _run_bootstrap_create(bootstrap, bootstrap_root, package_cache, wget_lock, wget_runtime)
        if completed.returncode:
            raise LifecycleError("WGET_TASK_RUNTIME_PROVISION_FAILED", completed.stdout[-2000:])
        _validate_wget_task_runtime(wget_runtime, wget_lock, dependencies)
    assets = release_root / "config" / "toolchain_assets"
    nextflow = assets / "nextflow"
    if not nextflow.is_file():
        raise LifecycleError("NEXTFLOW_ASSET_MISSING", str(nextflow))
    if expected.get("Nextflow", {}).get("expected_sha256") != sha256_file(nextflow):
        raise LifecycleError("DEPENDENCY_ASSET_CHECKSUM_MISMATCH", "nextflow")
    _copy_regular(nextflow, target / "nextflow")
    os.chmod(target / "nextflow", 0o755)
    nextflow_jar = _framework_asset_path(assets, dependencies)
    if not nextflow_jar.is_file():
        raise LifecycleError("NEXTFLOW_FRAMEWORK_ASSET_MISSING", str(nextflow_jar))
    if expected.get("Nextflow-framework", {}).get("expected_sha256") != sha256_file(nextflow_jar):
        raise LifecycleError("DEPENDENCY_ASSET_CHECKSUM_MISMATCH", "nextflow-framework")
    framework_row = _dependency_row(dependencies, "Nextflow-framework")
    _copy_regular(nextflow_jar, target / "nxf-home" / "framework" / framework_row["version"] / pathlib.Path(*ensure_relative(framework_row["source_reference"]).parts))
    fetchngs = assets / "fetchngs"
    if not fetchngs.is_dir():
        raise LifecycleError("FETCHNGS_ASSET_MISSING", str(fetchngs))
    if expected.get("fetchngs", {}).get("expected_sha256") != _content_tree_hash(fetchngs):
        raise LifecycleError("FETCHNGS_ASSET_CHECKSUM_MISMATCH")
    destination = target / "nxf-home" / "assets" / "nf-core" / "fetchngs"
    shutil.copytree(fetchngs, destination, symlinks=False)
    r_packages = release_root / "config" / "r_packages"
    if not r_packages.is_dir():
        raise LifecycleError("R_PACKAGE_ASSET_MISSING", str(r_packages))
    destination = target / "lib" / "R" / "library"
    destination.mkdir(parents=True, exist_ok=True)
    for package in sorted(path for path in r_packages.iterdir() if path.is_dir()):
        shutil.copytree(package, destination / package.name, symlinks=False, dirs_exist_ok=True)
    for package in ("GEOquery", "Biobase"):
        package_root = r_packages / package
        if expected.get(package, {}).get("expected_sha256") != _content_tree_hash(package_root):
            raise LifecycleError("R_PACKAGE_ASSET_CHECKSUM_MISMATCH", package)
    required = [target / "bin" / "Rscript", target / "bin" / "python3", target / "bin" / "conda", _java_executable(target), target / "nextflow"]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise LifecycleError("PROVISIONED_RUNTIME_INCOMPLETE", ",".join(missing))
    _runtime_probe(target, dependencies)
    rows = _toolchain_inventory(target)
    return planned_toolchain_identity(release_root, dependencies), rows


def _install_manifest(home: pathlib.Path, release_root: pathlib.Path, toolchain_root: pathlib.Path, release_identity_value: str, toolchain_identity_value: str, members: list[dict[str, str]], release_version: str) -> dict:
    files = []
    for path in _tree_files(release_root):
        files.append({"path": path.relative_to(home).as_posix(), "type": "file", "mode": mode_string(path), "sha256": sha256_file(path)})
    for path in _tree_files(toolchain_root):
        if path.is_symlink():
            files.append({"path": path.relative_to(home).as_posix(), "type": "symlink", "mode": mode_string(path), "target": os.readlink(path)})
        else:
            files.append({"path": path.relative_to(home).as_posix(), "type": "file", "mode": mode_string(path), "sha256": sha256_file(path)})
    for relative in (f".local/bin/{PRODUCT}", f".local/share/{PRODUCT}/uninstall.sh", f".local/share/{PRODUCT}/lifecycle.py"):
        path = home / pathlib.Path(*relative.split("/"))
        files.append({"path": relative, "type": "file", "mode": mode_string(path), "sha256": sha256_file(path)})
    return {"schema_version": INSTALL_SCHEMA, "product": PRODUCT, "version": release_version, "platform": platform_label(), "release_identity": release_identity_value, "active_release": release_version, "active_release_path": release_root.relative_to(home).as_posix(), "launcher_path": f".local/bin/{PRODUCT}", "uninstaller_path": f".local/share/{PRODUCT}/uninstall.sh", "toolchain_identity": toolchain_identity_value, "toolchain_path": toolchain_root.relative_to(home).as_posix(), "created_utc": utc_now(), "files": sorted(files, key=lambda item: item["path"]), "bundle_members": sorted((member["bundle_path"] for member in members), key=str)}


def _validate_installed_manifest(home: pathlib.Path, manifest: dict) -> None:
    if manifest.get("schema_version") != INSTALL_SCHEMA or manifest.get("product") != PRODUCT:
        raise LifecycleError("INSTALL_MANIFEST_INVALID")
    manifest_platform = manifest.get("platform", "")
    if manifest_platform and manifest_platform != platform_label():
        raise LifecycleError("INSTALL_PLATFORM_MISMATCH", manifest_platform)
    installed_version = str(manifest.get("version", ""))
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", installed_version):
        raise LifecycleError("INSTALL_MANIFEST_INVALID")
    if not manifest_platform and tuple(int(part) for part in installed_version.split(".")) >= (1, 0, 0):
        raise LifecycleError("INSTALL_PLATFORM_MISSING")
    for record in manifest.get("files", []):
        path = _home_path(home, record["path"])
        if record.get("type") == "symlink":
            valid = path.is_symlink() and os.readlink(path) == record.get("target") and mode_string(path) == record["mode"]
        else:
            valid = path.is_file() and not path.is_symlink() and sha256_file(path) == record["sha256"] and mode_string(path) == record["mode"]
        if not valid:
            raise LifecycleError("MANAGED_FILE_CHANGED", record["path"])


def _reject_foreign_installed_files(home: pathlib.Path, manifest: dict) -> None:
    owned = {record["path"] for record in manifest.get("files", [])}
    product_root = home / ".local" / "share" / PRODUCT
    manifest_path = product_root / "INSTALL_MANIFEST.json"
    if product_root.exists():
        for path in _tree_files(product_root):
            if path == manifest_path:
                continue
            relative = path.relative_to(home).as_posix()
            if relative not in owned:
                raise LifecycleError("FOREIGN_INSTALLED_CONTENT", relative)
    launcher = home / ".local" / "bin" / PRODUCT
    if launcher.exists() or launcher.is_symlink():
        relative = launcher.relative_to(home).as_posix()
        if relative not in owned:
            raise LifecycleError("FOREIGN_INSTALLED_CONTENT", relative)


def _post_activation_probe(home: pathlib.Path, manifest: dict) -> None:
    wrapper = home / ".local" / "bin" / PRODUCT
    environment = os.environ.copy()
    environment["HOME"] = str(home)
    version = subprocess.run([str(wrapper), "--version"], env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    expected = f"{PRODUCT} {manifest['version']} release_identity={manifest['release_identity']} active_release={manifest['active_release']}"
    if version.returncode != 0 or version.stdout.strip() != expected:
        raise LifecycleError("POST_ACTIVATION_VALIDATION_FAILED", "--version")
    help_result = subprocess.run([str(wrapper), "--help"], env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if help_result.returncode != 0 or "--upgrade --from /absolute/path/to/archive.tar.gz" not in help_result.stdout:
        raise LifecycleError("POST_ACTIVATION_VALIDATION_FAILED", "--help")


def _wrapper_is_on_path(home: pathlib.Path) -> bool:
    wrapper = home / ".local" / "bin" / PRODUCT
    discovered = shutil.which(PRODUCT, path=os.environ.get("PATH", ""))
    if not discovered:
        return False
    try:
        return pathlib.Path(discovered).resolve() == wrapper.resolve()
    except OSError:
        return False


def _path_setup_lines(home: pathlib.Path) -> list[str]:
    wrapper = home / ".local" / "bin" / PRODUCT
    return [
        "PATH_SETUP_REQUIRED",
        f"wrapper={wrapper}",
        f'temporary_command=export PATH="{home}/.local/bin:$PATH"',
        "macos_zsh_persistent_command=printf '%s\\n' 'export PATH=\"$HOME/.local/bin:$PATH\"' >> \"$HOME/.zprofile\"",
        "activation=Reopen Terminal or run: exec /bin/zsh -l",
    ]


def _report_lifecycle_result(result: str, home: pathlib.Path) -> None:
    print(result)
    if platform_label() == "darwin-arm64" and not _wrapper_is_on_path(home):
        for line in _path_setup_lines(home):
            print(line)


def _publish_control(source: pathlib.Path, target: pathlib.Path, replace_managed: bool = False) -> pathlib.Path | None:
    if target.exists() or target.is_symlink():
        if not target.is_file() or target.is_symlink():
            raise LifecycleError("MANAGED_CONTROL_COLLISION", str(target))
        if sha256_file(source) == sha256_file(target):
            return None
        if not replace_managed:
            raise LifecycleError("MANAGED_CONTROL_COLLISION", str(target))
        backup = target.with_name(target.name + f".rollback-{uuid.uuid4().hex}")
        atomic_noreplace(target, backup)
        os.replace(source, target)
        return backup
    atomic_noreplace(source, target)
    return None


def install_bundle(bundle_root: pathlib.Path, home: pathlib.Path, upgrade: bool = False, provisioner=provision_toolchain,
                   allow_same_version_identity_change: bool = False) -> str:
    bundle_root = bundle_root.resolve()
    home = home.resolve()
    manifest = validate_bundle(bundle_root)
    members = _bundle_members(bundle_root)
    release_version = str(manifest["version"])
    current_path = _manifest_path(home)
    old_manifest = None
    same_version_replacement = False
    if current_path.is_file():
        old_manifest = json.loads(current_path.read_text(encoding="utf-8"))
        _validate_installed_manifest(home, old_manifest)
        _reject_foreign_installed_files(home, old_manifest)
        old_version = tuple(int(value) for value in str(old_manifest.get("version", "0.0.0")).split("."))
        new_version = _version_tuple(release_version)
        if old_version == new_version and old_manifest.get("release_identity") == manifest["release_identity"]:
            return "NOOP"
        if old_version == new_version:
            if not (upgrade and allow_same_version_identity_change
                    and platform_label() in {"linux-x86_64", "darwin-arm64"}):
                raise LifecycleError("SAME_VERSION_IDENTITY_CONFLICT")
            same_version_replacement = True
        if not upgrade:
            raise LifecycleError("ALREADY_INSTALLED_USE_UPGRADE")
        if new_version < old_version:
            raise LifecycleError("DOWNGRADE_REJECTED")
    elif upgrade:
        raise LifecycleError("NO_ACTIVE_INSTALLATION")
    product_root = home / ".local" / "share" / PRODUCT
    _validate_parent(home / ".local")
    _validate_parent(home / ".local" / "bin")
    _validate_parent(product_root)
    _validate_parent(product_root / "releases")
    _validate_parent(product_root / "toolchains")
    _validate_parent(product_root / "transactions")
    if old_manifest is None and _tree_files(product_root):
        raise LifecycleError("FOREIGN_INSTALLED_CONTENT", "fresh-install-product-root")
    if old_manifest is None and ((home / ".local" / "bin" / PRODUCT).exists() or (home / ".local" / "bin" / PRODUCT).is_symlink()):
        raise LifecycleError("MANAGED_CONTROL_COLLISION", str(home / ".local" / "bin" / PRODUCT))
    transaction = product_root / "transactions" / f".tx-{epoch_millis()}-{uuid.uuid4().hex}"
    transaction.mkdir()
    stage_release = transaction / "release" / release_version
    stage_toolchain = transaction / "toolchain"
    launcher_stage = transaction / "launcher"
    uninstall_stage = transaction / "uninstall.sh"
    control_backups = []
    published_controls = []
    new_toolchain = False
    new_toolchain_path = None
    final_release = product_root / "releases" / release_version
    release_backup = None
    release_published = False
    manifest_tmp = None
    try:
        _copy_installed_members(bundle_root, members, home, transaction)
        # The installed paths are rooted below transaction/.local.  Flatten
        # those staged paths into the operation-specific staging locations.
        staged_release = transaction / ".local" / "share" / PRODUCT / "releases" / release_version
        if not staged_release.is_dir():
            raise LifecycleError("STAGED_RELEASE_MISSING")
        stage_release.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staged_release), str(stage_release))
        _copy_regular(bundle_root / "RELEASE_MANIFEST.json", stage_release / "RELEASE_MANIFEST.json")
        launcher_stage = transaction / ".local" / "bin" / PRODUCT
        uninstall_stage = transaction / ".local" / "share" / PRODUCT / "uninstall.sh"
        dependencies = read_dependency_manifest(stage_release / "config" / "product_dependencies.tsv")
        if provisioner is provision_toolchain:
            planned_identity = planned_toolchain_identity(stage_release, dependencies)
            final_toolchain = product_root / "toolchains" / planned_identity
            if old_manifest and old_manifest.get("toolchain_identity") == planned_identity and final_toolchain.is_dir():
                toolchain_identity_value = planned_identity
            else:
                if final_toolchain.exists():
                    raise LifecycleError("INSTALL_TARGET_COLLISION")
                new_toolchain = True
                new_toolchain_path = final_toolchain
                toolchain_identity_value, _ = provisioner(stage_toolchain, stage_release, dependencies, final_toolchain)
        else:
            toolchain_identity_value, _ = provisioner(stage_toolchain, stage_release, dependencies)
            final_toolchain = product_root / "toolchains" / toolchain_identity_value
            new_toolchain = True
            new_toolchain_path = final_toolchain
        if (final_release.exists() and not same_version_replacement) or (provisioner is not provision_toolchain and final_toolchain.exists()):
            raise LifecycleError("INSTALL_TARGET_COLLISION")
        if same_version_replacement:
            old_release = home / pathlib.Path(*old_manifest["active_release_path"].split("/"))
            if old_release != final_release or not final_release.is_dir() or final_release.is_symlink():
                raise LifecycleError("INSTALL_TARGET_COLLISION")
            release_backup = final_release.with_name(final_release.name + f".rollback-{uuid.uuid4().hex}")
            atomic_noreplace(final_release, release_backup)
        atomic_noreplace(stage_release, final_release)
        release_published = True
        if provisioner is not provision_toolchain:
            atomic_noreplace(stage_toolchain, final_toolchain)
        control_operations = ((uninstall_stage, product_root / "uninstall.sh"), (transaction / ".local" / "share" / PRODUCT / "lifecycle.py", product_root / "lifecycle.py"), (launcher_stage, home / ".local" / "bin" / PRODUCT))
        for source, target in control_operations:
            existed = target.exists() or target.is_symlink()
            backup = _publish_control(source, target, replace_managed=old_manifest is not None)
            if backup is not None:
                control_backups.append(backup)
            elif not existed:
                published_controls.append(target)
        new_manifest = _install_manifest(home, final_release, final_toolchain, manifest["release_identity"], toolchain_identity_value, members, release_version)
        manifest_tmp = current_path.with_name(current_path.name + f".tmp-{uuid.uuid4().hex}")
        manifest_tmp.write_bytes(canonical_json(new_manifest))
        if old_manifest is None and current_path.exists():
            raise LifecycleError("INSTALL_ACTIVATION_COLLISION")
        os.replace(manifest_tmp, current_path)
        _validate_installed_manifest(home, new_manifest)
        _post_activation_probe(home, new_manifest)
        if old_manifest:
            old_release = home / pathlib.Path(*old_manifest["active_release_path"].split("/"))
            old_toolchain = home / pathlib.Path(*old_manifest["toolchain_path"].split("/"))
            if old_release != final_release and old_release.exists():
                shutil.rmtree(old_release)
            if old_toolchain != final_toolchain and old_toolchain.exists():
                shutil.rmtree(old_toolchain)
        if release_backup is not None and release_backup.exists():
            shutil.rmtree(release_backup)
        for backup in control_backups:
            if backup.exists():
                backup.unlink()
        return "UPGRADED" if old_manifest else "INSTALLED"
    except Exception:
        for target in published_controls:
            if target.exists() or target.is_symlink():
                target.unlink()
        for backup in control_backups:
            target = backup.with_name(backup.name.split(".rollback-", 1)[0])
            if target.exists() or target.is_symlink():
                target.unlink()
            os.replace(backup, target)
        if manifest_tmp is not None and manifest_tmp.exists():
            manifest_tmp.unlink()
        if current_path.exists() and old_manifest is not None:
            current_path.write_bytes(canonical_json(old_manifest))
        elif current_path.exists():
            current_path.unlink()
        if release_published and final_release.exists():
            shutil.rmtree(final_release)
        if release_backup is not None and release_backup.exists():
            atomic_noreplace(release_backup, final_release)
        if new_toolchain:
            path = new_toolchain_path or (product_root / "toolchains" / toolchain_identity_value if 'toolchain_identity_value' in locals() else None)
            if path and path.exists():
                shutil.rmtree(path)
        raise
    finally:
        if transaction.exists():
            shutil.rmtree(transaction, ignore_errors=True)


def uninstall(home: pathlib.Path) -> str:
    home = home.resolve()
    product_root = home / ".local" / "share" / PRODUCT
    manifest_path = product_root / "INSTALL_MANIFEST.json"
    launcher = home / ".local" / "bin" / PRODUCT
    if not manifest_path.exists():
        if not product_root.exists() and not launcher.exists():
            return "ALREADY_UNINSTALLED"
        raise LifecycleError("INSTALL_MANIFEST_MISSING")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_installed_manifest(home, manifest)
    _reject_foreign_installed_files(home, manifest)
    owned = {path["path"] for path in manifest.get("files", [])}
    for relative in sorted(owned, key=lambda value: len(value.split("/")), reverse=True):
        path = _home_path(home, relative)
        if path.is_symlink() or path.is_file():
            path.unlink()
    manifest_path.unlink()
    managed_dirs = [path for path in product_root.rglob("*") if path.is_dir() and not path.is_symlink()]
    managed_dirs += [product_root]
    for root in sorted(managed_dirs, key=lambda value: len(value.parts), reverse=True):
        if root.is_dir():
            root.rmdir()
    for root in (home / ".local" / "bin", home / ".local" / "share", home / ".local"):
        if root.is_dir():
            try:
                root.rmdir()
            except OSError:
                pass
    return "UNINSTALLED"


def _version_tuple(value: str) -> tuple[int, int, int]:
    return tuple(int(part) for part in value.split("."))


def _archive_version(path: pathlib.Path) -> tuple[int, int, int] | None:
    match = ARCHIVE_PATTERN.match(path.name)
    return _version_tuple(match.group("version")) if match else None


def _verify_archive_sidecar(archive: pathlib.Path) -> None:
    sidecar = archive.with_name(archive.name + ".sha256")
    if not sidecar.is_file():
        raise LifecycleError("ARCHIVE_SIDECAR_MISSING", str(sidecar))
    expected, _, name = sidecar.read_text(encoding="utf-8").strip().partition("  ")
    if name != archive.name or expected != sha256_file(archive):
        raise LifecycleError("ARCHIVE_CHECKSUM_MISMATCH", archive.name)


def extract_archive(archive: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    _verify_archive_sidecar(archive)
    temporary = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-upgrade-"))
    try:
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            seen_names = set()
            for member in members:
                ensure_relative(member.name)
                if member.name in seen_names:
                    raise LifecycleError("DUPLICATE_ARCHIVE_MEMBER", member.name)
                seen_names.add(member.name)
                if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                    raise LifecycleError("UNSAFE_ARCHIVE_MEMBER", member.name)
            tar.extractall(temporary)
            # Python's tar extraction defaults can apply the process umask to
            # member modes.  Restore only the already-validated archive modes
            # before checking the release manifest.
            for member in members:
                if member.isfile():
                    os.chmod(temporary / pathlib.Path(*ensure_relative(member.name).parts), stat.S_IMODE(member.mode))
        roots = [path for path in temporary.iterdir()]
        if len(roots) != 1 or not roots[0].is_dir():
            raise LifecycleError("ARCHIVE_ROOT_INVALID")
        validate_bundle(roots[0])
        return temporary, roots[0]
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def choose_upgrade_archive(cwd: pathlib.Path, current_version: str, explicit: str | None = None, current_identity: str | None = None) -> pathlib.Path:
    if explicit is not None:
        candidate = pathlib.Path(explicit)
        if not candidate.is_absolute() or not candidate.is_file():
            raise LifecycleError("UPGRADE_FROM_MUST_BE_ABSOLUTE_FILE", explicit)
        return candidate.resolve()
    current = _version_tuple(current_version)
    candidates = []
    same_version = []
    for path in sorted(cwd.iterdir()):
        version = _archive_version(path)
        if version and version >= current:
            try:
                _verify_archive_sidecar(path)
                temporary, bundle = extract_archive(path)
                archive_manifest = json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
                shutil.rmtree(temporary, ignore_errors=True)
                if version > current:
                    candidates.append(path)
                elif current_identity and archive_manifest.get("release_identity") == current_identity:
                    same_version.append(path)
                elif version == current:
                    same_version.append(None)
            except (LifecycleError, OSError, tarfile.TarError):
                continue
    if len(candidates) == 1:
        return candidates[0]
    if not candidates and len(same_version) == 1 and same_version[0] is not None:
        return same_version[0]
    if not candidates and same_version:
        raise LifecycleError("SAME_VERSION_IDENTITY_CONFLICT", ", ".join(path.name for path in sorted(cwd.iterdir()) if _archive_version(path) == current))
    if not candidates:
        raise LifecycleError("NO_VALID_UPGRADE_ARCHIVE", str(cwd))
    raise LifecycleError("MULTIPLE_UPGRADE_ARCHIVES", ", ".join(path.name for path in candidates))


def upgrade_from_cwd(home: pathlib.Path, explicit: str | None = None, provisioner=provision_toolchain) -> str:
    manifest_path = _manifest_path(home)
    if not manifest_path.is_file():
        raise LifecycleError("NO_ACTIVE_INSTALLATION")
    current = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive = choose_upgrade_archive(pathlib.Path.cwd(), current["version"], explicit, current.get("release_identity"))
    temporary, bundle = extract_archive(archive)
    try:
        return install_bundle(
            bundle, home, upgrade=True, provisioner=provisioner,
            allow_same_version_identity_change=explicit is not None,
        )
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--bundle-root")
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--upgrade", action="store_true")
    parser.add_argument("--from", dest="from_path")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--build-bundle", action="store_true")
    parser.add_argument("--source-root")
    parser.add_argument("--output")
    parser.add_argument("--conda-lock")
    parser.add_argument("--nextflow")
    parser.add_argument("--nextflow-jar")
    parser.add_argument("--fetchngs")
    parser.add_argument("--r-library")
    args, extra = parser.parse_known_args(argv)
    if extra:
        raise LifecycleError("UNEXPECTED_LIFECYCLE_ARGUMENT", " ".join(extra))
    home = pathlib.Path(os.environ.get("HOME", str(pathlib.Path.home()))).resolve()
    if args.build_bundle:
        if not args.source_root or not args.output:
            raise LifecycleError("BUILD_ARGUMENTS_REQUIRED")
        archive = build_bundle(pathlib.Path(args.source_root), pathlib.Path(args.output), pathlib.Path(args.conda_lock) if args.conda_lock else None, pathlib.Path(args.nextflow) if args.nextflow else None, pathlib.Path(args.nextflow_jar) if args.nextflow_jar else None, pathlib.Path(args.fetchngs) if args.fetchngs else None, pathlib.Path(args.r_library) if args.r_library else None)
        print(archive)
        return 0
    if args.install:
        if args.from_path is not None or args.upgrade or args.uninstall:
            raise LifecycleError("INVALID_INSTALL_ARGUMENTS")
        result = install_bundle(pathlib.Path(args.bundle_root or "."), home)
        _report_lifecycle_result(result, home)
        return 0 if result in {"INSTALLED", "NOOP"} else 1
    if args.upgrade:
        result = upgrade_from_cwd(home, args.from_path)
        _report_lifecycle_result(result, home)
        return 0 if result in {"UPGRADED", "NOOP"} else 1
    if args.uninstall:
        print(uninstall(home))
        return 0
    raise LifecycleError("LIFECYCLE_COMMAND_REQUIRED")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except LifecycleError as error:
        print(f"{PRODUCT}: {error}", file=sys.stderr)
        raise SystemExit(2)
