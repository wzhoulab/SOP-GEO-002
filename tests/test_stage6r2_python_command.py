#!/usr/bin/env python3
"""Focused tests for the occurrence-owned Python command name."""

from __future__ import annotations

import os
import pathlib
import stat
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import runtime_preflight as preflight


def capabilities(python: pathlib.Path) -> dict[str, preflight.Capability]:
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    return {
        "Rscript": preflight.Capability("Rscript", python, "test", "test"),
        "Python": preflight.Capability("Python", python, version, "Python " + version),
        "Java": preflight.Capability("Java", python, "test", "test"),
        "Nextflow": preflight.Capability("Nextflow", python, "test", "test"),
        "GNU-wget": preflight.Capability("GNU-wget", python, "test", "test"),
        "MD5": preflight.Capability("MD5", python, "test", "test"),
    }



_ENV_NAMES = ("SOP_GEO_002_NXF_HOME", "NXF_SYNTAX_PARSER", "NXF_INHERITED_TEST", "PATH")


def main():
    with tempfile.TemporaryDirectory(prefix="sop-geo-002-r2-python-") as temporary:
        root = pathlib.Path(temporary).resolve()
        host = root / "host-bin"
        host.mkdir()
        sentinel = root / "host-python-ran"
        hostile = host / "python"
        hostile.write_text(f"#!/bin/sh\ntouch {sentinel}\nexit 99\n", encoding="utf-8")
        hostile.chmod(0o755)
        os.environ["SOP_GEO_002_NXF_HOME"] = str(root)
        os.environ["NXF_SYNTAX_PARSER"] = "invalid"
        os.environ["NXF_INHERITED_TEST"] = "must-remove"
        os.environ["PATH"] = str(host)
        target = pathlib.Path(sys.executable).resolve()
        environment, metadata = preflight.controlled_environment(root, capabilities(target))
        launcher = root / "bin" / "python"
        assert launcher.is_file() and not launcher.is_symlink()
        assert stat.S_IMODE(launcher.stat().st_mode) == 0o755
        assert launcher.stat().st_nlink == 1
        assert environment["PATH"].split(os.pathsep)[0] == str(root / "bin")
        assert environment["NXF_SYNTAX_PARSER"] == "v1"
        assert "NXF_INHERITED_TEST" not in environment
        assert metadata["product_python_launcher"] == str(launcher)
        assert metadata["product_python_target"] == str(target)
        assert metadata["product_python_launcher_sha256"] == preflight.sha256_file(launcher)

        version = subprocess.run(["python", "--version"], env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        assert version.returncode == 0 and "Python " in version.stdout
        assert not sentinel.exists(), "hostile PATH python was executed"

        args_probe = root / "args_probe.py"
        args_probe.write_text("import sys; print('|'.join(sys.argv[1:]))\n", encoding="utf-8")
        forwarded = subprocess.run(["python", str(args_probe), "one", "two words"], env=environment, text=True, stdout=subprocess.PIPE, check=False)
        assert forwarded.returncode == 0 and forwarded.stdout.strip() == "one|two words"
        failing = root / "failing.py"
        failing.write_text("raise SystemExit(17)\n", encoding="utf-8")
        failed = subprocess.run(["python", str(failing)], env=environment, check=False)
        assert failed.returncode == 17

        foreign_root = root / "foreign"
        (foreign_root / "bin").mkdir(parents=True)
        (foreign_root / "bin" / "python").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (foreign_root / "bin" / "python").chmod(0o755)
        os.environ["SOP_GEO_002_NXF_HOME"] = str(foreign_root)
        try:
            preflight.controlled_environment(foreign_root, capabilities(target))
        except preflight.PreflightError as error:
            assert str(error).startswith("PYTHON_LAUNCHER_IDENTITY_MISMATCH:")
        else:
            raise AssertionError("foreign launcher was accepted")

        missing_root = root / "missing"
        os.environ["SOP_GEO_002_NXF_HOME"] = str(missing_root)
        missing = missing_root / "missing-python3"
        try:
            preflight.controlled_environment(missing_root, capabilities(missing))
        except preflight.PreflightError as error:
            assert str(error).startswith("PYTHON_COMMAND_TARGET_UNAVAILABLE:")
        else:
            raise AssertionError("missing Python target was accepted")

    print("PASS: Stage 6R2 product-owned Python command launcher, isolation, forwarding, and fail-closed tests")


if __name__ == "__main__":
    saved = {name: os.environ.get(name) for name in _ENV_NAMES}
    try:
        main()
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
