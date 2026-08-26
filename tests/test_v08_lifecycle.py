#!/usr/bin/env python3
"""Offline lifecycle probes for the v0.8 product boundary."""

import hashlib
import json
import os
import pathlib
import stat
import subprocess
import shutil
import tarfile
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "python"))
import product_lifecycle as lifecycle


def write_file(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def fake_bundle(root, marker, version="0.8.0"):
    stage = root / f"SOP-GEO-002-v{version}-linux-x86_64-{marker}"
    release = stage / "release" / version
    write_file(release / "VERSION", f"{version}\n")
    write_file(release / "README.md", f"v0.8 lifecycle fixture {marker}\n")
    write_file(release / f"SOP_GEO_002_v{version}.R", "# fixture\n")
    write_file(release / "config" / "product_dependencies.tsv", (ROOT / "config" / "product_dependencies.tsv").read_text(encoding="utf-8"))
    write_file(release / "config" / "conda_explicit_spec.txt", "@EXPLICIT\n")
    write_file(release / "config" / "toolchain_assets" / "nextflow", "nextflow fixture\n", 0o755)
    write_file(release / "config" / "toolchain_assets" / "fetchngs" / "main.nf", "workflow fixture\n")
    stage.joinpath("bin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "bin" / "SOP-GEO-002", stage / "bin" / "SOP-GEO-002")
    shutil.copy2(ROOT / "python" / "product_lifecycle.py", stage / "lifecycle.py")
    shutil.copy2(ROOT / "uninstall.sh", stage / "uninstall.sh")
    for path in (stage / "bin" / "SOP-GEO-002", stage / "uninstall.sh"):
        os.chmod(path, 0o755)
    members = []
    for path in sorted(p for p in stage.rglob("*") if p.is_file()):
        relative = path.relative_to(stage).as_posix()
        if relative.startswith(f"release/{version}/"):
            disposition = "installed"
            installed = f".local/share/SOP-GEO-002/releases/{version}/" + relative[len(f"release/{version}/"):]
        elif relative == "bin/SOP-GEO-002":
            disposition, installed = "installed", ".local/bin/SOP-GEO-002"
        elif relative == "lifecycle.py":
            disposition, installed = "installed", ".local/share/SOP-GEO-002/lifecycle.py"
        elif relative == "uninstall.sh":
            disposition, installed = "installed", ".local/share/SOP-GEO-002/uninstall.sh"
        else:
            disposition, installed = "bundle-only", ""
        members.append({"bundle_path": relative, "type": "file", "mode": format(stat.S_IMODE(path.stat().st_mode), "04o"), "sha256": lifecycle.sha256_file(path), "install_disposition": disposition, "installed_relative_path": installed, "required": True})
    manifest = {"schema_version": lifecycle.RELEASE_SCHEMA, "product": lifecycle.PRODUCT, "version": version, "platform": lifecycle.platform_label(), "release_identity": lifecycle.release_identity(members), "members": sorted(members, key=lambda item: item["bundle_path"])}
    (stage / "RELEASE_MANIFEST.json").write_bytes(lifecycle.canonical_json(manifest))
    checks = [f"{lifecycle.sha256_file(path)}  {path.relative_to(stage).as_posix()}" for path in sorted(p for p in stage.rglob("*") if p.is_file()) if path.name != "RELEASE_MANIFEST.json"]
    write_file(stage / "SHA256SUMS", "\n".join(checks) + "\n")
    return stage


provision_count = 0


def fake_provisioner(stage, release, dependencies):
    global provision_count
    provision_count += 1
    for relative in ("bin/Rscript", "bin/python3", "bin/conda", "bin/java", "nextflow"):
        write_file(stage / relative, "runtime fixture\n", 0o755)
    write_file(stage / "provision-call", f"{provision_count}\n")
    write_file(stage / "nxf-home" / "assets" / "nf-core" / "fetchngs" / "main.nf", "workflow fixture\n")
    rows = lifecycle._toolchain_inventory(stage)
    return lifecycle._toolchain_identity(rows, dependencies), rows


def failing_provisioner(stage, release, dependencies):
    raise lifecycle.LifecycleError("DEPENDENCY_PROVISION_FAILED", "fixture")


def archive_bundle(bundle, archive):
    with tarfile.open(archive, "w:gz") as handle:
        handle.add(bundle, arcname=bundle.name)
    write_file(archive.with_name(archive.name + ".sha256"), f"{lifecycle.sha256_file(archive)}  {archive.name}\n")


with tempfile.TemporaryDirectory(prefix="sop-geo-002-v08-test-") as temporary:
    base = pathlib.Path(temporary)
    assert len(lifecycle.epoch_millis()) == 13 and lifecycle.epoch_millis().isdigit()
    original_platform = lifecycle.sys.platform
    lifecycle.sys.platform = "darwin"
    try:
        assert lifecycle.platform_label() == "macos-arm64-candidate" or lifecycle.platform_label().startswith("unsupported-")
        try:
            lifecycle.atomic_noreplace(base / "source", base / "target")
            raise AssertionError("Darwin no-replace fallback was accepted")
        except lifecycle.LifecycleError as error:
            assert error.reason == "ATOMIC_NOREPLACE_UNAVAILABLE"
    finally:
        lifecycle.sys.platform = original_platform
    bundle = fake_bundle(base, "one")
    lifecycle.validate_bundle(bundle)
    home = base / "home"
    home.mkdir()
    assert lifecycle.install_bundle(bundle, home, provisioner=fake_provisioner) == "INSTALLED"
    installed_manifest = json.loads((home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    initial_manifest_bytes = (home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_bytes()
    assert installed_manifest["active_release"] == "0.8.0"
    assert (home / ".local/share/SOP-GEO-002/releases/0.8.0/RELEASE_MANIFEST.json").is_file()
    assert installed_manifest["release_identity"] == json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))["release_identity"]
    assert lifecycle.install_bundle(bundle, home, provisioner=fake_provisioner) == "NOOP"
    assert (home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_bytes() == initial_manifest_bytes
    fresh_failure_home = base / "fresh-failure-home"
    fresh_failure_home.mkdir()
    try:
        lifecycle.install_bundle(bundle, fresh_failure_home, provisioner=failing_provisioner)
        raise AssertionError("fresh provision failure was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DEPENDENCY_PROVISION_FAILED"
    assert not (fresh_failure_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").exists()
    wrapper = home / ".local/bin/SOP-GEO-002"
    version = subprocess.run([wrapper, "--version"], env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert version.returncode == 0 and "release_identity=" in version.stdout
    arbitrary_cwd_version = subprocess.run([wrapper, "--version"], cwd=str(base), env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert arbitrary_cwd_version.returncode == 0 and "0.8.0" in arbitrary_cwd_version.stdout
    help_result = subprocess.run([wrapper, "--help"], env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert help_result.returncode == 0 and "--from" in help_result.stdout and "Mac ARM" in help_result.stdout
    old_toolchain_path = home / installed_manifest["toolchain_path"]
    upgraded = fake_bundle(base, "upgrade", "0.8.1")
    upgraded_archive = base / "SOP-GEO-002-v0.8.1-linux-x86_64.tar.gz"
    archive_bundle(upgraded, upgraded_archive)
    assert lifecycle.choose_upgrade_archive(base, "0.8.0", current_identity=installed_manifest["release_identity"]) == upgraded_archive
    assert lifecycle.install_bundle(upgraded, home, upgrade=True, provisioner=fake_provisioner) == "UPGRADED"
    upgraded_manifest = json.loads((home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    assert upgraded_manifest["version"] == "0.8.1"
    assert not (home / ".local/share/SOP-GEO-002/releases/0.8.0").exists()
    assert not old_toolchain_path.exists()
    assert not any((home / ".local/share/SOP-GEO-002/transactions").iterdir())
    downgraded = fake_bundle(base, "downgrade", "0.8.0")
    try:
        lifecycle.install_bundle(downgraded, home, upgrade=True, provisioner=fake_provisioner)
        raise AssertionError("downgrade was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DOWNGRADE_REJECTED"
    conflicting = fake_bundle(base, "conflict", "0.8.1")
    try:
        lifecycle.install_bundle(conflicting, home, upgrade=True, provisioner=fake_provisioner)
        raise AssertionError("same-version identity conflict was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "SAME_VERSION_IDENTITY_CONFLICT"
    rollback_home = base / "rollback-home"
    rollback_home.mkdir()
    assert lifecycle.install_bundle(bundle, rollback_home, provisioner=fake_provisioner) == "INSTALLED"
    try:
        lifecycle.install_bundle(upgraded, rollback_home, upgrade=True, provisioner=failing_provisioner)
        raise AssertionError("failed upgrade was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DEPENDENCY_PROVISION_FAILED"
    rollback_manifest = json.loads((rollback_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    assert rollback_manifest["version"] == "0.8.0"
    assert (rollback_home / ".local/share/SOP-GEO-002/releases/0.8.0").exists()
    assert not (rollback_home / ".local/share/SOP-GEO-002/releases/0.8.1").exists()
    assert not any((rollback_home / ".local/share/SOP-GEO-002/transactions").iterdir())
    assert lifecycle.uninstall(rollback_home) == "UNINSTALLED"
    for invalid in ("relative.tar.gz", str(base)):
        try:
            lifecycle.choose_upgrade_archive(base, "0.8.1", invalid)
            raise AssertionError("invalid --from path was accepted")
        except lifecycle.LifecycleError as error:
            assert error.reason == "UPGRADE_FROM_MUST_BE_ABSOLUTE_FILE"
    duplicate_archive = base / "duplicate.tar.gz"
    with tarfile.open(duplicate_archive, "w:gz") as archive:
        info = tarfile.TarInfo("duplicate.txt")
        info.size = 1
        archive.addfile(info, __import__("io").BytesIO(b"x"))
        archive.addfile(info, __import__("io").BytesIO(b"x"))
    write_file(duplicate_archive.with_name(duplicate_archive.name + ".sha256"), f"{lifecycle.sha256_file(duplicate_archive)}  {duplicate_archive.name}\n")
    try:
        lifecycle.extract_archive(duplicate_archive)
        raise AssertionError("duplicate archive member was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DUPLICATE_ARCHIVE_MEMBER"
    product_root = home / ".local/share/SOP-GEO-002"
    (home / "Lab_Project").mkdir()
    (home / "Lab_Project" / "user-data.txt").write_text("preserve\n", encoding="utf-8")
    (product_root / "foreign.txt").write_text("do not delete\n", encoding="utf-8")
    try:
        lifecycle.uninstall(home)
        raise AssertionError("foreign installed content was deleted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "FOREIGN_INSTALLED_CONTENT"
    (product_root / "foreign.txt").unlink()
    assert lifecycle.uninstall(home) == "UNINSTALLED"
    assert not product_root.exists() and not (home / ".local/bin/SOP-GEO-002").exists()
    assert (home / "Lab_Project" / "user-data.txt").read_text(encoding="utf-8") == "preserve\n"
    assert lifecycle.uninstall(home) == "ALREADY_UNINSTALLED"

print("PASS: v0.8 bundle validation, product-owned install, static wrapper, no-op, foreign protection, and uninstall")
