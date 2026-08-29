#!/usr/bin/env python3
"""v1.1 host-capability and route-boundary smoke tests."""

from __future__ import annotations

import os
import pathlib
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
        for name in ("Rscript", "Python", "Java", "Nextflow", "Date", "GNU-wget", "MD5")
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
assert "FETCHNGS_EXECUTION_PROFILE=host" in (ROOT / "config/tool_versions.env").read_text()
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
            else:
                raise AssertionError("missing host capabilities were accepted")

print("v1.1 capability and route smoke: PASS")
