#!/usr/bin/env python3

import copy
import hashlib
import json
import pathlib
import sys
import urllib.error
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from identity_core import approved_bytes, approved_sha256, reconcile_identity
from resolve_identity import MetadataClient


def load_cases():
    with (ROOT / "tests" / "fixtures" / "identity_cases.json").open(encoding="utf-8") as handle:
        return json.load(handle)


for case in load_cases():
    result = reconcile_identity("GSE1", case["samples"], case["experiments"])
    assert result["approved_srrs"] == case["approved"], case["name"]
    assert result["top_level_result"] == case["top"], case["name"]

# Duplicate evidence may be retained by callers, but duplicate identities remain one node/set member.
duplicate = load_cases()[0]
duplicate["samples"][0]["geo_srx"] = ["SRX1", "SRX1"]
duplicate["samples"][0]["sra_srx"] = ["SRX1", "SRX1"]
duplicate["experiments"]["SRX1"]["sra_srr"] = ["SRR1", "SRR1"]
duplicate["experiments"]["SRX1"]["ena_srr"] = ["SRR1", "SRR1"]
assert reconcile_identity("GSE1", duplicate["samples"], duplicate["experiments"])["approved_srrs"] == ["SRR1"]

# A successful empty identity set is MISSING.
missing = reconcile_identity("GSE1", [{"gsm":"GSM1","eligibility":"ELIGIBLE","geo_srx":[],"sra_srx":[]}], {})
assert missing["gsm_results"]["GSM1"]["state"] == "MISSING"

# The production HTTP client distinguishes a successful empty body from retry exhaustion.
class EmptyResponse:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return b""

client = MetadataClient(timeout=1, attempts=2, ncbi_interval=0)
with mock.patch("urllib.request.urlopen", return_value=EmptyResponse()):
    assert client.get("https://example.org/metadata") == (b"", 200)
with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")), mock.patch("time.sleep"):
    try:
        client.get("https://example.org/metadata")
        raise AssertionError("network failure was not raised")
    except RuntimeError as error:
        assert "transient request failure" in str(error)

# Availability remains independent from assay eligibility and approval.
absent = next(case for case in load_cases() if case["name"] == "file_facts_absent")
absent_result = reconcile_identity("GSE1", absent["samples"], absent["experiments"])
assert absent_result["manifest"][0]["assay_eligibility"] == "ELIGIBLE"
assert absent_result["manifest"][0]["availability_state"] == "FILE_FACTS_ABSENT"
assert absent_result["manifest"][0]["approval_state"] == "APPROVED"

# Frozen set bytes are sorted, unique, newline-normalized, and reproducibly hashed.
content = approved_bytes(["SRR2", "SRR1", "SRR2"])
assert content == b"SRR1\nSRR2\n"
assert approved_sha256(["SRR2", "SRR1", "SRR2"]) == hashlib.sha256(content).hexdigest()

print("PASS: 15 identity-resolution offline contracts")
