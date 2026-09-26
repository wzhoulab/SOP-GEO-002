#!/usr/bin/env python3
"""Focused v0.7 routine interaction and projection tests."""

import collections
import contextlib
import io
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "python"))

from identity_core import SelectionError, parse_gsm_selection
from resolve_identity import prompt_selection
from run_summary import PRODUCT_VERSION, render_readme
import deliver


assert PRODUCT_VERSION == "1.5.0"
assert parse_gsm_selection("All", ["GSM1", "GSM2"], ["GSM1", "GSM2"])["selected_gsms"] == ["GSM1", "GSM2"]
assert parse_gsm_selection("A", ["GSM1", "GSM2"], ["GSM1"])["mode"] == "ALL"
assert parse_gsm_selection("GSM2 GSM1", ["GSM1", "GSM2"], ["GSM1", "GSM2"])["selected_gsms"] == ["GSM1", "GSM2"]
assert parse_gsm_selection("GSM1  GSM2", ["GSM1", "GSM2"], ["GSM1", "GSM2"])["selected_gsms"] == ["GSM1", "GSM2"]
assert parse_gsm_selection("GSM1   GSM2    GSM3", ["GSM1", "GSM2", "GSM3"], ["GSM1", "GSM2", "GSM3"])["selected_gsms"] == ["GSM1", "GSM2", "GSM3"]
for invalid in ("GSM1,GSM2", "GSM1\tGSM2", "\tGSM1", "GSM1\t", "A GSM1", "SRR1"):
    try:
        parse_gsm_selection(invalid, ["GSM1", "GSM2"], ["GSM1", "GSM2"])
    except SelectionError:
        pass
    else:
        raise AssertionError(f"v0.7 accepted invalid selection: {invalid!r}")
# Advertised control words are case-insensitive; accession grammar stays uppercase.
for control, mode in (("All", "ALL"), ("A", "ALL"), ("all", "ALL"), ("a", "ALL"),
                      ("Quit", "QUIT"), ("Q", "QUIT"), ("quit", "QUIT"), ("q", "QUIT")):
    assert parse_gsm_selection(control, ["GSM1", "GSM2"], ["GSM1", "GSM2"])["mode"] == mode

def prompt_case(responses):
    messages = []
    values = iter(responses)
    result = prompt_selection(
        "GSE1", ["GSM1", "GSM2"], ["GSM1", "GSM2"],
        input_fn=lambda _prompt: next(values), output_fn=messages.append,
    )
    return result, messages

selected, messages = prompt_case(["GSM1\tGSM2", "GSM2  GSM1"])
assert selected == {"mode": "SUBSET", "selected_gsms": ["GSM1", "GSM2"]}
assert any("Rejected selection" in message for message in messages)
quit_result, messages = prompt_case(["GSM1,GSM2", "Q"])
assert quit_result == {"mode": "QUIT", "selected_gsms": []}
assert any("Rejected selection" in message for message in messages)

entry = (ROOT / "SOP_GEO_002_v1.5.0.R").read_text(encoding="utf-8")
resolver_entry = (ROOT / "python" / "resolve_identity.py").read_text(encoding="utf-8")
assert "--execute-download" not in entry
assert "--authorized-download" not in entry
assert "--outdir" in entry  # internal resolver wiring, never public CLI grammar
assert "All [A]" in resolver_entry and "Proceed [P]" in entry and "[STAGE]" in entry

with contextlib.redirect_stderr(io.StringIO()):
    try:
        deliver.parse_args(["--gse", "GSE1", "--identity-dir", "/tmp/identity", "--metadata-validation-dir", "/tmp/metadata", "--candidate", "/tmp/candidate", "--work", "/tmp/work", "--formal", "/tmp/formal", "--project-root", str(ROOT), "--authorized-download"])
    except SystemExit as error:
        assert error.code != 0
    else:
        raise AssertionError("former direct authorization argument was accepted")

summary = collections.defaultdict(str, {
    "gse_accession": "GSE1", "sop_version": "1.2.0", "run_identifier": "run-1",
    "run_mode": "AUTHORIZED_DELIVERY", "selected_gsm_count": "2", "approved_srr_count": "2",
    "expected_fastq_count": "2", "delivery_completeness": "COMPLETE",
    "selected_brs_ready_count": "2", "selected_brs_not_ready_count": "0",
    "top_level_result": "SUCCESS",
})
readme = render_readme(summary, [])
assert "## 2. Methods draft" in readme
methods = readme.split("## 2. Methods draft\n\n", 1)[1].split("\n\n", 1)[1].split("\n\n", 1)[0].strip()
assert methods.count(".") == 2
assert "QC" not in methods and "alignment" not in methods and "quantification" not in methods
assert "GSE1" in methods

with tempfile.TemporaryDirectory() as temporary:
    base = pathlib.Path(temporary)
    candidate = base / ".GSE1.candidate.test"
    work = candidate / "work"
    candidate.mkdir(); work.mkdir()
    (candidate / "evidence.tsv").write_text("temporary\n", encoding="utf-8")
    (work / "validation.tsv").write_text("temporary\n", encoding="utf-8")
    # The launcher cleanup contract is exact-root based; this source-level
    # assertion guards against introducing broad wildcard cleanup.
    assert "unlink(candidate, recursive = TRUE" in entry
    assert "unlink(work, recursive = TRUE" not in entry
    assert "list.files" not in entry.split("cleanup_invocation_paths", 1)[1].split("emit_stage", 1)[0]

print("PASS: v0.7 strict routine grammar, public-route isolation, Methods projection, and exact cleanup guards")
