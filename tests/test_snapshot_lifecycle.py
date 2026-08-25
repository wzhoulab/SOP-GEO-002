#!/usr/bin/env python3
"""Focused offline coverage for the v0.5 snapshot lifecycle seam."""

from __future__ import annotations

import csv
import gzip
import hashlib
import pathlib
import shutil
import tempfile
from unittest import mock

from delivery_core import EXPECTED_ARTIFACT_FIELDS, RECONCILIATION_FIELDS, reconcile_files, write_expected_artifacts
from run_topology import delivery_completeness_rows
from snapshot_lifecycle import (
    SNAPSHOT_COMPARISON_FIELDS,
    SNAPSHOT_IDENTITY_FIELDS,
    accepted_payload_digest,
    classify_candidate,
    compare_scope,
    current_scope,
    identity_scope_digest,
    material_scope_digest,
    select_prior_head,
    selected_gsm_set_digest,
    snapshot_identity_row,
    write_snapshot_comparison,
    write_snapshot_identity,
)


ROOT = pathlib.Path(__file__).resolve().parents[1]


def write_tsv(path, fields, rows):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def approved_hash(srrs):
    data = ("".join(f"{srr}\n" for srr in sorted(srrs))).encode("ascii")
    return data, hashlib.sha256(data).hexdigest()


def expected_row(srr, basename=None, role="SINGLE", layout="SINGLE", size=4):
    basename = basename or f"SRX1_{srr}.fastq.gz"
    return {
        "schema_version": "0.3.0-dev", "gse_accession": "GSE1", "gsm_accession": "GSM1",
        "srx_accession": "SRX1", "srr_accession": srr,
        "artifact_id": f"{srr}|{role}|{basename}", "library_layout": layout,
        "artifact_role": role, "acquisition_route": "DIRECT_FASTQ_FTP",
        "source_url": f"ftp://archive/{basename}", "source_basename": basename,
        "expected_local_basename": basename, "source_md5": "d41d8cd98f00b204e9800998ecf8427e",
        "expected_bytes": str(size), "fetchngs_remote_path": f"ftp://archive/{basename}",
        "fetchngs_remote_basename": basename, "fetchngs_local_basename": basename,
        "source_comparison_state": "MATCH", "expectation_disposition": "EXPECTED",
        "reason_codes": "", "evidence_reference": "fixture", "freeze_utc": "2026-01-01T00:00:00Z",
    }


def make_identity(root, srrs, gse="GSE1", gsm="GSM1", srx="SRX1", include_selection=True):
    root = pathlib.Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if include_selection:
        write_tsv(root / "gsm_selection.tsv",
                  ["schema_version", "gse_accession", "gsm_accession", "selection_mode", "selection_utc"],
                  [{"schema_version": "0.3.0-dev", "gse_accession": gse, "gsm_accession": gsm,
                    "selection_mode": "SUBSET", "selection_utc": "2026-01-01T00:00:00Z"}])
    data, digest = approved_hash(srrs)
    (root / "approved_srrs.txt").write_bytes(data)
    (root / "approved_srrs.sha256").write_text(f"{digest}  approved_srrs.txt\n", encoding="ascii")
    manifest = []
    for srr in sorted(srrs):
        manifest.append({"gse_accession": gse, "gsm_accession": gsm, "srx_accession": srx,
                         "srr_accession": srr, "scope_disposition": "IN_SCOPE",
                         "assay_eligibility": "ELIGIBLE", "approval_state": "APPROVED", "identity_state": "CONFIRMED",
                         "selection_state": "SELECTED", "library_layout": "SINGLE"})
    write_tsv(root / "accession_manifest.tsv", list(manifest[0]), manifest)
    write_tsv(root / "identity_nodes.tsv",
              ["object_type", "accession", "scope_disposition"],
              [{"object_type": "GSM", "accession": gsm, "scope_disposition": ""},
               {"object_type": "SRX", "accession": srx, "scope_disposition": "IN_SCOPE"}])
    edges = [{"source_object_type": "GSE", "source_accession": gse,
              "target_object_type": "GSM", "target_accession": gsm,
              "assertion_state": "SUPPORTED", "relation": "CONTAINS"},
             {"source_object_type": "GSM", "source_accession": gsm,
              "target_object_type": "SRX", "target_accession": srx,
              "assertion_state": "SUPPORTED", "relation": "USES"}]
    edges.extend({"source_object_type": "SRX", "source_accession": srx,
                  "target_object_type": "SRR", "target_accession": srr,
                  "assertion_state": "SUPPORTED", "relation": "RUN"} for srr in sorted(srrs))
    write_tsv(root / "identity_edges.tsv", list(edges[0]), edges)
    write_tsv(root / "identity_summary.tsv",
              ["schema_version", "gse_accession", "top_level_result", "gsm_count", "eligible_count",
               "excluded_count", "review_count", "final_eligible_gsm_count", "selected_gsm_count",
               "selected_srx_count", "selected_srr_count", "approved_gsm_count", "approved_srx_count",
               "approved_srr_count", "approved_set_sha256", "selection_mode", "selection_utc"],
              [{"schema_version": "0.3.0-dev", "gse_accession": gse, "top_level_result": "SUCCESS",
                "gsm_count": "1", "eligible_count": "1", "excluded_count": "0", "review_count": "0",
                "final_eligible_gsm_count": "1", "selected_gsm_count": "1", "selected_srx_count": "1",
                "selected_srr_count": str(len(srrs)), "approved_gsm_count": "1", "approved_srx_count": "1",
                "approved_srr_count": str(len(srrs)), "approved_set_sha256": digest, "selection_mode": "SUBSET",
                "selection_utc": "2026-01-01T00:00:00Z"}])
    write_tsv(root / "sample_metadata.tsv",
              ["schema_version", "gse_accession", "gsm_accession", "eligibility_state",
               "eligibility_reason_code", "eligibility_explanation"],
              [{"schema_version": "0.3.0-dev", "gse_accession": gse, "gsm_accession": gsm,
                "eligibility_state": "ELIGIBLE", "eligibility_reason_code": "TARGET_ASSAY_CONFIRMED",
                "eligibility_explanation": "fixture"}])
    return manifest


def make_native_prior(root, identity, expected_rows):
    root = pathlib.Path(root)
    shutil.copytree(identity, root / "01_metadata")
    manifest_dir = root / "09_manifest"
    manifest_dir.mkdir(parents=True)
    manifest = current_scope("GSE1", root / "01_metadata", manifest_dir)
    write_expected_artifacts(manifest_dir, expected_rows)
    comparison_rows, _ = compare_scope(manifest, None, "comparison-root", "observation-root", "2026-01-01T00:00:00Z")
    write_snapshot_comparison(manifest_dir / "snapshot_comparison.tsv", comparison_rows)
    write_tsv(manifest_dir / "workflow_manifest.tsv",
              ["top_level_result", "publication_state"],
              [{"top_level_result": "SUCCESS", "publication_state": "SUCCESS"}])
    write_tsv(manifest_dir / "delivery_completeness.tsv",
              ["entity_level", "entity_accession", "completeness"],
              [{"entity_level": "GSE", "entity_accession": "GSE1", "completeness": "COMPLETE"}])
    snapshot = snapshot_identity_row(
        manifest, "snapshot-root", "2026-01-01T00:00:00Z", "2026-01-01T00:01:00Z",
        formal_location=str(root),
    )
    write_snapshot_identity(manifest_dir / "snapshot_identity.tsv", snapshot)
    return snapshot


def test_canonical_digests_ignore_order_paths_and_timestamps():
    selected_a = selected_gsm_set_digest("GSE1", ["GSM2", "GSM1", "GSM1"])
    selected_b = selected_gsm_set_digest("GSE1", ["GSM1", "GSM2"])
    assert selected_a == selected_b
    assert material_scope_digest("a", "b", "c", "d") == material_scope_digest("a", "b", "c", "d")
    payload = [{"object_role": "EXPECTED_OBJECT", "state": "DELIVERED", "artifact_id": "A",
                "srr": "SRR1", "artifact_role": "SINGLE", "expected_bytes": "4",
                "actual_bytes": "4", "remote_md5": "m", "local_md5": "m", "local_sha256": "s",
                "path": "/one/path"}]
    relocated = [dict(payload[0], path="/another/path")]
    assert accepted_payload_digest(payload) == accepted_payload_digest(relocated)
    assert accepted_payload_digest([dict(payload[0], local_sha256="changed")]) != accepted_payload_digest(payload)
    assert material_scope_digest("a", "b", "c", "d") != material_scope_digest("a", "b", "changed", "d")


def test_expected_reconciliation_drives_complete_and_negative_states():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        identity = root / "identity"
        manifest = make_identity(identity, ["SRR1"])
        expected = expected_row("SRR1", size=4)
        metadata = root / "metadata"
        expected_hash = write_expected_artifacts(metadata, [expected])
        fastq = root / "fastq"
        fastq.mkdir()
        # Generate a valid deterministic gzip object whose expected facts are
        # taken from the resulting physical file rather than an expected-row state.
        with (fastq / expected["expected_local_basename"]).open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
                handle.write(b"x")
        path = fastq / expected["expected_local_basename"]
        data = path.read_bytes()
        expected["expected_bytes"] = str(len(data))
        expected["source_md5"] = hashlib.md5(data).hexdigest()
        expected_hash = write_expected_artifacts(metadata, [expected])
        fact = {"srr": "SRR1", "basename": path.name, "remote_md5": expected["source_md5"],
                "expected_bytes": len(data), "library_layout": "SINGLE", "mate": "SINGLE",
                "url": expected["source_url"], "remote_path": expected["source_url"],
                "remote_basename": path.name, "local_basename": path.name}
        rows, delivered, state = reconcile_files(["SRR1"], [fact], fastq)
        assert delivered == ["SRR1"] and state == "SUCCESS"
        complete = delivery_completeness_rows("GSE1", manifest, [expected], rows, ["GSM1"], expected_hash, True, ["SRR1"])
        assert {row["entity_level"]: row["completeness"] for row in complete} == {"GSE": "COMPLETE", "GSM": "COMPLETE", "SRX": "COMPLETE", "SRR": "COMPLETE"}
        missing_rows, _, _ = reconcile_files(["SRR1"], [fact], root / "empty")
        incomplete = delivery_completeness_rows("GSE1", manifest, [expected], missing_rows, ["GSM1"], expected_hash, True, [])
        assert next(row for row in incomplete if row["entity_level"] == "GSE")["completeness"] == "NONE"


def test_prior_discovery_lineage_and_materiality():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        identity = root / "identity"
        make_identity(identity, ["SRR1"])
        expected_one = expected_row("SRR1")
        prior_root = root / "formal" / "GSE1-accepted"
        make_native_prior(prior_root, identity, [expected_one])
        write_expected_artifacts(root / "metadata", [expected_one])
        prior = classify_candidate(prior_root, "GSE1")
        assert prior["classification"] == "ACCEPTED_FORMAL"
        assert prior["provenance_status"] == "V05_NATIVE"
        head, reason = select_prior_head([prior], "GSE1")
        assert reason == "" and head["snapshot_id"] == "snapshot-root"
        unchanged = current_scope("GSE1", identity, root / "metadata")
        rows, decision = compare_scope(unchanged, head, "comparison-1", "observation-1", "2026-01-01T00:00:00Z")
        assert decision["action"] == "REUSED_EXISTING" and decision["change_class"] == "UNCHANGED"
        assert {row["dimension"] for row in rows} >= {"POPULATION", "APPROVED_SRR_SCOPE", "EXPECTED_ARTIFACT_SCOPE"}

        additive_identity = root / "identity-additive"
        make_identity(additive_identity, ["SRR1", "SRR2"])
        metadata = root / "metadata-additive"
        write_expected_artifacts(metadata, [expected_one, expected_row("SRR2")])
        additive = current_scope("GSE1", additive_identity, metadata)
        rows, decision = compare_scope(additive, head, "comparison-2", "observation-2", "2026-01-01T00:00:00Z")
        assert decision["action"] == "ADDITIVE_ACQUISITION"
        assert decision["change_class"] == "ADDITIVE" and decision["pure_additive"]
        assert any(row["reason_code"] == "IN_SCOPE_SRR_ADDED" for row in rows)

        observation = root / "observation"
        (observation / "09_manifest").mkdir(parents=True)
        write_tsv(observation / "09_manifest/snapshot_comparison.tsv", SNAPSHOT_COMPARISON_FIELDS, [])
        assert classify_candidate(observation, "GSE1")["classification"] == "OBSERVATION_ONLY"
        unfinished = root / ".GSE1.candidate.pending"
        (unfinished / "00_source").mkdir(parents=True)
        assert classify_candidate(unfinished, "GSE1")["classification"] == "UNFINISHED"
        failed = root / "failed"
        (failed / "09_manifest").mkdir(parents=True)
        write_tsv(failed / "09_manifest/workflow_manifest.tsv", ["top_level_result"], [{"top_level_result": "FAILURE"}])
        assert classify_candidate(failed, "GSE1")["classification"] == "FAILED_OR_STOPPED"
        validation = root / "validation"
        (validation / "00_source/phase_ii_metadata_validation").mkdir(parents=True)
        assert classify_candidate(validation, "GSE1")["classification"] == "VALIDATION_ONLY"
        assert classify_candidate(root / "unrelated", "GSE1")["classification"] == "NOT_A_PROJECT"

        base = {"classification": "ACCEPTED_FORMAL", "gse_accession": "GSE1", "snapshot_id": "A", "relation_to_parent": "ROOT", "parent_snapshot_id": ""}
        branched = [dict(base), dict(base, snapshot_id="B", relation_to_parent="ADDITIVE", parent_snapshot_id="A"), dict(base, snapshot_id="C", relation_to_parent="ADDITIVE", parent_snapshot_id="A")]
        assert select_prior_head(branched, "GSE1")[1] == "PRIOR_SNAPSHOT_AMBIGUOUS"
        broken = [dict(base, snapshot_id="B", relation_to_parent="ADDITIVE", parent_snapshot_id="MISSING")]
        assert select_prior_head(broken, "GSE1")[1] == "BROKEN_SNAPSHOT_PARENT"


def test_v05_record_headers_and_comparison_are_deterministic():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        identity = root / "identity"
        make_identity(identity, ["SRR1"])
        scope = current_scope("GSE1", identity)
        rows, _ = compare_scope(scope, None, "comparison-1", "observation-1", "2026-01-01T00:00:00Z")
        comparison = root / "snapshot_comparison.tsv"
        write_snapshot_comparison(comparison, rows)
        with comparison.open(encoding="utf-8", newline="") as handle:
            assert handle.readline().rstrip("\n").split("\t") == SNAPSHOT_COMPARISON_FIELDS
        snapshot = snapshot_identity_row(scope, "snapshot-1", "t1", "t2", formal_location="/formal")
        identity_path = root / "snapshot_identity.tsv"
        write_snapshot_identity(identity_path, snapshot)
        with identity_path.open(encoding="utf-8", newline="") as handle:
            assert handle.readline().rstrip("\n").split("\t") == SNAPSHOT_IDENTITY_FIELDS


def test_additive_seam_uses_delta_and_requalifies_inherited_artifact():
    import deliver
    from snapshot_lifecycle import requalify_inherited_artifacts

    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        identity = root / "identity"
        make_identity(identity, ["SRR1"])
        expected_one = expected_row("SRR1")
        prior_root = root / "formal" / "GSE1-accepted"
        inherited_path = prior_root / "02_fastq" / expected_one["expected_local_basename"]
        inherited_path.parent.mkdir(parents=True)
        with inherited_path.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as handle:
                handle.write(b"inherited")
        data = inherited_path.read_bytes()
        expected_one["expected_bytes"] = str(len(data))
        expected_one["source_md5"] = hashlib.md5(data).hexdigest()
        make_native_prior(prior_root, identity, [expected_one])
        write_tsv(prior_root / "09_manifest/artifact_reconciliation.tsv", RECONCILIATION_FIELDS, [{
            "artifact_id": expected_one["artifact_id"], "srr_accession": "SRR1", "artifact_role": "SINGLE",
            "expected_basename": expected_one["expected_local_basename"], "observed_relative_path": "02_fastq/" + expected_one["expected_local_basename"],
            "expected_bytes": expected_one["expected_bytes"], "observed_bytes": expected_one["expected_bytes"],
            "remote_md5": expected_one["source_md5"], "local_md5": hashlib.md5(data).hexdigest(),
            "local_sha256": hashlib.sha256(data).hexdigest(), "file_qualification": "QUALIFIED",
            "mapping": "CONFIRMED", "srr_completeness": "COMPLETE",
        }])
        prior = classify_candidate(prior_root, "GSE1")
        current_identity = root / "identity-additive"
        make_identity(current_identity, ["SRR1", "SRR2"])
        current_metadata = root / "metadata-additive"
        current_expected = [expected_one, expected_row("SRR2")]
        write_expected_artifacts(current_metadata, current_expected)
        context = deliver.Context("GSE1", current_identity, root / "candidate", root / "work", root / "formal/GSE1-new", root, root / "tools", current_metadata, True)
        context.formal_root = root / "formal"
        context.candidate.mkdir()
        controller = deliver.DeliveryController()
        controller._prepare_lifecycle(context)
        assert context.lifecycle_decision["action"] == "ADDITIVE_ACQUISITION"
        assert context.delta_srrs == ["SRR2"]
        inherited = requalify_inherited_artifacts(current_expected, prior, "GSE1", context.delta_srrs)
        assert len(inherited) == 1 and inherited[0]["srr"] == "SRR1"
        assert inherited[0]["artifact_origin"] == "INHERITED_SNAPSHOT"
        assert inherited[0]["source_snapshot_id"] == "snapshot-root"
        assert inherited[0]["state"] == "DELIVERED"


def test_unchanged_controller_path_publishes_observation_without_runner():
    import deliver

    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        identity = root / "identity"
        make_identity(identity, ["SRR1"])
        expected = expected_row("SRR1")
        metadata = root / "metadata"
        expected_hash = write_expected_artifacts(metadata, [expected])
        formal_root = root / "formal"
        prior_root = formal_root / "GSE1-accepted"
        make_native_prior(prior_root, identity, [expected])
        candidate = root / "candidate"
        work = root / "work"
        formal = formal_root / "GSE1-observation"
        context = deliver.Context("GSE1", identity, candidate, work, formal, root, root / "tools", metadata, True)
        context.formal_root = formal_root

        class NoRun:
            calls = []

        runner = NoRun()
        controller = deliver.DeliveryController(workflow_runner=runner)
        summary = {"validation_state": "PASS", "download_authorized": "FALSE", "preflight_exit_code": "0"}
        with mock.patch.object(deliver, "validate_metadata_authorization", return_value=(summary, metadata / "preflight", ["SRR1"], [], {})), \
             mock.patch.object(deliver, "read_expected_artifacts", return_value=([expected], expected_hash)):
            assert controller.run(context) == deliver.SUCCESS
        assert formal.is_dir()
        workflow = list(csv.DictReader((formal / "09_manifest/workflow_manifest.tsv").open(encoding="utf-8", newline=""), delimiter="\t"))[0]
        assert workflow["run_mode"] == "OBSERVATION_ONLY"
        assert workflow["acquisition_action"] == "REUSED_EXISTING"
        assert not (formal / "09_manifest/snapshot_identity.tsv").exists()
        assert (formal / "09_manifest/snapshot_comparison.tsv").is_file()
        assert not getattr(runner, "calls", [])


if __name__ == "__main__":
    for function in (test_canonical_digests_ignore_order_paths_and_timestamps,
                     test_expected_reconciliation_drives_complete_and_negative_states,
                     test_prior_discovery_lineage_and_materiality,
                     test_v05_record_headers_and_comparison_are_deterministic,
                     test_additive_seam_uses_delta_and_requalifies_inherited_artifact,
                     test_unchanged_controller_path_publishes_observation_without_runner):
        function()
    print("PASS: v0.5 snapshot lifecycle digests, discovery, materiality, and reconciliation")
