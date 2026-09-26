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
from resolve_identity import MetadataClient, MetadataRecordError, build_node_rows, edge_row, retrieve_all_sra_uids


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
headers = {"Retry-After": "0"}
with mock.patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError("https://example.org/metadata", 404, "missing", headers, None)) as request:
    try:
        client.get("https://example.org/metadata")
        raise AssertionError("permanent 404 was not raised")
    except RuntimeError as error:
        assert getattr(error, "status_code", None) == 404 and request.call_count == 1

# Availability remains independent from assay eligibility and approval.
absent = next(case for case in load_cases() if case["name"] == "file_facts_absent")
absent_result = reconcile_identity("GSE1", absent["samples"], absent["experiments"])
assert absent_result["manifest"][0]["assay_eligibility"] == "ELIGIBLE"
assert absent_result["manifest"][0]["availability_state"] == "NOT_AVAILABLE"
assert absent_result["manifest"][0]["approval_state"] == "APPROVED"

# Frozen set bytes are sorted, unique, newline-normalized, and reproducibly hashed.
content = approved_bytes(["SRR2", "SRR1", "SRR2"])
assert content == b"SRR1\nSRR2\n"
assert approved_sha256(["SRR2", "SRR1", "SRR2"]) == hashlib.sha256(content).hexdigest()

# Parent conflicts do not rewrite independently established source-set equality.
two_srx = next(case for case in load_cases() if case["name"] == "srr_two_parents")
two_srx_result = reconcile_identity("GSE1", two_srx["samples"], two_srx["experiments"])
assert all(row["sra_ena_srr_equality"] == "EQUAL" for row in two_srx_result["manifest"])
assert all(row["identity_state"] == "CONFLICT" and row["approval_state"] == "WITHHELD" for row in two_srx_result["manifest"])
assert all("SRR_MULTIPLE_SRX_PARENTS" in row["reason_codes"] for row in two_srx_result["manifest"])

two_gsm = next(case for case in load_cases() if case["name"] == "srx_two_gsm_parents")
two_gsm_result = reconcile_identity("GSE1", two_gsm["samples"], two_gsm["experiments"])
assert all(row["gsm_srx_equality"] == "EQUAL" and row["sra_ena_srr_equality"] == "EQUAL" for row in two_gsm_result["manifest"])
assert all(row["identity_state"] == "CONFLICT" and row["approval_state"] == "WITHHELD" for row in two_gsm_result["manifest"])
assert all("SRX_MULTIPLE_GSM_PARENTS" in row["reason_codes"] for row in two_gsm_result["manifest"])

# Node provenance is derived from evidence-bearing edges, and every non-confirmed
# node carries an explanatory reason code.
mismatch = next(case for case in load_cases() if case["name"] == "sra_ena_mismatch")
mismatch_result = reconcile_identity("GSE1", mismatch["samples"], mismatch["experiments"])
edges = [
    edge_row("GSE", "GSE1", "HAS_SAMPLE", "GSM", "GSM1", "GEO", "source.geo", "roster", 1, "SUPPORTED"),
    edge_row("GSM", "GSM1", "HAS_EXPERIMENT", "SRX", "SRX1", "GEO", "source.geo", "relation", 1, "SUPPORTED"),
    edge_row("GSM", "GSM1", "HAS_EXPERIMENT", "SRX", "SRX1", "NCBI_SRA", "source.xml", "experiment", 1, "SUPPORTED"),
    edge_row("SRX", "SRX1", "HAS_RUN", "SRR", "SRR1", "NCBI_SRA", "source.xml", "run", 1, "SUPPORTED"),
    edge_row("SRX", "SRX1", "HAS_RUN", "SRR", "SRR2", "ENA", "source.tsv", "row", 1, "SUPPORTED"),
]
nodes = build_node_rows("GSE1", mismatch_result, edges)
by_accession = {row["accession"]: row for row in nodes}
assert by_accession["SRR1"]["supporting_source"] == "NCBI_SRA"
assert by_accession["SRR2"]["supporting_source"] == "ENA"
assert all(row["identity_state"] == "CONFIRMED" for row in mismatch_result["manifest"])
assert all("SOURCE_ASYMMETRY" in row["reason_codes"] for row in mismatch_result["manifest"])
assert all(row["reason_code"] for row in nodes if row["resolution_state"] in {"CONFLICT", "MISSING"})
assert all(row["reason_codes"] for row in mismatch_result["manifest"] if row["identity_state"] in {"CONFLICT", "MISSING"})

# ESearch pagination validates count and retrieves every unique UID in page order.
def esearch_payload(count, retstart, retmax, ids):
    return json.dumps({"esearchresult": {"count": str(count), "retstart": str(retstart), "retmax": str(retmax), "idlist": ids}}).encode()

class PageClient:
    def __init__(self, payloads): self.payloads = payloads
    def get(self, url):
        start = int(__import__("urllib.parse").parse.parse_qs(__import__("urllib.parse").parse.urlparse(url).query)["retstart"][0])
        return self.payloads[start], 200

query, ids, pages = retrieve_all_sra_uids(PageClient({0: esearch_payload(1, 0, 1, ["11"])}), "GSM1")
assert ids == ["11"] and len(pages) == 1 and query == "GSM1[All Fields]"

query, ids, pages = retrieve_all_sra_uids(PageClient({
    0: esearch_payload(5, 0, 2, ["11", "12"]),
    2: esearch_payload(5, 2, 2, ["13", "14"]),
    4: esearch_payload(5, 4, 1, ["15"]),
}), "GSM1", page_size=2)
assert ids == ["11", "12", "13", "14", "15"] and [page["number"] for page in pages] == [1, 2, 3]

for broken_pages in (
    {0: esearch_payload(3, 0, 2, ["11", "12"]), 2: esearch_payload(3, 2, 0, [])},
    {0: esearch_payload(3, 0, 2, ["11", "12"]), 2: esearch_payload(3, 2, 1, ["12"])},
):
    try:
        retrieve_all_sra_uids(PageClient(broken_pages), "GSM1", page_size=2)
        raise AssertionError("incomplete or duplicate ESearch pagination was accepted")
    except MetadataRecordError as error:
        assert error.observation_kind == "INVALID_RESPONSE"
        assert len(error.response_pages) == 2
        assert error.response_pages[1]["data"] == broken_pages[2]

print("PASS: identity-resolution offline contracts, audit semantics, and ESearch pagination")
