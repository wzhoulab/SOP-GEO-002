#!/usr/bin/env python3
"""Offline lifecycle probes for the product lifecycle boundary."""

import csv
import hashlib
import io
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

assert 'write_text(updated, encoding="utf-8", newline=' not in (
    ROOT / "python" / "product_lifecycle.py"
).read_text(encoding="utf-8")


def write_file(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def fake_bundle(root, marker, version="0.9.0"):
    stage = root / f"SOP-GEO-002-v{version}-linux-x86_64-{marker}"
    release = stage / "release" / version
    write_file(release / "VERSION", f"{version}\n")
    write_file(release / "README.md", f"v{version} lifecycle fixture {marker}\n")
    for document in lifecycle.RELEASE_DOCUMENTS:
        source = ROOT / document
        write_file(release / document, source.read_text(encoding="utf-8"))
    write_file(release / f"SOP_GEO_002_v{version}.R", "# fixture\n")
    write_file(release / "python" / "bytecode_probe.py", "VALUE = 1\n")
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
    rscript_fixture = """#!/bin/sh
set -eu
[ "$R_LIBS" = "$SOP_GEO_002_TOOL_ROOT/lib/R/library" ]
[ "$R_LIBS_USER" = "$SOP_GEO_002_TOOL_ROOT/lib/R/library" ]
[ "$R_LIBS_SITE" = "$SOP_GEO_002_TOOL_ROOT/lib/R/library" ]
PYTHONPATH="$SOP_GEO_002_ROOT/python" exec "$SOP_GEO_002_PYTHON" -c 'import os; assert os.environ.get("PYTHONDONTWRITEBYTECODE") == "1"; import bytecode_probe'
"""
    write_file(stage / "bin/Rscript", rscript_fixture, 0o755)
    for relative in ("bin/conda", "bin/java", "nextflow"):
        write_file(stage / relative, "runtime fixture\n", 0o755)
    python_runtime = stage / "bin/python3"
    python_runtime.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sys.executable, python_runtime)
    os.chmod(python_runtime, 0o755)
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


def expect_error(action, reason):
    try:
        action()
        raise AssertionError(f"expected {reason}")
    except lifecycle.LifecycleError as error:
        assert error.reason == reason, (error.reason, reason)


def archive_members(archive, members):
    with tarfile.open(archive, "w:gz") as handle:
        for member, payload in members:
            handle.addfile(member, io.BytesIO(payload) if payload else None)
    write_file(archive.with_name(archive.name + ".sha256"), f"{lifecycle.sha256_file(archive)}  {archive.name}\n")


with tempfile.TemporaryDirectory(prefix="sop-geo-002-v08-test-") as temporary:
    base = pathlib.Path(temporary)
    installed_wrapper = (ROOT / "bin" / "SOP-GEO-002").read_text(encoding="utf-8")
    bytecode_guard = installed_wrapper.index("export PYTHONDONTWRITEBYTECODE=1")
    assert installed_wrapper.count("export PYTHONDONTWRITEBYTECODE=1") == 1
    assert bytecode_guard < installed_wrapper.index('if [ "${1-}" = "--uninstall" ]')
    assert bytecode_guard < installed_wrapper.index('if [ "${1-}" = "--upgrade" ]')
    with (ROOT / "config" / "product_dependencies.tsv").open(newline="", encoding="utf-8") as handle:
        dependency_rows = list(csv.DictReader(handle, delimiter="\t"))
    wget_rows = {(row["platform"], row["component"]): row for row in dependency_rows}
    constraint = ">=1.20.1,<1.21"
    assert wget_rows[("linux-x86_64", "GNU-wget")]["version"] == "1.20.1"
    assert wget_rows[("darwin-arm64", "GNU-wget")]["version"] == "1.20.3"
    assert wget_rows[("linux-x86_64", "GNU-wget-compatibility")]["version"] == constraint
    assert wget_rows[("darwin-arm64", "GNU-wget-compatibility")]["version"] == constraint
    assert lifecycle._wget_version_is_compatible("1.20.1", constraint)
    assert lifecycle._wget_version_is_compatible("1.20.3", constraint)
    assert not lifecycle._wget_version_is_compatible("1.21.4", constraint)
    assert not lifecycle._wget_version_is_compatible("1.25.0", constraint)
    compatible = [version for version in ("1.20.1", "1.20.3", "1.21.4", "1.25.0")
                  if lifecycle._wget_version_is_compatible(version, constraint)]
    assert max(compatible, key=lambda value: tuple(map(int, value.split(".")))) == "1.20.3"
    assert lifecycle.sha256_file(ROOT / "config" / "conda_explicit_spec.txt") == \
        "229adb08fb6f0e0dcb8ae5831fae258c2e885b257d9430216ce7a25e3e5f58b1"
    if lifecycle.platform_label() == "darwin-arm64":
        assert wget_rows[("darwin-arm64", "GEOquery")]["expected_sha256"] == \
            "12d06a57a5ff01924640628cf55d47487b176114db8d53aa942ee01e73eb4b58"
        assert wget_rows[("darwin-arm64", "Biobase")]["expected_sha256"] == \
            "017b0af259badd5bc880b8c88d926c5039184a07f35f139cf7b94898b28f04c8"
    assert len(lifecycle.epoch_millis()) == 13 and lifecycle.epoch_millis().isdigit()
    original_platform = lifecycle.sys.platform
    lifecycle.sys.platform = "darwin"
    try:
        assert lifecycle.platform_label() == "darwin-arm64"
        source = base / "darwin-source"
        target = base / "darwin-target"
        source.write_text("first\n", encoding="utf-8")
        lifecycle.atomic_noreplace(source, target)
        assert not source.exists() and target.read_text(encoding="utf-8") == "first\n"
        source.write_text("second\n", encoding="utf-8")
        expect_error(lambda: lifecycle.atomic_noreplace(source, target), "PUBLICATION_TARGET_EXISTS")
        assert source.read_text(encoding="utf-8") == "second\n"
        assert target.read_text(encoding="utf-8") == "first\n"
    finally:
        lifecycle.sys.platform = original_platform

    absolute = tarfile.TarInfo("/absolute-member")
    absolute.size = 1
    expect_error(lambda: (archive_members(base / "absolute.tar.gz", [(absolute, b"x")]), lifecycle.extract_archive(base / "absolute.tar.gz")), "UNSAFE_BUNDLE_PATH")
    traversal = tarfile.TarInfo("root/../traversal")
    traversal.size = 1
    expect_error(lambda: (archive_members(base / "traversal.tar.gz", [(traversal, b"x")]), lifecycle.extract_archive(base / "traversal.tar.gz")), "UNSAFE_BUNDLE_PATH")
    for index, member_type in enumerate((tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.SYMTYPE, tarfile.LNKTYPE), start=1):
        archive_path = base / f"unsafe-{index}.tar.gz"
        member = tarfile.TarInfo(f"unsafe-{index}")
        member.type = member_type
        member.linkname = "target"
        expect_error(lambda member=member, archive_path=archive_path: (archive_members(archive_path, [(member, b"")]), lifecycle.extract_archive(archive_path)), "UNSAFE_ARCHIVE_MEMBER")

    bundle = fake_bundle(base, "one")
    lifecycle.validate_bundle(bundle)
    bundled_documents = {
        path.relative_to(bundle / "release/0.9.0").as_posix()
        for path in (bundle / "release/0.9.0").rglob("*.md")
    }
    assert bundled_documents == {"README.md", *lifecycle.RELEASE_DOCUMENTS}
    assert "docs/core_implementation_plan.md" not in bundled_documents
    assert "docs/toolchain_probe.md" not in bundled_documents
    assert (bundle / "release/0.9.0/SOP_GEO_002_v0.9.0.R").is_file()
    assert not (bundle / "release/0.9.0/SOP_GEO_002_v0.8.0.R").exists()
    home = base / "home"
    home.mkdir()
    assert lifecycle.install_bundle(bundle, home, provisioner=fake_provisioner) == "INSTALLED"
    installed_manifest = json.loads((home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    initial_manifest_bytes = (home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_bytes()
    assert installed_manifest["active_release"] == "0.9.0"
    assert installed_manifest["platform"] == "darwin-arm64"
    assert (home / ".local/share/SOP-GEO-002/releases/0.9.0/RELEASE_MANIFEST.json").is_file()
    assert installed_manifest["release_identity"] == json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))["release_identity"]
    installed_release = home / ".local/share/SOP-GEO-002/releases/0.9.0"
    for source in sorted(path for path in (bundle / "release/0.9.0").rglob("*") if path.is_file()):
        relative = source.relative_to(bundle / "release/0.9.0")
        target = installed_release / relative
        assert target.read_bytes() == source.read_bytes()
        assert stat.S_IMODE(target.stat().st_mode) == stat.S_IMODE(source.stat().st_mode)

    activation_home = base / "activation-home"
    activation_home.mkdir()
    original_manifest_writer = lifecycle._install_manifest
    activation_observations = []
    def observing_manifest_writer(*args, **kwargs):
        activation_observations.append((
            (activation_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").exists(),
            (activation_home / ".local/share/SOP-GEO-002/releases/0.9.0").is_dir(),
        ))
        return original_manifest_writer(*args, **kwargs)
    lifecycle._install_manifest = observing_manifest_writer
    try:
        assert lifecycle.install_bundle(bundle, activation_home, provisioner=fake_provisioner) == "INSTALLED"
    finally:
        lifecycle._install_manifest = original_manifest_writer
    assert activation_observations == [(False, True)]

    preactivation_home = base / "preactivation-home"
    preactivation_home.mkdir()
    def fail_before_manifest(*args, **kwargs):
        raise lifecycle.LifecycleError("PRE_ACTIVATION_FAILURE", "fixture")
    lifecycle._install_manifest = fail_before_manifest
    try:
        expect_error(lambda: lifecycle.install_bundle(bundle, preactivation_home, provisioner=fake_provisioner), "PRE_ACTIVATION_FAILURE")
    finally:
        lifecycle._install_manifest = original_manifest_writer
    assert not (preactivation_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").exists()
    assert not list((preactivation_home / ".local/share/SOP-GEO-002/releases").glob("*"))
    assert not list((preactivation_home / ".local/share/SOP-GEO-002/toolchains").glob("*"))

    postactivation_home = base / "postactivation-home"
    postactivation_home.mkdir()
    original_post_probe = lifecycle._post_activation_probe
    def fail_after_manifest(*args, **kwargs):
        raise lifecycle.LifecycleError("POST_ACTIVATION_FAILURE", "fixture")
    lifecycle._post_activation_probe = fail_after_manifest
    try:
        expect_error(lambda: lifecycle.install_bundle(bundle, postactivation_home, provisioner=fake_provisioner), "POST_ACTIVATION_FAILURE")
    finally:
        lifecycle._post_activation_probe = original_post_probe
    assert not (postactivation_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").exists()
    assert not list((postactivation_home / ".local/share/SOP-GEO-002/releases").glob("*"))
    assert not list((postactivation_home / ".local/share/SOP-GEO-002/toolchains").glob("*"))
    setup_lines = lifecycle._path_setup_lines(home)
    assert setup_lines[0] == "PATH_SETUP_REQUIRED"
    assert f"wrapper={home}/.local/bin/SOP-GEO-002" in setup_lines
    assert any("temporary_command=export PATH=" in line for line in setup_lines)
    assert any("$HOME/.zprofile" in line for line in setup_lines)
    previous_path = os.environ.get("PATH")
    os.environ["PATH"] = "/usr/bin:/bin"
    try:
        assert not lifecycle._wrapper_is_on_path(home)
        output = io.StringIO()
        with __import__("contextlib").redirect_stdout(output):
            lifecycle._report_lifecycle_result("INSTALLED", home)
        assert "PATH_SETUP_REQUIRED" in output.getvalue()
        os.environ["PATH"] = str(home / ".local/bin") + os.pathsep + "/usr/bin:/bin"
        assert lifecycle._wrapper_is_on_path(home)
    finally:
        if previous_path is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = previous_path
    zprofile = home / ".zprofile"
    zprofile.write_text('export PATH="$HOME/.local/bin:$PATH"\n', encoding="utf-8")
    login = subprocess.run(
        ["/bin/zsh", "-d", "-l", "-c", "command -v SOP-GEO-002; SOP-GEO-002 --version"],
        env={**os.environ, "HOME": str(home), "ZDOTDIR": str(home), "PATH": "/usr/bin:/bin"},
        text=True, capture_output=True, check=False,
    )
    assert login.returncode == 0, login.stderr or login.stdout
    assert str(home / ".local/bin/SOP-GEO-002") in login.stdout and "release_identity=" in login.stdout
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
    routine_result = subprocess.run(
        [wrapper, "GSE1"],
        env={**os.environ, "HOME": str(home)},
        text=True,
        capture_output=True,
        check=False,
    )
    assert routine_result.returncode == 0, routine_result.stderr or routine_result.stdout
    python_runtime = home / installed_manifest["toolchain_path"] / "bin/python3"
    python_saved = python_runtime.with_name("python3.managed-test")
    python_runtime.rename(python_saved)
    python_runtime.symlink_to("/usr/bin/python3")
    escaped_runtime = subprocess.run([wrapper, "GSE1"], env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert escaped_runtime.returncode == 2 and "escapes toolchain" in escaped_runtime.stderr
    python_runtime.unlink()
    python_saved.rename(python_runtime)
    assert not list(installed_release.rglob("__pycache__"))
    assert not list(installed_release.rglob("*.pyc"))
    version = subprocess.run([wrapper, "--version"], env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert version.returncode == 0 and "release_identity=" in version.stdout
    arbitrary_cwd_version = subprocess.run([wrapper, "--version"], cwd=str(base), env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert arbitrary_cwd_version.returncode == 0 and "0.9.0" in arbitrary_cwd_version.stdout
    help_result = subprocess.run([wrapper, "--help"], env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False)
    assert help_result.returncode == 0 and "--from" in help_result.stdout and "darwin-arm64" in help_result.stdout
    absent_runtime = subprocess.run([wrapper, "--version"], env={**os.environ, "HOME": str(base / "absent-runtime-home")}, text=True, capture_output=True, check=False)
    assert absent_runtime.returncode == 0 and "(not installed)" in absent_runtime.stdout
    old_toolchain_path = home / installed_manifest["toolchain_path"]
    upgraded = fake_bundle(base, "upgrade", "0.9.1")
    upgraded_archive = base / "SOP-GEO-002-v0.9.1-linux-x86_64.tar.gz"
    archive_bundle(upgraded, upgraded_archive)
    assert lifecycle.choose_upgrade_archive(base, "0.9.0", current_identity=installed_manifest["release_identity"]) == upgraded_archive
    candidate_dir = base / "archive-candidates"
    candidate_dir.mkdir()
    older = fake_bundle(base, "older", "0.8.9")
    archive_bundle(older, candidate_dir / "SOP-GEO-002-v0.8.9-linux-x86_64.tar.gz")
    newer_a = fake_bundle(base, "newer-a", "0.9.2")
    newer_b = fake_bundle(base, "newer-b", "0.9.3")
    archive_bundle(newer_a, candidate_dir / "SOP-GEO-002-v0.9.2-linux-x86_64.tar.gz")
    archive_bundle(newer_b, candidate_dir / "SOP-GEO-002-v0.9.3-linux-x86_64.tar.gz")
    empty_candidate_dir = base / "empty-candidates"
    empty_candidate_dir.mkdir()
    expect_error(lambda: lifecycle.choose_upgrade_archive(empty_candidate_dir, "0.9.0"), "NO_VALID_UPGRADE_ARCHIVE")
    expect_error(lambda: lifecycle.choose_upgrade_archive(candidate_dir, "0.9.0"), "MULTIPLE_UPGRADE_ARCHIVES")
    single_candidate_dir = base / "single-candidate"
    single_candidate_dir.mkdir()
    archive_bundle(older, single_candidate_dir / "SOP-GEO-002-v0.8.9-linux-x86_64.tar.gz")
    archive_bundle(upgraded, single_candidate_dir / "SOP-GEO-002-v0.9.1-linux-x86_64.tar.gz")
    assert lifecycle.choose_upgrade_archive(single_candidate_dir, "0.9.0") == single_candidate_dir / "SOP-GEO-002-v0.9.1-linux-x86_64.tar.gz"
    explicit_home = base / "explicit-home"
    explicit_home.mkdir()
    assert lifecycle.install_bundle(bundle, explicit_home, provisioner=fake_provisioner) == "INSTALLED"
    assert lifecycle.upgrade_from_cwd(explicit_home, str(upgraded_archive), provisioner=fake_provisioner) == "UPGRADED"
    assert lifecycle.install_bundle(upgraded, home, upgrade=True, provisioner=fake_provisioner) == "UPGRADED"
    upgraded_manifest = json.loads((home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    assert upgraded_manifest["version"] == "0.9.1"
    assert not (home / ".local/share/SOP-GEO-002/releases/0.9.0").exists()
    assert not old_toolchain_path.exists()
    assert not any((home / ".local/share/SOP-GEO-002/transactions").iterdir())
    downgraded = fake_bundle(base, "downgrade", "0.8.9")
    try:
        lifecycle.install_bundle(downgraded, home, upgrade=True, provisioner=fake_provisioner)
        raise AssertionError("downgrade was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DOWNGRADE_REJECTED"
    conflicting = fake_bundle(base, "conflict", "0.9.1")
    try:
        lifecycle.install_bundle(conflicting, home, upgrade=True, provisioner=fake_provisioner)
        raise AssertionError("same-version identity conflict was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "SAME_VERSION_IDENTITY_CONFLICT"
    same_version_home = base / "same-version-home"
    same_version_home.mkdir()
    same_version_initial = fake_bundle(base, "same-version-initial", "0.9.0")
    same_version_replacement = fake_bundle(base, "same-version-replacement", "0.9.0")
    replacement_archive = base / "SOP-GEO-002-v0.9.0-explicit-replacement.tar.gz"
    archive_bundle(same_version_replacement, replacement_archive)
    write_file(same_version_home / ".zprofile", "profile sentinel\n")
    write_file(same_version_home / ".zshrc", "zshrc sentinel\n")
    profile_bytes = {name: (same_version_home / name).read_bytes() for name in (".zprofile", ".zshrc")}
    assert lifecycle.install_bundle(same_version_initial, same_version_home, provisioner=fake_provisioner) == "INSTALLED"
    initial_same_version_manifest = (same_version_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_bytes()
    expect_error(
        lambda: lifecycle.install_bundle(same_version_replacement, same_version_home, upgrade=True, provisioner=fake_provisioner),
        "SAME_VERSION_IDENTITY_CONFLICT",
    )
    original_post_activation = lifecycle._post_activation_probe
    lifecycle._post_activation_probe = lambda *_: (_ for _ in ()).throw(lifecycle.LifecycleError("POST_ACTIVATION_FAILURE"))
    try:
        expect_error(
            lambda: lifecycle.upgrade_from_cwd(same_version_home, str(replacement_archive), provisioner=fake_provisioner),
            "POST_ACTIVATION_FAILURE",
        )
    finally:
        lifecycle._post_activation_probe = original_post_activation
    assert (same_version_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_bytes() == initial_same_version_manifest
    assert lifecycle.upgrade_from_cwd(same_version_home, str(replacement_archive), provisioner=fake_provisioner) == "UPGRADED"
    assert json.loads((same_version_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text())["release_identity"] == \
        json.loads((same_version_replacement / "RELEASE_MANIFEST.json").read_text())["release_identity"]
    assert {name: (same_version_home / name).read_bytes() for name in (".zprofile", ".zshrc")} == profile_bytes
    assert not list((same_version_home / ".local/share/SOP-GEO-002").glob("*.rollback-*"))
    assert not list((same_version_home / ".local/bin").glob("SOP-GEO-002.rollback-*"))
    rollback_home = base / "rollback-home"
    rollback_home.mkdir()
    assert lifecycle.install_bundle(bundle, rollback_home, provisioner=fake_provisioner) == "INSTALLED"
    try:
        lifecycle.install_bundle(upgraded, rollback_home, upgrade=True, provisioner=failing_provisioner)
        raise AssertionError("failed upgrade was accepted")
    except lifecycle.LifecycleError as error:
        assert error.reason == "DEPENDENCY_PROVISION_FAILED"
    rollback_manifest = json.loads((rollback_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    assert rollback_manifest["version"] == "0.9.0"
    assert (rollback_home / ".local/share/SOP-GEO-002/releases/0.9.0").exists()
    assert not (rollback_home / ".local/share/SOP-GEO-002/releases/0.9.1").exists()
    assert not any((rollback_home / ".local/share/SOP-GEO-002/transactions").iterdir())
    assert lifecycle.uninstall(rollback_home) == "UNINSTALLED"
    shared_home = base / "shared-home"
    shared_home.mkdir()
    shared_sentinel = shared_home / "shared-cache" / "keep.txt"
    write_file(shared_sentinel, "keep\n")
    assert lifecycle.install_bundle(bundle, shared_home, provisioner=fake_provisioner) == "INSTALLED"
    assert lifecycle.uninstall(shared_home) == "UNINSTALLED"
    assert shared_sentinel.read_text(encoding="utf-8") == "keep\n"

    poison_dir = base / "poison-bin"
    poison_python_marker = base / "poison-python-called"
    poison_conda_marker = base / "poison-conda-called"
    write_file(poison_dir / "python3", f"#!/bin/sh\nprintf x > {poison_python_marker}\nexit 77\n", 0o755)
    write_file(poison_dir / "conda", f"#!/bin/sh\nprintf x > {poison_conda_marker}\nexit 77\n", 0o755)
    bootstrap_stub = base / "bootstrap-stub"
    write_file(bootstrap_stub, f"#!/bin/sh\nprintf x > {base / 'bootstrap-called'}\nexit 0\n", 0o755)
    lock_fixture = base / "lock.txt"
    write_file(lock_fixture, "@EXPLICIT\n")
    previous_path = os.environ.get("PATH")
    previous_conda_exe = os.environ.get("CONDA_EXE")
    os.environ["PATH"] = str(poison_dir) + os.pathsep + "/usr/bin:/bin"
    os.environ["CONDA_EXE"] = str(poison_dir / "conda")
    try:
        result = lifecycle._run_bootstrap_create(bootstrap_stub, base / "bootstrap-root", base / "package-cache", lock_fixture, base / "bootstrap-target")
        assert result.returncode == 0 and (base / "bootstrap-called").exists()
    finally:
        if previous_path is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = previous_path
        if previous_conda_exe is None:
            os.environ.pop("CONDA_EXE", None)
        else:
            os.environ["CONDA_EXE"] = previous_conda_exe
    assert not poison_conda_marker.exists()

    poisoned_home = base / "poisoned-home"
    poisoned_home.mkdir()
    assert lifecycle.install_bundle(bundle, poisoned_home, provisioner=fake_provisioner) == "INSTALLED"
    poisoned_manifest_path = poisoned_home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json"
    poisoned_manifest_bytes = poisoned_manifest_path.read_bytes()
    same_archive = base / "SOP-GEO-002-v0.9.0-same.tar.gz"
    archive_bundle(bundle, same_archive)
    poisoned_env = {**os.environ, "HOME": str(poisoned_home), "PATH": str(poison_dir) + os.pathsep + "/usr/bin:/bin"}
    no_op = subprocess.run([poisoned_home / ".local/bin/SOP-GEO-002", "--upgrade", "--from", str(same_archive)], cwd=str(base), env=poisoned_env, text=True, capture_output=True, check=False)
    assert no_op.returncode == 0 and poisoned_manifest_path.read_bytes() == poisoned_manifest_bytes
    assert not poison_python_marker.exists()
    uninstall_result = subprocess.run([poisoned_home / ".local/bin/SOP-GEO-002", "--uninstall"], env=poisoned_env, text=True, capture_output=True, check=False)
    assert uninstall_result.returncode == 0 and not poison_python_marker.exists()
    assert not (poisoned_home / ".local/share/SOP-GEO-002").exists()

    incomplete_output = base / "incomplete-bundle-output"
    incomplete_output.mkdir()
    missing_jar = base / "missing-nextflow-framework.jar"
    toolchain_root = pathlib.Path.home() / "SOP_GEO_Development" / "_toolchains" / "SOP-GEO-002"
    external_tool = next(path for path in toolchain_root.rglob("nextflow") if path.is_file() and path.name == "nextflow")
    external_fetchngs = next(path for path in toolchain_root.rglob("fetchngs") if path.is_dir() and path.parent.name == "nf-core")
    expect_error(lambda: lifecycle.build_bundle(ROOT, incomplete_output, lock=ROOT / "config/conda_explicit_spec.txt", nextflow=external_tool, nextflow_jar=missing_jar, fetchngs=external_fetchngs, r_library=ROOT / "missing-r-library"), "NEXTFLOW_FRAMEWORK_ASSET_REQUIRED")
    assert not list(incomplete_output.glob("*.tar.gz"))

    missing_document = "docs/required-document-for-test.md"
    original_documents = lifecycle.RELEASE_DOCUMENTS
    lifecycle.RELEASE_DOCUMENTS = original_documents + (missing_document,)
    try:
        expect_error(
            lambda: lifecycle._copy_payload(
                ROOT, base / "missing-document-stage", "0.9.0",
                ROOT / "config/conda_explicit_spec.txt", external_tool,
                missing_jar, external_fetchngs, ROOT / "missing-r-library"
            ),
            "BUNDLE_SOURCE_NOT_REGULAR",
        )
    finally:
        lifecycle.RELEASE_DOCUMENTS = original_documents

    fetchngs_source = base / "fetchngs-runtime-source"
    write_file(fetchngs_source / "main.nf", "workflow runtime\n")
    write_file(fetchngs_source / "nextflow.config", "manifest.version = '1.12.0'\n")
    write_file(fetchngs_source / "LICENSE", "license\n")
    write_file(fetchngs_source / "modules" / "runtime" / "main.nf", "process runtime {}\n")
    write_file(fetchngs_source / "modules" / "local" / "sra_fastq_ftp" / "main.nf",
               'process SRA_FASTQ_FTP {\n    conda "conda-forge::wget=1.20.1"\n'
               '    script:\n    """\n    wget -O reads.fastq.gz "$url"\n    """\n}\n')
    write_file(fetchngs_source / "modules" / "runtime" / "README.md", "development docs\n")
    write_file(fetchngs_source / "modules" / "runtime" / "tests" / "main.nf.test", "development test\n")
    write_file(fetchngs_source / ".gitignore", "work/\n")
    write_file(fetchngs_source / ".github" / "workflows" / "test.yml", "development workflow\n")
    write_file(fetchngs_source / "README.md", "development docs\n")
    fetchngs_runtime = base / "fetchngs-runtime-payload"
    lifecycle._copy_fetchngs_runtime(fetchngs_source, fetchngs_runtime)
    assert (fetchngs_runtime / "main.nf").is_file()
    assert (fetchngs_runtime / "nextflow.config").is_file()
    assert (fetchngs_runtime / "LICENSE").is_file()
    assert (fetchngs_runtime / "modules" / "runtime" / "main.nf").is_file()
    assert not (fetchngs_runtime / "modules" / "runtime" / "README.md").exists()
    assert not (fetchngs_runtime / "modules" / "runtime" / "tests").exists()
    assert not (fetchngs_runtime / ".gitignore").exists()
    assert not (fetchngs_runtime / ".github").exists()
    assert not (fetchngs_runtime / "README.md").exists()

    r_library_source = base / "r-library-source"
    for package in ("GEOquery", "Biobase"):
        write_file(r_library_source / package / "R" / package, "runtime\n")
        write_file(r_library_source / package / "help" / "index", "runtime help\n")
        write_file(r_library_source / package / "tests" / "test.R", "development test\n")
        write_file(r_library_source / package / "unitTests" / "test_unit.R", "development unit test\n")
        write_file(r_library_source / package / "testClass.R", "development root test\n")
        write_file(r_library_source / package / "doc" / "guide.html", "development doc\n")
        write_file(r_library_source / package / "vignettes" / "guide.Rmd", "development vignette\n")
        write_file(r_library_source / package / ".git" / "config", "development git metadata\n")
        write_file(r_library_source / package / "README.md", "development markdown\n")
    r_library_runtime = base / "r-library-runtime"
    lifecycle._copy_r_library_runtime(r_library_source, r_library_runtime)
    for package in ("GEOquery", "Biobase"):
        assert (r_library_runtime / package / "R" / package).is_file()
        assert (r_library_runtime / package / "help" / "index").is_file()
        assert not (r_library_runtime / package / "tests").exists()
        assert not (r_library_runtime / package / "unitTests").exists()
        assert not (r_library_runtime / package / "testClass.R").exists()
        assert not (r_library_runtime / package / "doc").exists()
        assert not (r_library_runtime / package / "vignettes").exists()
        assert not (r_library_runtime / package / ".git").exists()
        assert not (r_library_runtime / package / "README.md").exists()

    if lifecycle.platform_label() == "darwin-arm64":
        # Darwin projects the one frozen upstream Wget pin to the product-owned,
        # pre-materialized exact osx-arm64 task runtime while preserving the module.
        dependencies = lifecycle.read_dependency_manifest(ROOT / "config" / "product_dependencies.tsv")
        expect_error(lambda: lifecycle._validate_wget_task_lock(base / "missing-wget-lock", dependencies),
                     "WGET_TASK_LOCK_INVALID")
        first_lock = lifecycle._validate_wget_task_lock(ROOT, dependencies)
        second_lock = lifecycle._validate_wget_task_lock(ROOT, dependencies)
        assert first_lock == second_lock and lifecycle.sha256_file(first_lock) == lifecycle.sha256_file(second_lock)
        projected_runtime = base / "fetchngs-runtime-projected"
        lifecycle._copy_fetchngs_runtime(fetchngs_source, projected_runtime, dependencies)
        upstream_module = (fetchngs_source / "modules" / "local" / "sra_fastq_ftp" / "main.nf").read_text()
        projected_module = (projected_runtime / "modules" / "local" / "sra_fastq_ftp" / "main.nf").read_text()
        projected_line = '    conda "${projectDir}/../../../../task-runtimes/wget"'
        assert upstream_module.count('    conda "conda-forge::wget=1.20.1"') == 1
        assert projected_module.count(projected_line) == 1
        assert 'conda-forge::wget=1.20.1' not in projected_module
        assert projected_module.replace(projected_line, '    conda "conda-forge::wget=1.20.1"') == upstream_module
        assert 'wget -O reads.fastq.gz "$url"' in projected_module
        assert lifecycle.sha256_file(lifecycle._validate_wget_task_lock(ROOT, dependencies)) == \
            lifecycle._dependency_row(dependencies, "GNU-wget-lock")["expected_sha256"]

        for count in (0, 2):
            invalid_source = base / f"fetchngs-runtime-invalid-{count}"
            shutil.copytree(fetchngs_source, invalid_source)
            invalid_module = invalid_source / "modules" / "local" / "sra_fastq_ftp" / "main.nf"
            text = invalid_module.read_text()
            if count == 0:
                text = text.replace('conda-forge::wget=1.20.1', 'conda-forge::wget=1.20.3')
            else:
                text += '\n    conda "conda-forge::wget=1.20.1"\n'
            invalid_module.write_text(text)
            expect_error(
                lambda source=invalid_source, destination=base / f"fetchngs-runtime-invalid-output-{count}":
                    lifecycle._copy_fetchngs_runtime(source, destination, dependencies),
                "WGET_TASK_PROJECTION_INVALID",
            )

    for invalid in ("relative.tar.gz", str(base), str(base / "missing.tar.gz")):
        try:
            lifecycle.choose_upgrade_archive(base, "0.8.1", invalid)
            raise AssertionError("invalid --from path was accepted")
        except lifecycle.LifecycleError as error:
            assert error.reason == "UPGRADE_FROM_MUST_BE_ABSOLUTE_FILE"
    expect_error(lambda: lifecycle.main(["--upgrade", "--from", str(upgraded_archive), "extra"]), "UNEXPECTED_LIFECYCLE_ARGUMENT")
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

print("PASS: product bundle validation, product-owned install, static wrapper, no-op, foreign protection, and uninstall")
