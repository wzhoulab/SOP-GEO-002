#!/usr/bin/env python3
"""v1.1 host-capability and route-boundary smoke tests."""

from __future__ import annotations

import os
import csv
import pathlib
import re
import sys
import tempfile
import types
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import runtime_preflight as preflight
from deliver import load_dependency_expectations, load_dependency_records

assert preflight.require_supported_python(version="3.11.0", python_executable=pathlib.Path("/test/python3")) == (3, 11, 0)
assert preflight.require_supported_python(version="3.14.4", python_executable=pathlib.Path("/test/python3")) == (3, 14, 4)
try:
    preflight.require_supported_python(version="3.10.13", python_executable=pathlib.Path("/actual/python3"))
except preflight.PreflightError as error:
    assert str(error) == "SOP-GEO-002: Python >= 3.11 is required; found Python 3.10.13 at /actual/python3."
else:
    raise AssertionError("Python 3.10 was accepted")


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
assert "Date" not in preflight.CAPABILITIES
assert "Date" not in preflight.REQUIRED_CAPABILITIES
assert "date +" not in (ROOT / "python/runtime_preflight.py").read_text()
assert "GNU-wget" in preflight.REQUIRED_CAPABILITIES
assert "Java" in preflight.REQUIRED_CAPABILITIES
assert 'shutil.which("md5sum") or shutil.which("md5")' not in (ROOT / "python/runtime_preflight.py").read_text()
assert "cgi" not in (ROOT / "python/runtime_preflight.py").read_text()

dependency_rows = load_dependency_records(ROOT)
assert list(csv.DictReader((ROOT / "config/product_dependencies.tsv").open(encoding="utf-8"), delimiter="\t").fieldnames) == [
    "component", "command", "min_version", "notes"
]
dependency_by_component = {row["component"]: row for row in dependency_rows}
assert set(dependency_by_component) == {"R", "Python", "Java", "Nextflow", "GNU-wget", "MD5"}
assert all(row["command"] for row in dependency_rows)
assert dependency_by_component["Python"]["min_version"] == "3.11"
assert "time.time_ns() // 1_000_000" in dependency_by_component["Python"]["notes"]
assert "date +%s%3N" in dependency_by_component["Nextflow"]["notes"]
installation_runtime = (ROOT / "docs/installation_and_runtime.md").read_text()
assert "date +%s%3N" in installation_runtime
assert "GNU `date` and coreutils are not required" not in installation_runtime
assert dependency_by_component["R"]["min_version"] == "4.1"
assert dependency_by_component["Java"]["min_version"] == "17"
assert dependency_by_component["Nextflow"]["min_version"] == "25.10.7"
assert dependency_by_component["GNU-wget"]["min_version"] == "1.20.1"
assert dependency_by_component["MD5"]["min_version"] == ""
assert dependency_by_component["MD5"]["command"] == "md5sum"
assert "md5sum -c" in dependency_by_component["MD5"]["notes"]
assert load_dependency_expectations(ROOT) == {
    "fetchngs": "1.12.0",
    "fetchngs_commit": "8ec2d934f9301c818d961b1e4fdf7fc79610bdc5",
    "profile": "host",
    "download_method": "ftp",
}

with tempfile.TemporaryDirectory(prefix="sop-geo-002-md5sum-") as temporary:
    md5sum = preflight.shutil.which("md5sum")
    if md5sum:
        code, evidence = preflight._probe_md5sum(pathlib.Path(md5sum), pathlib.Path(temporary), os.environ.copy())
        assert code == 0 and "OK" in evidence

# Execute the actual fetchngs helper Response.text() implementation through
# its real source file, including declared, default, explicit, and failure
# decoding paths.  This is not an import-only probe.
helper_path = ROOT / "vendor/fetchngs-1.12.0/bin/sra_ids_to_runinfo.py"
helper = types.ModuleType("stage1_fetchngs_helper")
helper.__file__ = str(helper_path)
exec(compile(helper_path.read_text(encoding="utf-8"), str(helper_path), "exec"), helper.__dict__)

class FakeResponse:
    status = 200
    reason = "OK"
    def __init__(self, body, content_type=None):
        self.body = body
        self.content_type = content_type
    def read(self):
        return self.body
    def getheader(self, name, default=""):
        return self.content_type if name == "Content-Type" and self.content_type is not None else default

assert helper.Response(response=FakeResponse("café".encode("utf-8"))).text() == "café"
assert helper.Response(response=FakeResponse("é".encode("latin-1"), 'text/plain; CHARSET="latin-1"')).text() == "é"
assert helper.Response(response=FakeResponse("é".encode("latin-1"), "text/plain; charset=latin-1")).text("latin-1") == "é"
assert helper.Response(response=FakeResponse(b"plain", "text/plain")).text() == "plain"
for content_type in ('text/plain; charset=""', "text/plain; charset=not-a-codec"):
    try:
        helper.Response(response=FakeResponse(b"x", content_type)).text()
    except LookupError:
        pass
    else:
        raise AssertionError("invalid declared charset was silently accepted")
try:
    helper.Response(response=FakeResponse(b"\xff", "text/plain; charset=utf-8")).text()
except UnicodeDecodeError:
    pass
else:
    raise AssertionError("body decoding failure was silently accepted")
assert "import cgi" not in helper_path.read_text()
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

print("v1.2 capability, checklist, and route smoke: PASS")
