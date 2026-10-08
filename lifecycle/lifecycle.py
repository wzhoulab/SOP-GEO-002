#!/usr/bin/env python3
"""Portable, transactional lifecycle for SOP-GEO-002.

The product bundle owns product code, the controlled fetchngs projection, and
its records. R, Python, Java, Nextflow, wget, and checksum utilities are host
capabilities and are never copied or installed by this module.
"""

from __future__ import annotations

import argparse
import csv
import gzip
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
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone


VERSION = "1.6.1"


def _bootstrap_runtime_preflight():
    """Load the exact product-owned preflight before lifecycle imports it."""
    entry = pathlib.Path(__file__).resolve()
    # The maintained source resides in lifecycle/; generated bundle and
    # installed copies reside beside release/ or releases/ respectively.
    if entry.parent.name == "lifecycle" and (entry.parent.parent / "VERSION").is_file():
        payload_python = entry.parent.parent / "python"
        release = installed_release = None
    else:
        release = entry.parent / "release" / VERSION
        installed_release = entry.parent / "releases" / VERSION
        if release.is_dir():
            payload_python = release / "python"
        elif installed_release.is_dir():
            payload_python = installed_release / "python"
        else:
            raise RuntimeError(
                "BUNDLE_LAYOUT_INVALID: expected "
                + str(entry.parent / "release" / VERSION / "python")
            )
    if not payload_python.is_dir():
        raise RuntimeError("BUNDLE_LAYOUT_INVALID: expected " + str(payload_python))

    expected = payload_python / "runtime_preflight.py"
    if not expected.is_file() or not os.access(expected, os.R_OK):
        raise RuntimeError("RUNTIME_PREFLIGHT_MODULE_MISSING: expected " + str(expected))

    sys.path.insert(0, str(payload_python))
    existing = sys.modules.get("runtime_preflight")
    if existing is not None:
        origin = pathlib.Path(getattr(existing, "__file__", "")).resolve()
        if origin != expected.resolve():
            raise RuntimeError(
                "RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH: expected "
                + str(expected)
                + "; resolved "
                + str(origin)
            )
    else:
        module = __import__("runtime_preflight")
        origin = pathlib.Path(getattr(module, "__file__", "")).resolve()
        if origin != expected.resolve():
            raise RuntimeError(
                "RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH: expected "
                + str(expected)
                + "; resolved "
                + str(origin)
            )
    module = sys.modules["runtime_preflight"]
    module.require_supported_python()
    return module


PRODUCT = "SOP-GEO-002"
BUNDLE_PLATFORM = "portable"
RELEASE_SCHEMA = "sop-geo-002-release-manifest-v2"
INSTALL_SCHEMA = "sop-geo-002-install-manifest-v2"
LEGACY_INSTALL_SCHEMA = "sop-geo-002-install-manifest-v1"
ARCHIVE_PATTERN = re.compile(r"^SOP-GEO-002-v(?P<version>[0-9]+\.[0-9]+\.[0-9]+)\.tar\.gz$")
SAFE_RELATIVE = re.compile(r"^[^\0]+$")
SUPPORTED_PLATFORMS = {"linux-x86_64", "darwin-arm64"}
FETCHNGS_VERSION = "1.13.0"
FETCHNGS_COMMIT = "955c892d80927cee633765e6e390f9cc6b7235c9"
FETCHNGS_SOURCE_URL = "https://github.com/nf-core/fetchngs.git"
RELEASE_DOCUMENTS = (
    "docs/scientific_contract.md",
    "docs/geo_discovery.md",
    "docs/identity_resolution.md",
    "docs/download_delivery.md",
    "docs/brs_handoff.md",
    "docs/architecture_decisions.md",
    "docs/installation_and_runtime.md",
)


class LifecycleError(RuntimeError):
    def __init__(self, reason: str, detail: str = ""):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}" if detail else reason)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def epoch_millis() -> str:
    return _bootstrap_runtime_preflight().portable_epoch_millis(
        pathlib.Path(sys.executable), pathlib.Path.cwd())


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def mode_string(path: pathlib.Path) -> str:
    return format(path.lstat().st_mode & 0o777, "04o")


def ensure_relative(value: str) -> pathlib.PurePosixPath:
    if not isinstance(value, str) or not SAFE_RELATIVE.fullmatch(value):
        raise LifecycleError("UNSAFE_BUNDLE_PATH", str(value))
    path = pathlib.PurePosixPath(value)
    if path.is_absolute() or "\\" in value or "." in path.parts or ".." in path.parts or not path.parts:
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
    """Publish source at an absent target without replacing an existing path."""
    import ctypes
    import errno

    source = pathlib.Path(source)
    target = pathlib.Path(target)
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


def _tree_files(root: pathlib.Path) -> list[pathlib.Path]:
    return [path for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()) if path.is_file() or path.is_symlink()]


def _copy_regular(source: pathlib.Path, target: pathlib.Path) -> None:
    if source.is_symlink() or not source.is_file():
        raise LifecycleError("BUNDLE_SOURCE_NOT_REGULAR", str(source))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def release_identity(members: list[dict[str, object]]) -> str:
    rows = ["\t".join((str(row["bundle_path"]), str(row["type"]), str(row["mode"]), str(row["sha256"]))) for row in sorted(members, key=lambda item: str(item["bundle_path"]))]
    return hashlib.sha256(("\n".join(rows) + "\n").encode("utf-8")).hexdigest()


def _member_type(path: pathlib.Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise LifecycleError("UNSAFE_BUNDLE_MEMBER_TYPE", str(path))
    return "file"


def _bundle_members(bundle_root: pathlib.Path) -> list[dict]:
    manifest_path = bundle_root / "RELEASE_MANIFEST.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise LifecycleError("RELEASE_MANIFEST_MISSING", str(manifest_path))
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LifecycleError("RELEASE_MANIFEST_INVALID", str(manifest_path)) from error
    required_manifest = {"schema_version", "product", "version", "platform", "release_identity", "members"}
    if manifest.get("schema_version") != RELEASE_SCHEMA or manifest.get("product") != PRODUCT or manifest.get("platform") != BUNDLE_PLATFORM or set(manifest) != required_manifest:
        raise LifecycleError("RELEASE_MANIFEST_SCHEMA_INVALID", str(manifest_path))
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", str(manifest.get("version", ""))):
        raise LifecycleError("RELEASE_VERSION_UNSUPPORTED", str(manifest.get("version", "")))
    members = manifest.get("members")
    if not isinstance(members, list) or not members:
        raise LifecycleError("RELEASE_MANIFEST_MEMBERS_INVALID", str(manifest_path))
    seen = set()
    for member in members:
        required = {"bundle_path", "type", "mode", "sha256", "install_disposition", "installed_relative_path", "required"}
        if set(member) != required:
            raise LifecycleError("RELEASE_MANIFEST_MEMBER_SCHEMA_INVALID", str(member))
        relative = ensure_relative(member["bundle_path"]).as_posix()
        if relative in seen:
            raise LifecycleError("RELEASE_MANIFEST_DUPLICATE_MEMBER", relative)
        seen.add(relative)
        path = bundle_root / relative
        if not path.is_file() or path.is_symlink() or member["type"] != "file":
            raise LifecycleError("RELEASE_MEMBER_MISSING_OR_UNSAFE", relative)
        if mode_string(path) != member["mode"] or sha256_file(path) != member["sha256"]:
            raise LifecycleError("RELEASE_MEMBER_CHECKSUM_MISMATCH", relative)
        if member["install_disposition"] not in {"bundle-only", "installed"}:
            raise LifecycleError("RELEASE_MEMBER_DISPOSITION_INVALID", relative)
        if member["install_disposition"] == "installed":
            ensure_relative(member["installed_relative_path"])
    if manifest.get("release_identity") != release_identity(members):
        raise LifecycleError("RELEASE_IDENTITY_MISMATCH", str(manifest_path))
    return members


def _read_checksum_file(path: pathlib.Path) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except OSError as error:
        raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_MISSING", str(path)) from error
    checks = {}
    for line in lines:
        if not line.strip():
            continue
        digest, separator, relative = line.partition("  ")
        if not separator or relative in checks or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_INVALID", line)
        checks[relative] = digest
    return checks


def validate_bundle(bundle_root: pathlib.Path) -> dict:
    bundle_root = pathlib.Path(bundle_root).resolve()
    members = _bundle_members(bundle_root)
    manifest = json.loads((bundle_root / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    inventory_path = bundle_root / "BUNDLE_INVENTORY.tsv"
    actual = {path.relative_to(bundle_root).as_posix() for path in _tree_files(bundle_root)}
    declared = {member["bundle_path"] for member in members} | {"RELEASE_MANIFEST.json", "SHA256SUMS", "BUNDLE_INVENTORY.tsv"}
    if actual != declared:
        raise LifecycleError("RELEASE_MEMBER_SET_MISMATCH", ",".join(sorted(actual ^ declared)))
    if not inventory_path.is_file():
        raise LifecycleError("BUNDLE_INVENTORY_MISSING", str(inventory_path))
    with inventory_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames or []
        inventory_rows = list(reader)
    required_fields = ["bundle_path", "type", "mode", "sha256", "install_disposition", "installed_relative_path", "required"]
    expected_rows = [{field: str(member[field]) for field in required_fields} for member in sorted(members, key=lambda item: item["bundle_path"])]
    if fields != required_fields or inventory_rows != expected_rows:
        raise LifecycleError("BUNDLE_INVENTORY_MISMATCH")
    checks = _read_checksum_file(bundle_root / "SHA256SUMS")
    for relative in sorted(actual - {"RELEASE_MANIFEST.json", "SHA256SUMS"}):
        if checks.get(relative) != sha256_file(bundle_root / relative):
            raise LifecycleError("RELEASE_CHECKSUM_SIDECAR_MISMATCH", relative)
    return manifest


def _payload_files(source_root: pathlib.Path) -> list[tuple[pathlib.Path, pathlib.PurePosixPath]]:
    version = (source_root / "VERSION").read_text(encoding="utf-8").strip()
    pairs = []
    for relative in ("VERSION", "README.md", "CHANGELOG.md", f"SOP_GEO_002_v{version}.R"):
        pairs.append((source_root / relative, pathlib.PurePosixPath(relative)))
    for source in sorted((source_root / "R").glob("*.R")):
        pairs.append((source, source.relative_to(source_root)))
    for source in sorted((source_root / "python").glob("*.py")):
        pairs.append((source, source.relative_to(source_root)))
    for source in sorted((source_root / "config").glob("*.tsv")):
        pairs.append((source, source.relative_to(source_root)))
    for source in sorted((source_root / "config").glob("*.env")):
        pairs.append((source, source.relative_to(source_root)))
    for source in sorted((source_root / "config").glob("*.config")):
        pairs.append((source, source.relative_to(source_root)))
    for relative in RELEASE_DOCUMENTS:
        pairs.append((source_root / relative, pathlib.PurePosixPath(relative)))
    vendor = source_root / "vendor" / f"fetchngs-{FETCHNGS_VERSION}"
    if not vendor.is_dir():
        raise LifecycleError("FETCHNGS_PROJECTION_MISSING", str(vendor))
    for source in sorted(vendor.rglob("*")):
        if source.is_file() and not source.is_symlink():
            pairs.append((source, source.relative_to(source_root)))
    return pairs


def _copy_payload(source_root: pathlib.Path, stage: pathlib.Path, version: str) -> None:
    release = stage / "release" / version
    release.mkdir(parents=True)
    for source, relative in _payload_files(source_root):
        _copy_regular(source, release / relative)
    _copy_regular(source_root / "SOP-GEO-002", stage / "SOP-GEO-002")
    _copy_regular(source_root / "bin" / "SOP-GEO-002", stage / "bin" / "SOP-GEO-002")
    _copy_regular(source_root / "lifecycle" / "lifecycle.py", stage / "lifecycle.py")
    os.chmod(stage / "bin" / "SOP-GEO-002", 0o755)
    os.chmod(stage / "lifecycle.py", 0o755)


def _inventory_lines(members: list[dict]) -> str:
    fields = ("bundle_path", "type", "mode", "sha256", "install_disposition", "installed_relative_path", "required")
    rows = ["\t".join(fields)]
    for member in sorted(members, key=lambda item: item["bundle_path"]):
        rows.append("\t".join(str(member[field]) for field in fields))
    return "\n".join(rows) + "\n"


def build_bundle(source_root: pathlib.Path, output: pathlib.Path, **_ignored) -> pathlib.Path:
    """Build the deterministic portable candidate archive."""
    source_root = pathlib.Path(source_root).resolve()
    output = pathlib.Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    version = (source_root / "VERSION").read_text(encoding="utf-8").strip()
    if version != VERSION:
        raise LifecycleError("SOURCE_VERSION_INVALID", version)
    temporary = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-bundle-", dir=str(output)))
    try:
        stage = temporary / f"{PRODUCT}-v{version}"
        stage.mkdir()
        _copy_payload(source_root, stage, version)
        members = []
        for path in _tree_files(stage):
            relative = path.relative_to(stage).as_posix()
            disposition, installed = "bundle-only", ""
            if relative.startswith(f"release/{version}/"):
                disposition = "installed"
                installed = f".local/share/{PRODUCT}/releases/{version}/{relative[len(f'release/{version}/'):]}"
            elif relative == "bin/SOP-GEO-002":
                disposition, installed = "installed", f".local/bin/{PRODUCT}"
            elif relative == "lifecycle.py":
                disposition, installed = "installed", f".local/share/{PRODUCT}/lifecycle.py"
            members.append({"bundle_path": relative, "type": _member_type(path), "mode": mode_string(path), "sha256": sha256_file(path), "install_disposition": disposition, "installed_relative_path": installed, "required": True})
        manifest = {"schema_version": RELEASE_SCHEMA, "product": PRODUCT, "version": version, "platform": BUNDLE_PLATFORM, "release_identity": release_identity(members), "members": sorted(members, key=lambda item: item["bundle_path"])}
        (stage / "RELEASE_MANIFEST.json").write_bytes(canonical_json(manifest))
        (stage / "BUNDLE_INVENTORY.tsv").write_text(_inventory_lines(members), encoding="utf-8")
        checksum_lines = []
        for path in sorted(_tree_files(stage), key=lambda item: item.relative_to(stage).as_posix()):
            relative = path.relative_to(stage).as_posix()
            if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS"}:
                continue
            checksum_lines.append(f"{sha256_file(path)}  {relative}")
        (stage / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n", encoding="ascii")
        validate_bundle(stage)
        archive_name = f"{PRODUCT}-v{version}.tar.gz"
        archive_temporary = temporary / archive_name
        with archive_temporary.open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar:
                    for path in sorted(_tree_files(stage), key=lambda item: item.relative_to(stage).as_posix()):
                        info = tar.gettarinfo(str(path), arcname=stage.name + "/" + path.relative_to(stage).as_posix())
                        info.uid = info.gid = 0
                        info.uname = info.gname = ""
                        info.mtime = 0
                        with path.open("rb") as handle:
                            tar.addfile(info, handle)
        sidecar_temporary = temporary / (archive_name + ".sha256")
        sidecar_temporary.write_text(f"{sha256_file(archive_temporary)}  {archive_name}\n", encoding="ascii")
        inventory_temporary = temporary / "release_inventory.tsv"
        inventory_temporary.write_text(_inventory_lines(members), encoding="utf-8")
        os.replace(archive_temporary, output / archive_name)
        os.replace(sidecar_temporary, output / (archive_name + ".sha256"))
        os.replace(inventory_temporary, output / "release_inventory.tsv")
        return output / archive_name
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def _home_path(home: pathlib.Path, relative: str) -> pathlib.Path:
    path = ensure_relative(relative)
    candidate = home.joinpath(*path.parts)
    try:
        candidate.relative_to(home)
    except ValueError as error:
        raise LifecycleError("INSTALL_PATH_ESCAPES_HOME", relative) from error
    return candidate


def _reject_managed_parent_symlinks(home: pathlib.Path, path: pathlib.Path) -> None:
    parent = path.parent
    while parent != home:
        if parent.is_symlink():
            raise LifecycleError("INSTALL_PARENT_SYMLINK", str(parent))
        parent = parent.parent


def _manifest_path(home: pathlib.Path) -> pathlib.Path:
    return home / ".local" / "share" / PRODUCT / "INSTALL_MANIFEST.json"


def _validate_parent(path: pathlib.Path) -> None:
    if path.exists() and path.is_symlink():
        raise LifecycleError("INSTALL_PARENT_SYMLINK", str(path))
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise LifecycleError("INSTALL_PARENT_SYMLINK", str(path))


def _copy_installed_members(bundle_root: pathlib.Path, members: list[dict], transaction: pathlib.Path) -> None:
    for member in members:
        if member["install_disposition"] != "installed":
            continue
        target = transaction.joinpath(*ensure_relative(member["installed_relative_path"]).parts)
        _copy_regular(bundle_root / member["bundle_path"], target)
        os.chmod(target, int(member["mode"], 8))


def _installed_file_record(path: pathlib.Path, home: pathlib.Path) -> dict:
    return {"path": path.relative_to(home).as_posix(), "type": "file", "mode": mode_string(path), "sha256": sha256_file(path)}


def _install_manifest(home: pathlib.Path, release_root: pathlib.Path, release_identity_value: str, members: list[dict], release_version: str) -> dict:
    files = [_installed_file_record(path, home) for path in _tree_files(release_root) if path.is_file() and not path.is_symlink()]
    for relative in (f".local/bin/{PRODUCT}", f".local/share/{PRODUCT}/lifecycle.py"):
        files.append(_installed_file_record(_home_path(home, relative), home))
    return {"schema_version": INSTALL_SCHEMA, "product": PRODUCT, "version": release_version, "platform": BUNDLE_PLATFORM, "release_identity": release_identity_value, "active_release": release_version, "active_release_path": release_root.relative_to(home).as_posix(), "launcher_path": f".local/bin/{PRODUCT}", "created_utc": utc_now(), "files": sorted(files, key=lambda item: item["path"]), "bundle_members": sorted(member["bundle_path"] for member in members)}


def _validate_installed_manifest(home: pathlib.Path, manifest: dict, allow_legacy: bool = False, allow_missing_payload: bool = False) -> None:
    schema = manifest.get("schema_version")
    if manifest.get("product") != PRODUCT or (schema != INSTALL_SCHEMA and not (allow_legacy and schema == LEGACY_INSTALL_SCHEMA)):
        raise LifecycleError("INSTALL_MANIFEST_INVALID")
    version = str(manifest.get("version", ""))
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise LifecycleError("INSTALL_MANIFEST_INVALID")
    controls = {manifest.get("launcher_path", f".local/bin/{PRODUCT}"),
                f".local/share/{PRODUCT}/lifecycle.py",
                manifest.get("uninstaller_path", ""),
                f"{manifest.get('active_release_path', '')}/RELEASE_MANIFEST.json"}
    for record in manifest.get("files", []):
        relative = record.get("path", "")
        path = _home_path(home, relative)
        _reject_managed_parent_symlinks(home, path)
        if record.get("type") == "symlink":
            valid = path.is_symlink() and os.readlink(path) == record.get("target")
        else:
            valid = path.is_file() and not path.is_symlink() and mode_string(path) == record.get("mode") and sha256_file(path) == record.get("sha256")
        if not valid and allow_missing_payload and relative not in controls and not path.exists() and not path.is_symlink():
            continue
        if not valid:
            raise LifecycleError("MANAGED_FILE_CHANGED", relative)
    if schema == INSTALL_SCHEMA and (manifest.get("platform") != BUNDLE_PLATFORM or not manifest.get("active_release_path")):
        raise LifecycleError("INSTALL_MANIFEST_INVALID")
    if schema == INSTALL_SCHEMA:
        release_record = _home_path(home, manifest["active_release_path"] + "/RELEASE_MANIFEST.json")
        try:
            release_manifest = json.loads(release_record.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise LifecycleError("RELEASE_OWNERSHIP_RECORD_INVALID") from error
        members = release_manifest.get("members", [])
        try:
            computed_identity = release_identity(members)
            expected_paths = {item["installed_relative_path"] for item in members
                              if item.get("install_disposition") == "installed"}
        except (KeyError, TypeError, ValueError) as error:
            raise LifecycleError("RELEASE_OWNERSHIP_RECORD_INVALID") from error
        if (release_manifest.get("product") != PRODUCT or
                release_manifest.get("version") != manifest["version"] or
                release_manifest.get("release_identity") != manifest.get("release_identity") or
                computed_identity != manifest.get("release_identity")):
            raise LifecycleError("RELEASE_INSTALL_IDENTITY_MISMATCH")
        expected_paths.add(manifest["active_release_path"] + "/RELEASE_MANIFEST.json")
        recorded_paths = {item.get("path") for item in manifest.get("files", [])}
        if expected_paths != recorded_paths or len(manifest.get("files", [])) != len(recorded_paths):
            raise LifecycleError("INSTALL_OWNERSHIP_SET_MISMATCH")
    if allow_missing_payload and not controls.issubset({row.get("path") for row in manifest.get("files", [])} | {""}):
        raise LifecycleError("INSTALL_CONTROLS_MISSING")


def _reject_foreign_installed_files(home: pathlib.Path, manifest: dict) -> None:
    owned = {record["path"] for record in manifest.get("files", [])}
    product_root = home / ".local" / "share" / PRODUCT
    manifest_path = product_root / "INSTALL_MANIFEST.json"
    if product_root.exists():
        managed_dirs = {product_root, product_root / "releases", product_root / "transactions"}
        for relative in owned:
            path = _home_path(home, relative)
            if path.is_relative_to(product_root):
                managed_dirs.update(parent for parent in path.parents
                                    if parent == product_root or product_root in parent.parents)
        for path in product_root.rglob("*"):
            if path.is_dir() and not path.is_symlink() and path not in managed_dirs:
                raise LifecycleError("FOREIGN_INSTALLED_CONTENT", path.relative_to(home).as_posix())
        for path in _tree_files(product_root):
            if path == manifest_path:
                continue
            if path.relative_to(home).as_posix() not in owned:
                raise LifecycleError("FOREIGN_INSTALLED_CONTENT", path.relative_to(home).as_posix())
    launcher = home / ".local" / "bin" / PRODUCT
    if launcher.exists() or launcher.is_symlink():
        if launcher.relative_to(home).as_posix() not in owned:
            raise LifecycleError("FOREIGN_INSTALLED_CONTENT", launcher.relative_to(home).as_posix())


def _post_activation_probe(home: pathlib.Path, manifest: dict) -> None:
    wrapper = home / ".local" / "bin" / PRODUCT
    environment = os.environ.copy()
    environment["HOME"] = str(home)
    result = subprocess.run([str(wrapper), "--version"], env=environment, cwd=str(home), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    # Routine --version reports only the product/version presentation; internal
    # release identity stays in the manifest validation above.
    expected = f"{PRODUCT} {manifest['version']}"
    if result.returncode != 0 or result.stdout.strip() != expected:
        raise LifecycleError("POST_ACTIVATION_VALIDATION_FAILED", "--version")
    help_result = subprocess.run([str(wrapper), "--help"], env=environment, cwd=str(home), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if help_result.returncode != 0 or "--maintain" not in help_result.stdout:
        raise LifecycleError("POST_ACTIVATION_VALIDATION_FAILED", "--help")


def _publish_control(source: pathlib.Path, target: pathlib.Path, replace_managed: bool) -> pathlib.Path | None:
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_file():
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


def _unfinished_occurrences(home: pathlib.Path) -> list[pathlib.Path]:
    root = home / "Lab_Project" / "Public_GEO_RNAseq_FASTQ"
    if not root.is_dir() or root.is_symlink():
        return []
    found = []
    for candidate in sorted(root.glob(".GSE[0-9]*.candidate.*")):
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        workflow = candidate / "09_manifest" / "workflow_manifest.tsv"
        if not workflow.is_file() or workflow.is_symlink():
            continue
        try:
            with workflow.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle, delimiter="\t"))
        except (OSError, csv.Error):
            found.append(candidate)
            continue
        if len(rows) != 1 or rows[0].get("top_level_result") != "SUCCESS" or rows[0].get("checkpoint_stage") != "ACCEPTED_FORMAL_CLOSE":
            found.append(candidate)
    return found


def _legacy_cleanup_paths(home: pathlib.Path, old_manifest: dict) -> list[pathlib.Path]:
    paths = []
    for key in ("active_release_path", "toolchain_path"):
        value = old_manifest.get(key, "")
        if value:
            path = _home_path(home, value)
            if path not in paths:
                paths.append(path)
    return paths


def install_bundle(bundle_root: pathlib.Path, home: pathlib.Path, upgrade: bool = False) -> str:
    bundle_root = pathlib.Path(bundle_root).resolve()
    home = pathlib.Path(home).resolve()
    if platform_label() not in SUPPORTED_PLATFORMS:
        raise LifecycleError("PLATFORM_UNSUPPORTED", platform_label())
    manifest = validate_bundle(bundle_root)
    members = _bundle_members(bundle_root)
    release_version = str(manifest["version"])
    current_path = _manifest_path(home)
    old_manifest = None
    legacy = False
    if current_path.is_file():
        try:
            old_manifest = json.loads(current_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise LifecycleError("INSTALL_MANIFEST_INVALID") from error
        legacy = old_manifest.get("schema_version") == LEGACY_INSTALL_SCHEMA
        _validate_installed_manifest(home, old_manifest, allow_legacy=True)
        _reject_foreign_installed_files(home, old_manifest)
        if _unfinished_occurrences(home):
            raise LifecycleError("UNFINISHED_ACQUISITION_BLOCKS_UPGRADE")
        old_version = tuple(int(value) for value in str(old_manifest.get("version")).split("."))
        new_version = tuple(int(value) for value in release_version.split("."))
        if old_version == new_version and old_manifest.get("release_identity") == manifest["release_identity"]:
            return "NOOP"
        if old_version == new_version:
            raise LifecycleError("SAME_VERSION_IDENTITY_CONFLICT")
        if not upgrade and not legacy:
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
    _validate_parent(product_root / "transactions")
    if old_manifest is None and _tree_files(product_root):
        raise LifecycleError("FOREIGN_INSTALLED_CONTENT", "fresh-install-product-root")
    launcher = home / ".local" / "bin" / PRODUCT
    if old_manifest is None and (launcher.exists() or launcher.is_symlink()):
        raise LifecycleError("MANAGED_CONTROL_COLLISION", str(launcher))
    transaction = product_root / "transactions" / f".tx-{epoch_millis()}-{uuid.uuid4().hex}"
    transaction.mkdir()
    final_release = product_root / "releases" / release_version
    stage_release = transaction / "release" / release_version
    backups = []
    published = []
    release_published = False
    manifest_tmp = None
    activated = False
    try:
        _copy_installed_members(bundle_root, members, transaction)
        staged_release = transaction / ".local" / "share" / PRODUCT / "releases" / release_version
        if not staged_release.is_dir():
            raise LifecycleError("STAGED_RELEASE_MISSING")
        stage_release.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staged_release), str(stage_release))
        _copy_regular(bundle_root / "RELEASE_MANIFEST.json", stage_release / "RELEASE_MANIFEST.json")
        if final_release.exists():
            raise LifecycleError("INSTALL_TARGET_COLLISION")
        atomic_noreplace(stage_release, final_release)
        release_published = True
        launcher_stage = transaction / ".local" / "bin" / PRODUCT
        lifecycle_stage = transaction / ".local" / "share" / PRODUCT / "lifecycle.py"
        for source, target in ((lifecycle_stage, product_root / "lifecycle.py"), (launcher_stage, launcher)):
            existed = target.exists() or target.is_symlink()
            backup = _publish_control(source, target, replace_managed=old_manifest is not None)
            if backup is not None:
                backups.append(backup)
            elif not existed:
                published.append(target)
        new_manifest = _install_manifest(home, final_release, manifest["release_identity"], members, release_version)
        manifest_tmp = current_path.with_name(current_path.name + f".tmp-{uuid.uuid4().hex}")
        manifest_tmp.write_bytes(canonical_json(new_manifest))
        os.replace(manifest_tmp, current_path)
        _validate_installed_manifest(home, new_manifest)
        _post_activation_probe(home, new_manifest)
        activated = True
        if old_manifest:
            new_owned = {item["path"] for item in new_manifest["files"]}
            old_only = [item for item in old_manifest["files"] if item["path"] not in new_owned]
            for item in old_only:
                path = _home_path(home, item["path"])
                if path.exists() or path.is_symlink():
                    if item["type"] == "symlink":
                        valid = path.is_symlink() and os.readlink(path) == item.get("target")
                    else:
                        valid = path.is_file() and not path.is_symlink() and sha256_file(path) == item["sha256"]
                    if not valid:
                        raise LifecycleError("OLD_MANAGED_FILE_CHANGED", item["path"])
                    path.unlink()
            old_roots = _legacy_cleanup_paths(home, old_manifest)
            for root in old_roots:
                if root == final_release or not root.is_dir() or root.is_symlink():
                    continue
                for directory in sorted((item for item in root.rglob("*") if item.is_dir() and not item.is_symlink()), key=lambda item: len(item.parts), reverse=True):
                    try:
                        directory.rmdir()
                    except OSError:
                        pass
                try:
                    root.rmdir()
                except OSError as error:
                    raise LifecycleError("OLD_RELEASE_CONTENT_RETAINED", str(root)) from error
        for backup in backups:
            if backup.exists():
                backup.unlink()
        return "UPGRADED" if old_manifest else "INSTALLED"
    except Exception as error:
        if activated:
            retained = ",".join(str(path) for path in backups if path.exists())
            raise LifecycleError("POST_ACTIVATION_CLEANUP_INCOMPLETE", f"{error}; control_backups={retained or 'none'}") from error
        for path in published:
            if path.exists() or path.is_symlink():
                path.unlink()
        for backup in backups:
            target = backup.with_name(backup.name.split(".rollback-", 1)[0])
            if target.exists() or target.is_symlink():
                target.unlink()
            os.replace(backup, target)
        if manifest_tmp is not None and manifest_tmp.exists():
            manifest_tmp.unlink()
        if current_path.exists() and old_manifest is not None:
            current_path.write_bytes(canonical_json(old_manifest))
        elif current_path.exists() and old_manifest is None:
            current_path.unlink()
        if release_published and final_release.exists():
            shutil.rmtree(final_release)
        raise
    finally:
        if transaction.exists():
            shutil.rmtree(transaction, ignore_errors=True)


def uninstall(home: pathlib.Path) -> str:
    home = pathlib.Path(home).resolve()
    product_root = home / ".local" / "share" / PRODUCT
    manifest_path = product_root / "INSTALL_MANIFEST.json"
    launcher = home / ".local" / "bin" / PRODUCT
    if not manifest_path.exists():
        if not product_root.exists() and not launcher.exists():
            return "ALREADY_UNINSTALLED"
        raise LifecycleError("INSTALL_MANIFEST_MISSING")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LifecycleError("INSTALL_MANIFEST_INVALID") from error
    _validate_installed_manifest(home, manifest, allow_missing_payload=True)
    active_release = _home_path(home, manifest["active_release_path"])
    controls = {launcher, product_root / "lifecycle.py", active_release / "RELEASE_MANIFEST.json"}
    if manifest.get("uninstaller_path"):
        controls.add(_home_path(home, manifest["uninstaller_path"]))
    owned = {_home_path(home, item["path"]) for item in manifest["files"]}
    managed_dirs = {product_root, product_root / "releases", product_root / "transactions", active_release}
    for path in owned:
        if path.is_relative_to(product_root):
            managed_dirs.update(parent for parent in path.parents if parent == product_root or product_root in parent.parents)
    retained = [path for path in product_root.rglob("*")
                if path not in owned and path != manifest_path and path not in managed_dirs]
    backup = pathlib.Path(tempfile.mkdtemp(prefix=".uninstall-backup-", dir=str(product_root)))
    restoration_failed = False
    try:
        for path in (*sorted(controls), manifest_path):
            if path.is_file() and not path.is_symlink():
                target = backup / path.relative_to(home)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
        ordinary = sorted(owned - controls, key=lambda item: len(item.parts), reverse=True)
        for path in ordinary:
            if path.exists() or path.is_symlink():
                path.unlink()
        for path in sorted(controls, key=lambda item: len(item.parts), reverse=True):
            path.unlink()
        manifest_path.unlink()
        for directory in sorted(managed_dirs - {product_root, product_root / "transactions"},
                                key=lambda item: len(item.parts), reverse=True):
            try:
                if directory.is_dir() and not directory.is_symlink():
                    directory.rmdir()
            except OSError:
                pass
    except (Exception, KeyboardInterrupt) as error:
        restoration_errors = []
        for source in _tree_files(backup):
            target = home / source.relative_to(backup)
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    if target.is_symlink() or not target.is_file():
                        raise LifecycleError("UNINSTALL_CONTROL_COLLISION", str(target))
                else:
                    shutil.copy2(source, target)
            except Exception as restore_error:
                restoration_errors.append(f"{target}: {restore_error}")
        if restoration_errors:
            restoration_failed = True
            raise LifecycleError("UNINSTALL_RESTORE_INCOMPLETE", f"{error}; backup={backup}; {'; '.join(restoration_errors)}") from error
        raise LifecycleError("UNINSTALL_INCOMPLETE", str(error)) from error
    finally:
        if not restoration_failed and (manifest_path.exists() or not _tree_files(backup)):
            shutil.rmtree(backup, ignore_errors=True)
    try:
        shutil.rmtree(backup)
    except OSError as error:
        raise LifecycleError("UNINSTALLED_BACKUP_RETAINED", str(backup)) from error
    for directory in (product_root / "transactions", product_root):
        try:
            directory.rmdir()
        except OSError:
            pass
    return "UNINSTALLED" + ("; retained unlisted content: " + ", ".join(str(path) for path in retained) if retained else "")


def _version_tuple(value: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise LifecycleError("INVALID_VERSION", value)
    return tuple(int(part) for part in value.split("."))


def _archive_version(path: pathlib.Path) -> tuple[int, int, int] | None:
    match = ARCHIVE_PATTERN.fullmatch(path.name)
    return _version_tuple(match.group("version")) if match else None


def _verify_archive_sidecar(archive: pathlib.Path) -> None:
    sidecar = archive.with_name(archive.name + ".sha256")
    if not sidecar.is_file():
        raise LifecycleError("ARCHIVE_CHECKSUM_MISSING", str(sidecar))
    fields = sidecar.read_text(encoding="ascii").strip().split()
    if fields != [sha256_file(archive), archive.name]:
        raise LifecycleError("ARCHIVE_CHECKSUM_MISMATCH", str(archive))


def extract_archive(archive: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    archive = pathlib.Path(archive).resolve()
    if _archive_version(archive) is None:
        raise LifecycleError("ARCHIVE_NAME_INVALID", archive.name)
    _verify_archive_sidecar(archive)
    temporary = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-extract-"))
    try:
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            if not members:
                raise LifecycleError("ARCHIVE_EMPTY")
            roots = {pathlib.PurePosixPath(item.name).parts[0] for item in members}
            if len(roots) != 1:
                raise LifecycleError("ARCHIVE_ROOT_INVALID")
            for item in members:
                relative = pathlib.PurePosixPath(item.name)
                if item.issym() or item.islnk() or not relative.parts or ".." in relative.parts or relative.is_absolute() or item.type not in {tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE}:
                    raise LifecycleError("UNSAFE_ARCHIVE_MEMBER", item.name)
            tar.extractall(temporary)
        bundle = next(temporary.iterdir())
        validate_bundle(bundle)
        return temporary, bundle
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def choose_upgrade_archive(cwd: pathlib.Path, current_version: str, explicit: str | None = None, current_identity: str | None = None) -> pathlib.Path:
    del current_identity
    if explicit is not None:
        archive = pathlib.Path(explicit).expanduser()
        if not archive.is_absolute():
            archive = pathlib.Path(cwd) / archive
        archive = archive.resolve()
        if not archive.is_file() or _archive_version(archive) is None:
            raise LifecycleError("UPGRADE_ARCHIVE_INVALID", str(archive))
        _verify_archive_sidecar(archive)
        return archive
    candidates = sorted(path for path in pathlib.Path(cwd).iterdir() if path.is_file() and _archive_version(path) is not None)
    if len(candidates) != 1:
        if not candidates:
            raise LifecycleError("UPGRADE_ARCHIVE_NOT_FOUND")
        raise LifecycleError("UPGRADE_ARCHIVE_AMBIGUOUS", ",".join(path.name for path in candidates))
    _verify_archive_sidecar(candidates[0])
    return candidates[0]


def upgrade_from_cwd(home: pathlib.Path, explicit: str | None = None, expected_bundle_root: pathlib.Path | None = None) -> str:
    manifest_path = _manifest_path(home)
    if not manifest_path.is_file():
        raise LifecycleError("NO_ACTIVE_INSTALLATION")
    current = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive = choose_upgrade_archive(home, current["version"], explicit, current.get("release_identity"))
    temporary, bundle = extract_archive(archive)
    try:
        if expected_bundle_root is not None:
            expected = validate_bundle(pathlib.Path(expected_bundle_root))
            observed = validate_bundle(bundle)
            if (expected["version"], expected["release_identity"]) != (observed["version"], observed["release_identity"]):
                raise LifecycleError("UPGRADE_BUNDLE_IDENTITY_MISMATCH")
        return install_bundle(bundle, home, upgrade=True)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def _report_lifecycle_result(result: str) -> None:
    print(result)


def _write_tsv(path: pathlib.Path, rows) -> None:
    fields = ["layer", "status", "detail"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _read_one(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return {}
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        return rows[0] if len(rows) == 1 else {}
    except (OSError, csv.Error, UnicodeError):
        return {}


def _task_time(path, workflow):
    for field in ("end_utc", "checkpoint_utc", "start_utc"):
        value = str(workflow.get(field, "") or "").strip()
        if value:
            return value
    match = re.search(r"\.(GSE[0-9]+)\.candidate\.([0-9]{8}T[0-9]{6}Z)", pathlib.Path(path).name)
    if match:
        stamp = match.group(2)
        return f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z"
    return ""


def _task_gse(path):
    match = re.search(r"\.(GSE[0-9]+)\.candidate\.", pathlib.Path(path).name)
    return match.group(1) if match else ""


def _task_version(path):
    """Product version actually preserved with the task, or empty if unavailable."""
    return _read_one(pathlib.Path(path) / "09_manifest" / "run_summary.tsv").get("sop_version", "")


def _task_detail(path, recorded, gse, version, stage, reason, evidence):
    return "|".join(value or "unavailable"
                    for value in (recorded, gse, version, stage, reason, evidence or str(path)))


def _task_row(path, row, stage, fallback):
    codes = [code for code in str(row.get("reason_codes", "")).split(";") if code]
    reason = codes[0] if codes else fallback
    status = row.get("top_level_result", "") or "STOPPED_FOR_REVIEW"
    if status == "SUCCESS":
        return None
    return {"layer": "retained_task", "status": status,
            "detail": _task_detail(path, _task_time(path, row), _task_gse(path), _task_version(path), stage, reason, str(path))}


def _candidate_task_context(path):
    """Return a failed/stopped task summary from retained records, or None.

    Scientifically valid empty results, successful runs and directories without
    a retained cause are not reported as failures.  The preserved task version is
    read from that task's own records, never from the current installation.
    """
    path = pathlib.Path(path)
    workflow_path = path / "09_manifest" / "workflow_manifest.tsv"
    if workflow_path.is_file():
        workflow = _read_one(workflow_path)
        if not workflow:
            return {"layer": "retained_task", "status": "UNREADABLE",
                    "detail": _task_detail(path, _task_time(path, {}), _task_gse(path), _task_version(path),
                                           "recorded_stage", "UNREADABLE_WORKFLOW_RECORD", str(workflow_path))}
        if workflow.get("top_level_result") == "SUCCESS":
            return None
        stage = workflow.get("failure_stage") or workflow.get("checkpoint_stage") or "recorded_stage"
        reason = workflow.get("last_failure_code") or _read_one(path / "09_manifest" / "run_summary.tsv").get("primary_reason_code", "")
        return {"layer": "retained_task", "status": workflow.get("top_level_result", "") or "STOPPED_FOR_REVIEW",
                "detail": _task_detail(path, _task_time(path, workflow), workflow.get("gse_accession", "") or _task_gse(path),
                                       _task_version(path), stage, reason, workflow.get("last_failure_evidence_ref") or str(path))}
    discovery = path / "01_metadata" / "discovery_summary.tsv"
    identity = path / "01_metadata" / "identity_summary.tsv"
    preflight = path / "work" / "metadata-validation" / "metadata_validation_summary.tsv"
    if not any(item.is_file() for item in (discovery, identity, preflight)):
        return None
    discovery_row, identity_row, preflight_row = _read_one(discovery), _read_one(identity), _read_one(preflight)
    for record, row, stage in ((discovery, discovery_row, "geo_discovery"),
                               (identity, identity_row, "identity_resolution"),
                               (preflight, preflight_row, "acquisition_preflight")):
        if record.is_file() and not row:
            return {"layer": "retained_task", "status": "UNREADABLE",
                    "detail": _task_detail(path, _task_time(path, {}), _task_gse(path), _task_version(path),
                                           stage, "UNREADABLE_EARLY_RECORD", str(record))}
    if discovery_row.get("run_result") and discovery_row["run_result"] != "SUCCESS":
        return _task_row(path, discovery_row, "geo_discovery", "ELIGIBILITY_REVIEW_REQUIRED")
    if identity_row.get("top_level_result") and identity_row["top_level_result"] != "SUCCESS":
        return _task_row(path, identity_row, "identity_resolution", "NO_SELECTED_GSM")
    if identity_row.get("top_level_result") == "SUCCESS" and identity_row.get("selection_mode") == "NONE":
        return None
    if preflight_row.get("validation_state") not in {None, "", "PASS"}:
        return _task_row(path, preflight_row, "acquisition_preflight", "PREFLIGHT_FAILED")
    return None


def _recent_task_rows(home, limit: int = 10):
    """Summarize retained stopped/failed tasks from existing records (bounded)."""
    formal_root = pathlib.Path(os.environ.get("SOP_GEO_002_FORMAL_ROOT") or (home / "Lab_Project" / "Public_GEO_RNAseq_FASTQ"))
    if not formal_root.is_dir():
        return []
    rows = []
    for path in formal_root.glob(".GSE*.candidate.*"):
        if not path.is_dir():
            continue
        try:
            context = _candidate_task_context(path)
        except Exception:
            context = {"layer": "retained_task", "status": "UNREADABLE",
                       "detail": _task_detail(path, "", _task_gse(path), _task_version(path),
                                              "unknown", "UNREADABLE_EARLY_RECORD", str(path))}
        if context is not None:
            rows.append((str(_task_time(path, _read_one(path / "09_manifest" / "workflow_manifest.tsv"))), context))
    rows.sort(key=lambda item: item[0], reverse=True)
    return [context for _, context in rows[:limit]]


def _maintain(home: pathlib.Path) -> int:
    """Run active-release maintenance; report actual results and failures."""
    manifest_path = _manifest_path(home)
    if not manifest_path.is_file():
        raise LifecycleError("NO_ACTIVE_INSTALLATION")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_installed_manifest(home, manifest)
    _reject_foreign_installed_files(home, manifest)
    release = _home_path(home, manifest["active_release_path"])
    cache = home / ".cache"
    cache.mkdir(parents=True, exist_ok=True)
    report_root = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-maintain-", dir=str(cache)))
    environment = {**os.environ, "SOP_GEO_002_ROOT": str(release), "SOP_GEO_002_PRODUCT_ROOT": str(home / ".local" / "share" / PRODUCT), "SOP_GEO_002_MAINTENANCE_ROOT": str(report_root)}
    rows = []

    rscript = shutil.which("Rscript") or ""
    engine = release / f"SOP_GEO_002_v{manifest['version']}.R"
    if not rscript or not engine.is_file():
        rows.append({"layer": "r_package_maintenance", "status": "UNAVAILABLE", "detail": "Rscript or active release engine is missing"})
    else:
        result = subprocess.run([rscript, str(engine), "--maintain"], cwd=home, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        (report_root / "r_packages.log").write_text(result.stdout, encoding="utf-8")
        detail = "declared R packages are loadable" if result.returncode == 0 else result.stdout[-500:].strip()
        rows.append({"layer": "r_package_maintenance", "status": "PASS" if result.returncode == 0 else "FAIL", "detail": detail})

    python = shutil.which("python3")
    if not python:
        rows.append({"layer": "runtime_preflight", "status": "UNAVAILABLE", "detail": "host python3 is missing"})
    else:
        checked = subprocess.run([python, str(release / "python" / "runtime_preflight.py"), "--maintain", "--release-root", str(release), "--report-root", str(report_root)], cwd=home, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        (report_root / "runtime_preflight.log").write_text(checked.stdout, encoding="utf-8")
        rows.append({"layer": "runtime_preflight", "status": "PASS" if checked.returncode == 0 else "FAIL",
                     "detail": "host capabilities and projection probe completed" if checked.returncode == 0 else checked.stdout[-500:].strip()})

    maintenance = release / "python" / "maintenance.py"
    if not python or not maintenance.is_file():
        rows.append({"layer": "upstream_candidate_check", "status": "UNAVAILABLE", "detail": "maintenance component or python3 is missing"})
    else:
        candidate = subprocess.run([python, str(maintenance), "--release-root", str(release), "--report-root", str(report_root)], cwd=home, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        (report_root / "candidate_check.log").write_text(candidate.stdout, encoding="utf-8")
        component = []
        component_report = report_root / "maintenance_report.tsv"
        if component_report.is_file():
            try:
                with component_report.open(encoding="utf-8", newline="") as handle:
                    component = list(csv.DictReader(handle, delimiter="\t"))
            except (OSError, csv.Error):
                component = []
        rows.extend(component)
        if candidate.returncode:
            rows.append({"layer": "upstream_candidate_check", "status": "FAIL", "detail": candidate.stdout[-500:].strip()})

    rows.extend(_recent_task_rows(home))
    _write_tsv(report_root / "maintenance_report.tsv", rows)

    print("SOP-GEO-002 maintenance")
    print(f"Report: {report_root}")
    for row in rows:
        detail = f" — {row.get('detail')}" if row.get("detail") else ""
        print(f"- {row.get('layer')}: {row.get('status')}{detail}")
    failed = any(row.get("status") == "FAIL" for row in rows)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--bundle-root")
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--upgrade", action="store_true")
    parser.add_argument("--from", dest="from_path")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--maintain", action="store_true")
    parser.add_argument("--build-bundle", action="store_true")
    parser.add_argument("--source-root")
    parser.add_argument("--output")
    args, extra = parser.parse_known_args(argv)
    if extra:
        raise LifecycleError("UNEXPECTED_LIFECYCLE_ARGUMENT", " ".join(extra))
    home = pathlib.Path(os.environ.get("HOME", str(pathlib.Path.home()))).resolve()
    modes = sum(bool(value) for value in (args.install, args.upgrade, args.uninstall, args.maintain, args.build_bundle))
    if modes != 1:
        raise LifecycleError("LIFECYCLE_COMMAND_REQUIRED")
    # Ownership-based removal must remain reachable when ordinary payload is
    # absent. Only actions that use the runtime load its exact preflight module;
    # uninstall validates the retained controls and payload without importing it.
    if not args.uninstall:
        _bootstrap_runtime_preflight()
    if args.build_bundle:
        if not args.source_root or not args.output or args.bundle_root or args.from_path:
            raise LifecycleError("BUILD_ARGUMENTS_REQUIRED")
        archive = build_bundle(pathlib.Path(args.source_root), pathlib.Path(args.output))
        print(archive)
        return 0
    if pathlib.Path.cwd().resolve() != home:
        if args.install:
            if pathlib.Path.cwd().resolve() != pathlib.Path(args.bundle_root or ".").resolve():
                raise LifecycleError("BUNDLE_ROOT_CWD_REQUIRED")
        else:
            raise LifecycleError("HOME_CWD_REQUIRED")
    if args.maintain:
        if args.bundle_root or args.source_root or args.output or args.from_path:
            raise LifecycleError("INVALID_MAINTAIN_ARGUMENTS")
        return _maintain(home)
    if args.install:
        if args.from_path or args.source_root or args.output:
            raise LifecycleError("INVALID_INSTALL_ARGUMENTS")
        result = install_bundle(pathlib.Path(args.bundle_root or "."), home)
        _report_lifecycle_result(result)
        return 0
    if args.upgrade:
        if args.source_root or args.output:
            raise LifecycleError("INVALID_UPGRADE_ARGUMENTS")
        result = upgrade_from_cwd(home, args.from_path, pathlib.Path(args.bundle_root) if args.bundle_root else None)
        _report_lifecycle_result(result)
        return 0
    if args.bundle_root or args.source_root or args.output or args.from_path:
        raise LifecycleError("INVALID_UNINSTALL_ARGUMENTS")
    manifest_path = _manifest_path(home)
    if manifest_path.is_file():
        try:
            current = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise LifecycleError("INSTALL_MANIFEST_INVALID") from error
        _validate_installed_manifest(home, current, allow_missing_payload=True)
        print(f"Uninstall {PRODUCT} {current['version']} from {home / '.local' / 'share' / PRODUCT} and {home / '.local' / 'bin' / PRODUCT}.")
        print("Scientific results under ~/Lab_Project and shared host dependencies are preserved.")
        while True:
            try:
                answer = input("Continue uninstall? [Y/N] ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nUNINSTALL_CANCELLED")
                return 0
            if answer in {"y", "yes"}:
                break
            if answer in {"", "n", "no"}:
                print("UNINSTALL_CANCELLED")
                return 0
            print("Enter Y/Yes or N/No.")
    print(uninstall(home))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except LifecycleError as error:
        print(f"{PRODUCT}: {error}", file=sys.stderr)
        raise SystemExit(2)
