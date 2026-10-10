#!/usr/bin/env python3
"""Package deterministic builder outputs with a gzip-compressed evidence table."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import pathlib
import shutil
import sys


BUILDER_FILES = [
    "archive_source_evidence.tsv", "current_geo_source_manifest.tsv", "denominator_report.tsv",
    "common_series_scope.tsv", "evidence_clauses.tsv", "gse_reference.tsv", "gsm_reference.tsv", "relationship_evidence.tsv",
    "roster_evidence.tsv", "sra_experiment_facts.tsv", "sra_experiment_source_evidence.tsv",
    "srx_reference.tsv", "unit_reference.tsv",
]
MAX_GITHUB_FILE_BYTES = 100 * 1024 * 1024


def digest(path: pathlib.Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def deterministic_gzip(source: pathlib.Path, target: pathlib.Path) -> None:
    with source.open("rb") as source_stream, target.open("wb") as target_stream:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=target_stream, mtime=0) as compressed:
            shutil.copyfileobj(source_stream, compressed, length=1024 * 1024)


def write_checksum_manifest(directory: pathlib.Path) -> str:
    lines = []
    for path in sorted((p for p in directory.iterdir() if p.is_file() and p.name != "manifest.sha256"),
                       key=lambda p: p.name):
        lines.append(f"{digest(path)}  {path.name}\n")
    manifest = directory / "manifest.sha256"
    manifest.write_text("".join(lines), encoding="ascii")
    return digest(manifest)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-output", required=True, type=pathlib.Path,
                        help="directory produced by build_reference.py")
    parser.add_argument("--support-dir", required=True, type=pathlib.Path,
                        help="directory containing source_identity.json and source_inventory.tsv")
    parser.add_argument("--output", required=True, type=pathlib.Path,
                        help="new directory for the packaged reference")
    args = parser.parse_args()
    if not args.build_output.is_dir():
        parser.error(f"builder output directory does not exist: {args.build_output}")
    if args.output.exists():
        parser.error(f"package output must be new; refusing to overwrite: {args.output}")
    summary_path = args.build_output / "build_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    expected = summary.get("output_sha256", {})
    if set(expected) != set(BUILDER_FILES):
        parser.error("build summary output set does not match the frozen Stage B builder outputs")
    for name in BUILDER_FILES:
        source = args.build_output / name
        if not source.is_file() or digest(source) != expected[name]:
            parser.error(f"builder output hash mismatch: {name}")
    for name in ("source_identity.json", "source_inventory.tsv"):
        if not (args.support_dir / name).is_file():
            parser.error(f"missing reference support file: {args.support_dir / name}")

    args.output.mkdir(parents=True)
    try:
        for name in BUILDER_FILES:
            source = args.build_output / name
            if name in {"evidence_clauses.tsv", "sra_experiment_facts.tsv"}:
                target = args.output / ("evidence_clauses.tsv.gz" if name == "evidence_clauses.tsv" else "sra_experiment_facts.tsv.gz")
                deterministic_gzip(source, target)
                if digest(source) != expected[name]:
                    raise ValueError("source evidence TSV changed during deterministic packaging")
            else:
                shutil.copyfile(source, args.output / name)
        shutil.copyfile(summary_path, args.output / "build_summary.json")
        for name in ("source_identity.json", "source_inventory.tsv"):
            shutil.copyfile(args.support_dir / name, args.output / name)
        for path in args.output.iterdir():
            if path.stat().st_size >= MAX_GITHUB_FILE_BYTES:
                raise ValueError(f"packaged file exceeds GitHub's ordinary per-file limit: {path.name}")
        reference_sha = write_checksum_manifest(args.output)
        compressed_path = args.output / "evidence_clauses.tsv.gz"
        result = {
            "result": "PASS",
            "reference_sha256": reference_sha,
            "manifest_entries": sum(1 for _ in (args.output / "manifest.sha256").open(encoding="ascii")),
            "evidence_file": compressed_path.name,
            "evidence_compressed_sha256": digest(compressed_path),
            "evidence_uncompressed_sha256": expected["evidence_clauses.tsv"],
            "evidence_compressed_bytes": compressed_path.stat().st_size,
            "all_files_below_100_mib": True,
        }
        print(json.dumps(result, sort_keys=True, indent=2))
    except (OSError, ValueError) as exc:
        shutil.rmtree(args.output, ignore_errors=True)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
