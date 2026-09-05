#!/usr/bin/env python3
"""Hermetic archive-entry tests for the v1.1 lifecycle import boundary."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import product_lifecycle as lifecycle


DOCUMENTED_INSTALL = './lifecycle.py --bundle-root "$PWD" --install'


def hermetic_environment(home: pathlib.Path, temporary: pathlib.Path) -> dict[str, str]:
    return {
        "HOME": str(home),
        "TMPDIR": str(temporary),
        "PATH": "/usr/bin:/bin",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def run_documented(bundle: pathlib.Path, home: pathlib.Path, temporary: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/sh", "-c", DOCUMENTED_INSTALL],
        cwd=bundle,
        env=hermetic_environment(home, temporary),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def extracted(archive: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    return lifecycle.extract_archive(archive)


with tempfile.TemporaryDirectory(prefix="sop-geo-002-r3-import-") as temporary:
    root = pathlib.Path(temporary)
    dist = root / "dist"
    archive = lifecycle.build_bundle(ROOT, dist)

    # The documented command is the archive qualification gate, with no
    # repository path, PYTHONPATH, or user-site dependency.
    extraction, bundle = extracted(archive)
    try:
        home = root / "clean-home"
        tmp = root / "clean-tmp"
        home.mkdir()
        tmp.mkdir()
        result = run_documented(bundle, home, tmp)
        assert result.returncode == 0, result.stdout
        assert "INSTALLED" in result.stdout
        assert (home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").is_file()
    finally:
        shutil.rmtree(extraction, ignore_errors=True)

    # Inspect the exact module loaded by a second fresh archive entry. The
    # repository and its python directory must not leak into sys.path.
    extraction, bundle = extracted(archive)
    try:
        home = root / "origin-home"
        tmp = root / "origin-tmp"
        home.mkdir()
        tmp.mkdir()
        probe = (
            "import pathlib, runpy, sys\n"
            "script = sys.argv[1]\n"
            "sys.argv = [script, '--bundle-root', str(pathlib.Path(script).parent), '--install']\n"
            "try: runpy.run_path(script, run_name='__main__')\n"
            "except SystemExit as exit: assert exit.code == 0\n"
            "module = pathlib.Path(sys.modules['runtime_preflight'].__file__).resolve()\n"
            "print('MODULE_ORIGIN=' + str(module))\n"
            "print('SYSPATH_ZERO=' + str(pathlib.Path(sys.path[0]).resolve()))\n"
            "print('PYTHONPATH_PRESENT=' + str('PYTHONPATH' in __import__('os').environ))\n"
        )
        external = root / "external"
        external.mkdir()
        (external / "runtime_preflight.py").write_text("EXTERNAL_MARKER = True\n", encoding="utf-8")
        result = subprocess.run(
            ["/usr/bin/python3", "-c", probe, str(bundle / "lifecycle.py")],
            cwd=external,
            env=hermetic_environment(home, tmp),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        expected = (bundle / "release/1.2.0/python/runtime_preflight.py").resolve()
        assert result.returncode == 0, result.stdout
        assert f"MODULE_ORIGIN={expected}" in result.stdout
        assert f"SYSPATH_ZERO={expected.parent}" in result.stdout
        assert "PYTHONPATH_PRESENT=False" in result.stdout
        assert str(ROOT) not in result.stdout
    finally:
        shutil.rmtree(extraction, ignore_errors=True)

    # A missing payload module fails before staging and cannot fall back to the
    # external same-name module or create active state.
    extraction, bundle = extracted(archive)
    try:
        home = root / "missing-home"
        tmp = root / "missing-tmp"
        home.mkdir()
        tmp.mkdir()
        expected = bundle / "release/1.2.0/python/runtime_preflight.py"
        expected.unlink()
        result = run_documented(bundle, home, tmp)
        assert result.returncode != 0
        assert "RUNTIME_PREFLIGHT_MODULE_MISSING" in result.stdout
        assert str(expected) in result.stdout
        assert not (home / ".local/share/SOP-GEO-002").exists()
    finally:
        shutil.rmtree(extraction, ignore_errors=True)

    # The fixed bundle layout is required; no host/repository search is made.
    extraction, bundle = extracted(archive)
    try:
        home = root / "layout-home"
        tmp = root / "layout-tmp"
        home.mkdir()
        tmp.mkdir()
        release = bundle / "release/1.2.0"
        release.rename(bundle / "release/1.2.0-hidden")
        result = run_documented(bundle, home, tmp)
        assert result.returncode != 0
        assert "BUNDLE_LAYOUT_INVALID" in result.stdout
        assert not (home / ".local/share/SOP-GEO-002").exists()
    finally:
        shutil.rmtree(extraction, ignore_errors=True)

    # A preloaded external module is rejected by identity, rather than being
    # silently replaced or used as a fallback.
    extraction, bundle = extracted(archive)
    try:
        home = root / "identity-home"
        tmp = root / "identity-tmp"
        home.mkdir()
        tmp.mkdir()
        external = root / "preloaded"
        external.mkdir()
        external_module = external / "runtime_preflight.py"
        external_module.write_text("EXTERNAL_MARKER = True\n", encoding="utf-8")
        probe = (
            "import importlib.util, pathlib, runpy, sys\n"
            "external = pathlib.Path(sys.argv[1]).resolve()\n"
            "spec = importlib.util.spec_from_file_location('runtime_preflight', external)\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "sys.modules['runtime_preflight'] = module\n"
            "script = sys.argv[2]\n"
            "sys.argv = [script, '--bundle-root', str(pathlib.Path(script).parent), '--install']\n"
            "runpy.run_path(script, run_name='__main__')\n"
        )
        result = subprocess.run(
            ["/usr/bin/python3", "-c", probe, str(external_module), str(bundle / "lifecycle.py")],
            cwd=root,
            env=hermetic_environment(home, tmp),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        assert result.returncode != 0
        assert "RUNTIME_PREFLIGHT_MODULE_IDENTITY_MISMATCH" in result.stdout
        assert not (home / ".local/share/SOP-GEO-002").exists()
    finally:
        shutil.rmtree(extraction, ignore_errors=True)

print("PASS: R3 hermetic lifecycle import, module identity, layout, and no-fallback gates")
