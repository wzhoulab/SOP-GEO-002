#!/usr/bin/env python3

import csv
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from identity_core import reconcile_identity
from resolve_identity import write_outputs
from run_summary import read_tsv, write_run_summary


def sample(gsm, state, number):
    return {"gsm": gsm, "eligibility": state, "geo_srx": [f"SRX{number}"], "sra_srx": [f"SRX{number}"]}


def experiment(number, layout="SINGLE", strategy="RNA-Seq"):
    fact = {"source_system": "ENA", "library_strategy": strategy, "library_source": "TRANSCRIPTOMIC",
            "library_selection": "cDNA", "instrument_model": "Illumina HiSeq 2000", "library_layout": layout}
    if strategy == "RNA-Seq":
        # The Stage A authority needs independent positive bulk/process proof as
        # well as the structured library fields; a bare RNA-Seq enum is not enough.
        fact.update(title="bulk RNA-seq",
                    library_prep="Cells were harvested and total RNA was extracted. Poly(A) RNA was purified and cDNA libraries were constructed.")
    return {
        "sra_srr": [f"SRR{number}"], "ena_srr": [f"SRR{number}"],
        "availability": {f"SRR{number}": "AVAILABLE"},
        "layouts": {f"SRR{number}": layout},
        "technical_facts": [fact],
    }


def write_tsv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sample_rows(specification):
    return [{
        "schema_version": "0.3.0-dev", "gse_accession": "GSE1", "gsm_accession": gsm,
        "eligibility_state": state, "eligibility_reason_code": code, "eligibility_explanation": explanation,
    } for gsm, state, code, explanation in specification]


# TEST A and TEST E: all eligible GSMs freeze, and SINGLE/PAIRED are carried
# independently of assay eligibility, including a mixed-layout roster.
all_eligible_samples = [sample("GSM1", "ELIGIBLE", 1), sample("GSM2", "ELIGIBLE", 2)]
all_eligible = reconcile_identity("GSE1", all_eligible_samples, {"SRX1": experiment(1, "SINGLE"), "SRX2": experiment(2, "PAIRED")})
assert all_eligible["top_level_result"] == "SUCCESS"
assert all_eligible["approved_population_frozen"] is True
assert all_eligible["approved_srrs"] == ["SRR1", "SRR2"]
assert {row["library_layout"] for row in all_eligible["manifest"]} == {"SINGLE", "PAIRED"}
assert all(row["assay_eligibility"] == "ELIGIBLE" and row["scope_disposition"] == "IN_SCOPE" for row in all_eligible["manifest"])

# TEST B: an explicit scientific exclusion stays auditable and does not prevent
# the eligible population from freezing; the excluded run is never approved.
# A non-target assay is OUT_OF_SCOPE under the current authority, and an
# out-of-scope sibling is excluded without entering approval.
mixed = reconcile_identity(
    "GSE1",
    [sample("GSM1", "ELIGIBLE", 1), sample("GSM2", "NOT_ELIGIBLE", 2)],
    {"SRX1": experiment(1), "SRX2": experiment(2, strategy="ChIP-Seq")},
)
assert mixed["top_level_result"] == "SUCCESS" and mixed["approved_srrs"] == ["SRR1"]
excluded = next(row for row in mixed["manifest"] if row["gsm_accession"] == "GSM2")
assert excluded["approval_state"] == "EXCLUDED" and excluded["scope_disposition"] == "OUT_OF_SCOPE"
assert "ALL_OBSERVED_SRX_OUT_OF_SCOPE" in excluded["reason_codes"]

# TEST C: one unresolved GSM is retained, but an explicit eligible GSM subset
# can freeze without silently selecting the unresolved sibling.
review = reconcile_identity(
    "GSE1",
    [sample("GSM1", "ELIGIBLE", 1), sample("GSM2", "REVIEW_REQUIRED", 2)],
    {"SRX1": experiment(1), "SRX2": {"sra_srr": ["SRR2"], "ena_srr": ["SRR2"], "technical_facts": [{"library_strategy": "RNA-Seq", "library_source": "TRANSCRIPTOMIC"}]}},
    selected_gsms=["GSM1"], selection_mode="SUBSET",
)
assert review["top_level_result"] == "SUCCESS"
assert review["approved_population_frozen"] is True and review["approved_srrs"] == ["SRR1"]
assert all(row["approval_state"] != "APPROVED" for row in review["manifest"] if row["gsm_accession"] == "GSM2")

# TEST D: zero eligible is a scientific/product review stop, not FAILURE.
# Both GSMs are genuinely out of the supported assay scope.
outside = reconcile_identity(
    "GSE1",
    [sample("GSM1", "NOT_ELIGIBLE", 1), sample("GSM2", "NOT_ELIGIBLE", 2)],
    {"SRX1": experiment(1, strategy="ChIP-Seq"), "SRX2": experiment(2, strategy="ChIP-Seq")},
)
assert outside["top_level_result"] == "STOPPED_FOR_REVIEW"
assert outside["approved_srrs"] == []
assert "NO_SELECTED_GSM" in outside["reason_codes"]


with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary)

    # The unresolved identity result persists audit/state facts but does not
    # emit approved-set artifacts, so reads cannot be authorized from it.
    review_root = base / "review-identity"
    review_root.mkdir()
    review_samples = sample_rows([
        ("GSM1", "ELIGIBLE", "TARGET_ASSAY_CONFIRMED", "All target dimensions are supported."),
        ("GSM2", "REVIEW_REQUIRED", "ELIGIBILITY_EVIDENCE_INCOMPLETE", "Short-read evidence is missing."),
    ])
    write_tsv(review_root / "sample_metadata.tsv", list(review_samples[0]), review_samples)
    review_stop = reconcile_identity(
        "GSE1", [sample("GSM1", "ELIGIBLE", 1), sample("GSM2", "REVIEW_REQUIRED", 2)],
        {"SRX1": experiment(1), "SRX2": experiment(2)}, selected_gsms=[], selection_mode="NONE")
    write_outputs(review_root, "GSE1", review_samples, review_stop, [], [], "2026-01-01 UTC")
    review_identity_summary = read_tsv(review_root / "identity_summary.tsv")[0]
    assert review_identity_summary["top_level_result"] == "STOPPED_FOR_REVIEW"
    assert review_identity_summary["approved_population_frozen"] == "FALSE"
    assert not (review_root / "approved_srrs.txt").exists() and not (review_root / "approved_srrs.sha256").exists()
    write_run_summary(review_root)
    assert read_tsv(review_root / "run_summary.tsv")[0]["final_data_ready"] == "NO"

    # TEST F, metadata-stage result: summary projects exact machine counts,
    # approved identity, layout, and explicit exclusion without claiming delivery.
    metadata = base / "metadata"
    metadata.mkdir()
    samples = sample_rows([
        ("GSM1", "ELIGIBLE", "TARGET_ASSAY_CONFIRMED", "All target dimensions are supported."),
        ("GSM2", "NOT_ELIGIBLE", "OUTSIDE_SUPPORTED_ASSAY_SCOPE", "Small-RNA-specific assay evidence."),
    ])
    write_tsv(metadata / "sample_metadata.tsv", list(samples[0]), samples)
    identity_fields = ["schema_version", "gse_accession", "retrieval_utc", "gsm_count", "eligible_count", "excluded_count", "review_count", "approved_srr_count", "layout_summary", "expected_fastq_count", "top_level_result", "reason_codes"]
    write_tsv(metadata / "identity_summary.tsv", identity_fields, [{
        "schema_version": "0.3.0-dev", "gse_accession": "GSE1", "retrieval_utc": "2026-01-01 UTC",
        "gsm_count": 2, "eligible_count": 1, "excluded_count": 1, "review_count": 0,
        "approved_srr_count": 1, "layout_summary": "SINGLE=1", "expected_fastq_count": 1,
        "top_level_result": "SUCCESS", "reason_codes": "",
    }])
    manifest_fields = ["gse_accession", "gsm_accession", "srx_accession", "srr_accession", "assay_eligibility", "scope_disposition", "library_layout", "approval_state", "reason_codes"]
    write_tsv(metadata / "accession_manifest.tsv", manifest_fields, mixed["manifest"])
    write_run_summary(metadata)
    summary = read_tsv(metadata / "run_summary.tsv")[0]
    assert summary["run_mode"] == "METADATA_ONLY" and summary["final_data_ready"] == "NO"
    assert summary["authorization_state"] == "NOT_AUTHORIZED" and summary["download_authorized"] == "FALSE"
    assert summary["approved_gsm_count"] == summary["approved_srx_count"] == summary["approved_srr_count"] == "1"
    assert summary["layout_summary"] == "SINGLE=1" and summary["expected_fastq_count"] == "1"
    assert summary["partial_delivery_state"] == "NOT_APPLICABLE"
    readme = (metadata / "README.md").read_text()
    assert "GSM2: NOT_ELIGIBLE (OUTSIDE_SUPPORTED_ASSAY_SCOPE)" in readme
    assert "is not a partial delivery" in readme and "Final data ready: NO" in readme

    # TEST F, stopped result: unresolved object and primary reason come directly
    # from discovery facts; no approved or formal result is invented.
    stopped = base / "stopped"
    stopped.mkdir()
    stopped_samples = sample_rows([
        ("GSM1", "ELIGIBLE", "TARGET_ASSAY_CONFIRMED", "All target dimensions are supported."),
        ("GSM2", "REVIEW_REQUIRED", "ELIGIBILITY_EVIDENCE_INCOMPLETE", "Short-read evidence is missing."),
    ])
    write_tsv(stopped / "sample_metadata.tsv", list(stopped_samples[0]), stopped_samples)
    discovery_fields = ["schema_version", "gse_accession", "retrieval_utc", "final_roster_count", "eligible_count", "not_eligible_count", "review_required_count", "run_result", "reason_codes"]
    write_tsv(stopped / "discovery_summary.tsv", discovery_fields, [{
        "schema_version": "0.3.0-dev", "gse_accession": "GSE1", "retrieval_utc": "2026-01-02 UTC",
        "final_roster_count": 2, "eligible_count": 1, "not_eligible_count": 0, "review_required_count": 1,
        "run_result": "STOPPED_FOR_REVIEW", "reason_codes": "ELIGIBILITY_REVIEW_REQUIRED",
    }])
    write_run_summary(stopped)
    stopped_summary = read_tsv(stopped / "run_summary.tsv")[0]
    assert stopped_summary["top_level_result"] == "STOPPED_FOR_REVIEW"
    assert stopped_summary["primary_reason_code"] == "ELIGIBILITY_REVIEW_REQUIRED"
    assert stopped_summary["affected_objects"] == "GSM2" and stopped_summary["final_data_ready"] == "NO"
    assert stopped_summary["formal_project_published"] == "NO"

    # TEST F, complete SINGLE-end success: final readiness is allowed only when
    # controller delivery, integrity, reconciliation, and publication agree.
    delivery = base / "formal"
    delivery_manifest = delivery / "09_manifest"
    workflow_fields = ["schema_version", "gse_accession", "run_identifier", "identity_state", "authorization_state", "download_authorized", "download_state", "reconciliation_state", "publication_state", "approved_srr_count", "expected_file_count", "delivered_srr_count", "delivered_file_count", "top_level_result", "reason_codes"]
    write_tsv(delivery_manifest / "workflow_manifest.tsv", workflow_fields, [{
        "schema_version": "0.3.0-dev", "gse_accession": "GSE1", "run_identifier": "run-success",
        "identity_state": "SUCCESS", "authorization_state": "SUCCESS", "download_authorized": "TRUE", "download_state": "SUCCESS", "reconciliation_state": "SUCCESS", "publication_state": "SUCCESS",
        "approved_srr_count": 1, "expected_file_count": 1, "delivered_srr_count": 1, "delivered_file_count": 1,
        "top_level_result": "SUCCESS", "reason_codes": "",
    }])
    delivery_row = dict(mixed["manifest"][0], checksum_verification_state="PASS", delivery_reason_codes="")
    write_tsv(delivery_manifest / "accession_manifest.tsv", list(delivery_row), [delivery_row])
    write_run_summary(delivery, metadata)
    delivery_summary = read_tsv(delivery_manifest / "run_summary.tsv")[0]
    assert delivery_summary["final_data_ready"] == delivery_summary["formal_project_published"] == "YES"
    assert delivery_summary["file_integrity_state"] == "PASS"
    assert delivery_summary["authorization_state"] == "SUCCESS" and delivery_summary["download_authorized"] == "TRUE"
    assert delivery_summary["delivered_srr_count"] == delivery_summary["approved_srr_count"] == "1"

    # A false-green SUCCESS with incomplete delivery is rejected rather than
    # narrated into an alternative conclusion.
    broken = read_tsv(delivery_manifest / "workflow_manifest.tsv")[0]
    broken["delivered_file_count"] = "0"
    write_tsv(delivery_manifest / "workflow_manifest.tsv", workflow_fields, [broken])
    try:
        write_run_summary(delivery, metadata)
        raise AssertionError("incomplete delivery was summarized as SUCCESS")
    except ValueError as error:
        assert "delivery SUCCESS disagrees" in str(error)

print("PASS: R1 scientific aggregation, layout independence, and deterministic Run Summary contracts")
