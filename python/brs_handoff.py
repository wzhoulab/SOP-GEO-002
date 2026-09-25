"""Producer BRS-001 handoff projection.

GEO-002 owns the archive facts (GSM/experiment/run, scoped library
declarations, delivered physical FASTQ objects).  This module projects exactly
those published facts into one TSV that a routine SOP-BRS intake can read
without re-querying GEO/SRA/ENA.

Boundary rules (issue #12, settled handoff contract):
  * One row is one complete physical sequencing unit: one FASTQ for SE, one
    explicitly corresponding R1/R2 pair for PE.  A row is not automatically a
    GSM, biological replicate, SRX or SRR.
  * Only delivered, integrity-checked, structurally complete units become rows.
    A withheld or incomplete PE mate is never recast as SE or as a usable pair.
  * ``fastq_1``/``fastq_2`` are relative to this handoff file's own directory,
    so an entire isolated delivery directory stays portable.
  * The four frozen identifiers are ``unit_id``, ``sample_id``,
    ``source_experiment`` and ``source_run``.  ``source_run`` preserves all real
    origins; the current supported acquisition delivers one run per unit.
"""

from __future__ import annotations

import csv
import pathlib

HANDOFF_FILENAME = "BRS001_handoff.tsv"

HANDOFF_FIELDS = [
    "unit_id",
    "sample_id",
    "source_experiment",
    "source_run",
    "organism",
    "organism_context",
    "assay",
    "library_selection",
    "layout",
    "fastq_1",
    "fastq_2",
]

_VALID_LAYOUTS = {"SINGLE", "PAIRED"}


class HandoffError(RuntimeError):
    pass


def _read_tsv(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _identity_index(approved_manifest):
    """Map delivered run accession to its approved GSM/experiment."""
    identities = {}
    for row in approved_manifest:
        srr = row.get("srr_accession", "")
        if srr and row.get("approval_state") == "APPROVED":
            identities.setdefault(srr, (row.get("gsm_accession", ""), row.get("srx_accession", "")))
    return identities


def _library_index(library_rows):
    """Map (GSM, SRX) to the scoped producer library declaration."""
    index = {}
    for row in library_rows:
        key = (row.get("gsm_accession", ""), row.get("srx_accession", ""))
        if key not in index:
            index[key] = row
    return index


def complete_unit_srrs(srrs, file_rows):
    """Return SRRs that form one structurally complete, all-delivered unit.

    This mirrors the delivery completeness rule without importing the
    controller: a SINGLE unit needs one delivered SINGLE object, a PAIRED unit
    needs exactly one delivered R1 and one delivered R2, and no delivered
    negative/extra object may be attributed to the run.
    """
    expected = [row for row in file_rows if row.get("object_role", "EXPECTED_OBJECT") == "EXPECTED_OBJECT"]
    negative = [row for row in file_rows if row.get("object_role") == "NEGATIVE_OBJECT" or row.get("state") == "EXTRA"]
    complete = []
    for srr in sorted(set(srrs)):
        own = [row for row in expected if row.get("srr") == srr]
        layouts = {str(row.get("library_layout", "")).strip().upper() for row in own}
        mates = sorted(str(row.get("mate", "")).strip().upper() for row in own)
        delivered = bool(own) and all(row.get("state") == "DELIVERED" for row in own)
        if not delivered or negative and any(row.get("srr") == srr for row in negative):
            continue
        if layouts == {"SINGLE"} and mates == ["SINGLE"]:
            complete.append(srr)
        elif layouts == {"PAIRED"} and mates == ["R1", "R2"] and len(mates) == len(set(mates)):
            complete.append(srr)
    return complete


def build_handoff_rows(gse_accession, approved_manifest, file_rows, library_rows, unit_srrs):
    """Project complete published units into ordered handoff rows.

    ``unit_srrs`` is the exact set of complete units the caller has already
    accepted for publication.  A unit whose delivered objects are not
    structurally complete is skipped rather than misrepresented.
    """
    identities = _identity_index(approved_manifest)
    libraries = _library_index(library_rows)
    rows = []
    for srr in complete_unit_srrs(unit_srrs, file_rows):
        own = [row for row in file_rows
               if row.get("object_role", "EXPECTED_OBJECT") == "EXPECTED_OBJECT"
               and row.get("srr") == srr and row.get("state") == "DELIVERED"]
        layout = str(own[0].get("library_layout", "")).strip().upper() if own else ""
        if layout not in _VALID_LAYOUTS:
            continue
        by_mate = {}
        for row in own:
            mate = str(row.get("mate", "")).strip().upper()
            basename = pathlib.Path(row.get("basename", "")).name
            if not basename or mate in by_mate:
                by_mate = {}
                break
            by_mate[mate] = basename
        if layout == "SINGLE":
            if set(by_mate) != {"SINGLE"}:
                continue
            fastq_1, fastq_2 = by_mate["SINGLE"], ""
        else:
            if set(by_mate) != {"R1", "R2"}:
                continue
            fastq_1, fastq_2 = by_mate["R1"], by_mate["R2"]
        gsm, srx = identities.get(srr, ("", ""))
        library = libraries.get((gsm, srx), {})
        rows.append({
            "unit_id": srr,
            "sample_id": gsm,
            "source_experiment": srx,
            "source_run": srr,
            "organism": library.get("organism", ""),
            "organism_context": library.get("reference_context_status", ""),
            "assay": library.get("library_strategy", ""),
            "library_selection": library.get("library_selection", ""),
            "layout": "PE" if layout == "PAIRED" else "SE",
            "fastq_1": fastq_1,
            "fastq_2": fastq_2,
        })
    rows.sort(key=lambda row: row["unit_id"])
    return rows


def validate_handoff_rows(rows):
    """Fail closed on ambiguous unit identity, duplicate files or bad roles."""
    unit_ids = [row.get("unit_id", "") for row in rows]
    if any(not value for value in unit_ids) or len(unit_ids) != len(set(unit_ids)):
        raise HandoffError("handoff unit_id values must be present and unique")
    seen = set()
    for row in rows:
        fastq_1 = str(row.get("fastq_1", ""))
        fastq_2 = str(row.get("fastq_2", ""))
        layout = row.get("layout", "")
        if not fastq_1 or pathlib.PurePosixPath(fastq_1).is_absolute() or ".." in pathlib.PurePosixPath(fastq_1).parts:
            raise HandoffError("handoff fastq_1 must be a relative non-empty path")
        if layout == "SE" and fastq_2:
            raise HandoffError("SE handoff row must not carry a second FASTQ")
        if layout == "PE" and not fastq_2:
            raise HandoffError("PE handoff row requires both FASTQ paths")
        if layout not in {"SE", "PE"}:
            raise HandoffError("handoff layout must be SE or PE")
        for value in (fastq_1, fastq_2):
            if value in seen:
                raise HandoffError("handoff must not duplicate a physical FASTQ")
            seen.add(value if value else None)
    return True


def write_handoff(directory, rows):
    """Write the handoff beside the delivered FASTQs using LF/UTF-8 TSV."""
    directory = pathlib.Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    validate_handoff_rows(rows)
    target = directory / HANDOFF_FILENAME
    temporary = target.with_name(target.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, HANDOFF_FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in HANDOFF_FIELDS})
    temporary.replace(target)
    return target


def handoff_facts(delivery_root):
    """Return the published handoff path (relative to the delivery) and units."""
    root = pathlib.Path(delivery_root)
    path = root / "02_fastq" / HANDOFF_FILENAME
    if not path.is_file():
        return {"relative_path": "", "rows": []}
    rows = _read_tsv(path)
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = path.as_posix()
    return {"relative_path": relative, "rows": rows}
