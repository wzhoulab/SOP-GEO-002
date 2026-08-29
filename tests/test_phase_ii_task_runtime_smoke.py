#!/usr/bin/env python3
"""v1.1 host-capability and route-boundary smoke tests."""

from __future__ import annotations

import os
import pathlib
import re
import sys
import tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import runtime_preflight as preflight


with tempfile.TemporaryDirectory(prefix="sop-geo-002-preflight-") as temporary:
    root = pathlib.Path(temporary)
    fake = pathlib.Path(sys.executable)
    capabilities = {
        name: preflight.Capability(name, fake, "test", "test")
        for name in ("Rscript", "Python", "Java", "Nextflow", "GNU-wget", "MD5")
    }
    with mock.patch.dict(os.environ, {
        "CONDA_PREFIX": "/foreign/conda", "CONDA_DEFAULT_ENV": "foreign",
        "NXF_VER": "foreign", "JAVA_HOME": "/foreign/java", "R_LIBS": "/foreign/r",
        "SOP_GEO_002_NXF_HOME": str(root),
        "PATH": "/first:/second",
    }, clear=False):
        environment, metadata = preflight.controlled_environment(root, capabilities)
    assert "CONDA_PREFIX" not in environment and "NXF_VER" not in environment
    assert "JAVA_HOME" not in environment and "R_LIBS" not in environment
    assert environment["NXF_HOME"] == str(root)
    assert "NXF_VER" not in environment
    assert "CONDARC" not in environment
    assert "NXF_CONDA_CACHEDIR" not in environment
    assert metadata["removed_environment"]
    assert environment["NXF_SYNTAX_PARSER"] == "v1"
    assert metadata["nextflow_syntax_parser"] == "v1"
    assert metadata["nextflow_syntax_parser_authority"] == "product"
    assert metadata["nextflow_syntax_parser_reason"] == "fetchngs 1.12.0 compatibility"

with tempfile.TemporaryDirectory(prefix="sop-geo-002-portable-time-") as temporary:
    root = pathlib.Path(temporary)
    python = pathlib.Path(sys.executable).resolve()
    malicious = root / "user-python-path"
    malicious.mkdir()
    (malicious / "sitecustomize.py").write_text("raise SystemExit('user site must not run')\n", encoding="utf-8")
    base_environment = dict(os.environ, PYTHONPATH=str(malicious), PYTHONUSERBASE=str(malicious))
    first = preflight.portable_epoch_millis(python, root, base_environment)
    second = preflight.portable_epoch_millis(python, root, base_environment)
    assert re.fullmatch(r"[0-9]{13}", first)
    assert int(second) >= int(first)
    try:
        preflight.portable_epoch_millis(root / "missing-python", root, base_environment)
    except preflight.PreflightError as error:
        assert str(error).startswith("PYTHON_EPOCH_MILLISECONDS_FAILED:")
    else:
        raise AssertionError("unavailable Python was accepted by the epoch probe")
    failing = root / "failing-python"
    failing.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
    failing.chmod(0o700)
    try:
        preflight.portable_epoch_millis(failing, root, base_environment)
    except preflight.PreflightError as error:
        assert "PYTHON_EPOCH_MILLISECONDS_FAILED:exit=7" in str(error)
    else:
        raise AssertionError("failing Python was accepted by the epoch probe")

rows = preflight.validate_projection(ROOT)
assert {row["component"] for row in rows} == {"fetchngs-projection", "fetchngs-route"}
override = (ROOT / "config/nextflow_override.config").read_text()
workflow = (ROOT / "vendor/fetchngs-1.12.0/workflows/sra/main.nf").read_text()
assert "params.download_method = 'ftp'" in override
assert "conda.enabled = false" in override
assert "docker.enabled = false" in override
assert "maxRetries = 0" in override
controller_source = (ROOT / "python/deliver.py").read_text()
assert '"-profile"' not in controller_source
assert "profile conda" not in controller_source.lower()
assert "PYTHON_EPOCH_MILLISECONDS_PROBE_FAILED" in controller_source
assert "FETCHNGS_EXECUTION_PROFILE=host" in (ROOT / "config/tool_versions.env").read_text()
assert "Date" not in preflight.CAPABILITIES
assert "Date" not in preflight.REQUIRED_CAPABILITIES
assert "date +" not in (ROOT / "python/runtime_preflight.py").read_text()
assert "date +" not in (ROOT / "config/product_dependencies.tsv").read_text()
assert "GNU-wget" in preflight.REQUIRED_CAPABILITIES
assert "Java" in preflight.REQUIRED_CAPABILITIES
assert "Nextflow" in preflight.REQUIRED_CAPABILITIES
assert "params.download_method == 'sratools'" in workflow
assert "params.download_method == 'aspera'" in workflow
assert "nf-core/configs" not in (ROOT / "vendor/fetchngs-1.12.0/nextflow.config").read_text()

with mock.patch.object(preflight.shutil, "which", return_value=None):
    with tempfile.TemporaryDirectory(prefix="sop-geo-002-missing-capability-") as temporary:
        with mock.patch.dict(os.environ, {"SOP_GEO_002_NXF_HOME": temporary}, clear=False):
            try:
                preflight.run_preflight(ROOT, pathlib.Path(temporary))
            except preflight.PreflightError as error:
                assert str(error).startswith("HOST_CAPABILITY_MISSING:")
                assert "Date" not in str(error)
                assert all(name in str(error) for name in ("Java", "Nextflow", "GNU-wget"))
            else:
                raise AssertionError("missing host capabilities were accepted")

print("v1.1 capability and route smoke: PASS")
