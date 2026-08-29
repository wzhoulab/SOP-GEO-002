#!/usr/bin/env python3
"""Focused tests for product-owned Nextflow parser selection and probing."""

from __future__ import annotations

import os
import pathlib
import stat
import sys
import tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import runtime_preflight as preflight


def capabilities(nextflow: pathlib.Path) -> dict[str, preflight.Capability]:
    fake = pathlib.Path(sys.executable).resolve()
    return {
        "Rscript": preflight.Capability("Rscript", fake, "test", "test"),
        "Python": preflight.Capability("Python", fake, "test", "test"),
        "Java": preflight.Capability("Java", fake, "test", "test"),
        "Nextflow": preflight.Capability("Nextflow", nextflow, "26.04.6", "test"),
        "GNU-wget": preflight.Capability("GNU-wget", fake, "test", "test"),
        "MD5": preflight.Capability("MD5", fake, "test", "test"),
    }


with tempfile.TemporaryDirectory(prefix="sop-geo-002-r5-parser-") as temporary:
    root = pathlib.Path(temporary)
    nxf_home = root / "nxf-home"
    nxf_home.mkdir()
    fake_nextflow = root / "nextflow"
    capture = root / "capture"
    fake_nextflow.write_text(
        "#!/bin/sh\n"
        "printf '%s' \"$NXF_SYNTAX_PARSER\" > \"$SOP_GEO_002_R5_CAPTURE\"\n"
        "exit 0\n",
        encoding="utf-8",
    )
    fake_nextflow.chmod(fake_nextflow.stat().st_mode | stat.S_IXUSR)
    vendor = root / "vendor" / "fetchngs-1.12.0"
    vendor.mkdir(parents=True)

    for external in ("v2", "v1", "invalid"):
        with mock.patch.dict(os.environ, {
            "SOP_GEO_002_NXF_HOME": str(nxf_home),
            "SOP_GEO_002_R5_CAPTURE": str(capture),
            "NXF_SYNTAX_PARSER": external,
            "NXF_OTHER_INHERITED": "must-remove",
            "NXF_CONDA_CACHEDIR": "/foreign/cache",
        }, clear=False):
            environment, metadata = preflight.controlled_environment(root, capabilities(fake_nextflow))
        assert environment["NXF_SYNTAX_PARSER"] == "v1"
        assert environment["NXF_HOME"] == str(nxf_home.resolve())
        assert environment.get("NXF_OTHER_INHERITED") is None
        assert environment.get("NXF_CONDA_CACHEDIR") is None
        assert metadata["nextflow_syntax_parser_authority"] == "product"
        row = preflight.probe_fetchngs_config(root, capabilities(fake_nextflow), environment, root)
        assert row["status"] == "PASS"
        assert capture.read_text(encoding="ascii") == "v1"

    failing = root / "failing-nextflow"
    failing.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
    failing.chmod(failing.stat().st_mode | stat.S_IXUSR)
    with mock.patch.dict(os.environ, {"SOP_GEO_002_NXF_HOME": str(nxf_home)}, clear=False):
        environment, _ = preflight.controlled_environment(root, capabilities(failing))
    try:
        preflight.probe_fetchngs_config(root, capabilities(failing), environment, root)
    except preflight.PreflightError as error:
        assert str(error).startswith("NEXTFLOW_FETCHNGS_CONFIG_PARSE_FAILED:")
    else:
        raise AssertionError("failed Nextflow config probe was accepted")

print("PASS: R5 product-owned Nextflow parser authority, isolation, and spawn probe")
