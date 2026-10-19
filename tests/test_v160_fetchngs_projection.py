#!/usr/bin/env python3
"""Focused v1.6.0 fetchngs 1.13.0 controlled-projection tests."""

from __future__ import annotations

import csv
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import deliver
import runtime_preflight as preflight

FIELDS = ("schema_version", "path", "mode", "bytes", "sha256")


def test_identity_and_provenance():
    assert preflight.FETCHNGS_VERSION == "1.13.0"
    assert preflight.FETCHNGS_COMMIT == "955c892d80927cee633765e6e390f9cc6b7235c9"
    assert deliver.EXPECTED["fetchngs"] == "1.13.0"
    assert deliver.EXPECTED["fetchngs_commit"] == preflight.FETCHNGS_COMMIT
    assert (ROOT / "vendor" / "fetchngs-1.13.0").is_dir()
    assert not (ROOT / "vendor" / "fetchngs-1.12.0").exists()
    provenance = {row["field"]: row["value"] for row in csv.DictReader(
        (ROOT / "config" / "fetchngs_provenance.tsv").open(encoding="utf-8"), delimiter="\t")}
    assert provenance["upstream_release"] == "1.13.0"
    assert provenance["upstream_commit"] == preflight.FETCHNGS_COMMIT
    assert provenance["upstream_tag_commit"] == preflight.FETCHNGS_COMMIT
    assert provenance["upstream_archive_sha256"] == "ac9c22698b5ee8d5085e7213b24d6e9c7cc49f571642d407e421cb457ef633e4"
    assert provenance["license"] == "MIT"
    assert provenance["local_transport_file"].endswith("bin/sra_runinfo_to_ftp.py")
    assert provenance["local_route_guard_file"].endswith("workflows/fetchngs.nf")
    assert provenance["local_csv_escape_file"].endswith("channel_sra_create_csv/main.nf")


def test_inventory_and_projection_hash():
    vendor = ROOT / "vendor" / "fetchngs-1.13.0"
    with (ROOT / "config" / "fetchngs_projection_inventory.tsv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        assert reader.fieldnames == list(FIELDS)
        rows = list(reader)
    actual = []
    for path in sorted(vendor.rglob("*"), key=lambda item: item.relative_to(vendor).as_posix()):
        if not path.is_file() or path.is_symlink():
            continue
        actual.append({"schema_version": "1.1.0", "path": path.relative_to(vendor).as_posix(),
                       "mode": format(path.stat().st_mode & 0o777, "o"), "bytes": str(path.stat().st_size),
                       "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    assert rows == actual
    digest = hashlib.sha256("".join(f"{row['path']}\t{row['mode']}\t{row['sha256']}\n" for row in actual).encode()).hexdigest()
    provenance = {row["field"]: row["value"] for row in csv.DictReader(
        (ROOT / "config" / "fetchngs_provenance.tsv").open(encoding="utf-8"), delimiter="\t")}
    assert provenance["projection_sha256"] == digest
    assert (vendor / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    forbidden = [str(path) for path in vendor.rglob("*")
                 if path.suffix in {".md", ".png", ".svg", ".mmd"} and path.name != "LICENSE"]
    assert forbidden == []


def test_required_local_modifications():
    vendor = ROOT / "vendor" / "fetchngs-1.13.0"
    runinfo_ids = (vendor / "bin" / "sra_ids_to_runinfo.py").read_text(encoding="utf-8")
    assert "import cgi" not in runinfo_ids
    assert "from email.message import Message" in runinfo_ids
    runinfo_ftp = (vendor / "bin" / "sra_runinfo_to_ftp.py").read_text(encoding="utf-8")
    assert "validate_ena_fastq_url" in runinfo_ftp
    assert "ENA_FASTQ_PATH_RE" in runinfo_ftp
    assert 'raw_urls = row["fastq_ftp"].split(";")' in runinfo_ftp
    assert 'split(";")[-2:]' not in runinfo_ftp
    shell_module = (vendor / "modules" / "local" / "sra_fastq_ftp" / "main.nf").read_text(encoding="utf-8")
    assert "shellSingleQuote" in shell_module
    assert "validate_ena_url" in shell_module
    assert '-- "\\$url_1_value"' in shell_module
    workflow = (vendor / "subworkflows" / "local" / "channel_sra_create_csv" / "main.nf").read_text(encoding="utf-8")
    assert workflow.count("""replace('"', '""')""") == 2
    config = (vendor / "nextflow.config").read_text(encoding="utf-8")
    assert "custom_config_version      = 'disabled'" in config
    assert "nf-core/configs" not in config
    ftp_config = (vendor / "modules" / "local" / "sra_fastq_ftp" / "nextflow.config").read_text(encoding="utf-8")
    assert "--server-response" in ftp_config
    route = (vendor / "workflows" / "fetchngs.nf").read_text(encoding="utf-8")
    assert "download_method == 'ftp'" in route
    assert "GEO-002_FTP_ONLY_ROUTE" in route
    assert "download_method == 'sratools'" in route
    assert "download_method == 'aspera'" in route
    assert "fastq-dl" in route  # imported upstream, never selected by the product
    match = re.search(r"nextflowVersion = '!>=([0-9.]+)'", config)
    assert match and tuple(int(part) for part in match.group(1).split(".")) <= (25, 10, 7)


def test_resource_limit_replaces_inert_parameter():
    override = deliver.full_override_config_text()
    assert "resourceLimits = [ memory: '12.GB' ]" in override
    assert "max_memory" not in override.replace("// fetchngs 1.13 removed the upstream max_memory parameter; GEO-002 keeps its", "")
    assert "--max_memory" not in override
    payload_source = pathlib.Path(deliver.__file__).read_text(encoding="utf-8")
    assert '"resource_limit_memory": "12.GB"' in payload_source
    assert '"max_memory": "12.GB"' not in payload_source
    assert "--max_memory" not in payload_source


test_identity_and_provenance()
test_inventory_and_projection_hash()
test_required_local_modifications()
test_resource_limit_replaces_inert_parameter()
print("PASS: v1.6.0 fetchngs 1.13.0 controlled projection")
