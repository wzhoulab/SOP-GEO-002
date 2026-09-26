#!/usr/bin/env python3
"""Non-activating maintenance checks for the bundled fetchngs projection."""

from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
import shutil
import subprocess
import tarfile
import urllib.error
import urllib.request

from runtime_preflight import FETCHNGS_COMMIT, FETCHNGS_VERSION, require_supported_python, sha256_file, validate_projection

require_supported_python()


REPOSITORY = "nf-core/fetchngs"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases"
ARCHIVE_URL = "https://github.com/nf-core/fetchngs/archive/refs/tags/{tag}.tar.gz"
FIELDS = ("layer", "status", "detail")


def _write(path: pathlib.Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _provenance(root: pathlib.Path) -> dict[str, str]:
    path = root / "config" / "fetchngs_provenance.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["field"]: row["value"] for row in csv.DictReader(handle, delimiter="\t")}


def _stable_release() -> dict[str, object]:
    request = urllib.request.Request(API_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": "SOP-GEO-002-maintain"})
    with urllib.request.urlopen(request, timeout=15) as response:
        releases = json.load(response)
    candidates = []
    for release in releases:
        tag = str(release.get("tag_name", ""))
        if release.get("draft") or release.get("prerelease") or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", tag):
            continue
        candidates.append((tuple(int(part) for part in tag.split(".")), release))
    if not candidates:
        raise RuntimeError("NO_STABLE_FETCHNGS_RELEASE")
    return max(candidates, key=lambda item: item[0])[1]


def _tag_commit(tag: str) -> str:
    url = f"https://api.github.com/repos/{REPOSITORY}/git/ref/tags/{tag}"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "SOP-GEO-002-maintain"})
    with urllib.request.urlopen(request, timeout=15) as response:
        ref = json.load(response).get("object", {})
    sha = str(ref.get("sha", ""))
    if ref.get("type") == "tag" and sha:
        with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{REPOSITORY}/git/tags/{sha}", headers={"Accept": "application/vnd.github+json", "User-Agent": "SOP-GEO-002-maintain"}), timeout=15) as response:
            sha = str(json.load(response).get("object", {}).get("sha", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError("CANDIDATE_COMMIT_UNRESOLVED")
    return sha


def _safe_extract(archive: pathlib.Path, target: pathlib.Path) -> pathlib.Path:
    with tarfile.open(archive, "r:gz") as handle:
        members = handle.getmembers()
        roots = {pathlib.PurePosixPath(member.name).parts[0] for member in members if member.name}
        if len(roots) != 1 or any(member.issym() or member.islnk() or ".." in pathlib.PurePosixPath(member.name).parts for member in members):
            raise RuntimeError("CANDIDATE_ARCHIVE_UNSAFE")
        handle.extractall(target)
    return target / next(iter(roots))


def _projection_copy(source: pathlib.Path, target: pathlib.Path) -> list[pathlib.Path]:
    include_roots = {"assets", "bin", "conf", "modules", "subworkflows", "workflows"}
    selected = []
    for path in sorted(source.rglob("*"), key=lambda item: item.relative_to(source).as_posix()):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(source)
        if relative.parts and relative.parts[0] in {".git", ".github", ".devcontainer", "docs", "tests"}:
            continue
        if relative.name != "LICENSE" and relative.suffix.lower() in {".md", ".png", ".svg"}:
            continue
        if not (relative.name in {"LICENSE", "main.nf", "modules.json", "nextflow.config", "nextflow_schema.json"} or relative.parts and relative.parts[0] in include_roots):
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        selected.append(destination)
    return selected


def _candidate_checks(root: pathlib.Path, source: pathlib.Path, candidate: pathlib.Path, tag: str, commit: str) -> str:
    license_path = source / "LICENSE"
    license_ok = license_path.is_file() and license_path.read_text(encoding="utf-8").startswith("MIT License")
    _projection_copy(source, candidate)
    workflow_path = candidate / "workflows/sra/main.nf"
    workflow = workflow_path.read_text(encoding="utf-8") if workflow_path.is_file() else ""
    override = (root / "config/nextflow_override.config").read_text(encoding="utf-8")
    route_ok = ("params.download_method = 'ftp'" in override and
                "sra_fastq_ftp" in workflow and
                "params.download_method == 'sratools'" in workflow and
                "params.download_method == 'aspera'" in workflow)
    current = root / "vendor/fetchngs-1.12.0"
    current_paths = sorted(path.relative_to(current).as_posix() for path in current.rglob("*") if path.is_file())
    candidate_paths = sorted(path.relative_to(candidate).as_posix() for path in candidate.rglob("*") if path.is_file())
    comparison = candidate / "candidate_projection_comparison.tsv"
    rows = [
        {"layer": "candidate_identity", "status": "PASS", "detail": f"release={tag}; commit={commit}"},
        {"layer": "candidate_license", "status": "PASS" if license_ok else "CHANGED",
         "detail": "MIT License text present" if license_ok else "license missing or changed"},
        {"layer": "candidate_ftp_route", "status": "PASS" if route_ok else "CHANGED",
         "detail": "expected workflows/sra/main.nf route present" if route_ok else
                   "expected workflows/sra/main.nf route absent or changed"},
        {"layer": "projection_files", "status": "PASS" if current_paths == candidate_paths else "CHANGED",
         "detail": f"current={len(current_paths)} candidate={len(candidate_paths)}"},
    ]
    _write(comparison, rows)
    return "PASS" if all(row["status"] == "PASS" for row in rows) else "CHANGED"


def run(root: pathlib.Path, report_root: pathlib.Path) -> int:
    root = pathlib.Path(root).resolve()
    report_root = pathlib.Path(report_root).resolve()
    report_root.mkdir(parents=True, exist_ok=True)
    rows = [
        {"layer": "current_projection_qualification", "status": "PASS", "detail": ""},
    ]
    try:
        identity = _provenance(root)
        validate_projection(root)
        rows[0]["detail"] = f"release={identity.get('upstream_release')}; commit={identity.get('upstream_commit')}; projection={identity.get('projection_sha256')}"
    except Exception as error:
        rows[0] = {"layer": "current_projection_qualification", "status": "FAIL", "detail": type(error).__name__ + ":" + str(error)}
    if os.environ.get("SOP_GEO_002_MAINTENANCE_NO_NETWORK") == "1":
        rows.extend([
            {"layer": "upstream_candidate_check", "status": "UNAVAILABLE", "detail": "network disabled by maintenance test/control"},
            {"layer": "candidate_qualification", "status": "NOT_RUN", "detail": "no candidate was obtained"},
        ])
        _write(report_root / "maintenance_report.tsv", rows)
        return 0
    try:
        release = _stable_release()
        tag = str(release.get("tag_name", ""))
        if tag == FETCHNGS_VERSION:
            rows.extend([
                {"layer": "upstream_candidate_check", "status": "PASS", "detail": "no newer stable release"},
                {"layer": "candidate_qualification", "status": "NOT_NEEDED", "detail": "current stable release is active"},
            ])
        else:
            commit = _tag_commit(tag)
            candidate_root = report_root / "candidate-workspace"
            candidate_root.mkdir()
            archive = candidate_root / f"fetchngs-{tag}.tar.gz"
            urllib.request.urlretrieve(ARCHIVE_URL.format(tag=tag), archive)
            source = _safe_extract(archive, candidate_root)
            projection = candidate_root / f"projection-{tag}"
            projection.mkdir()
            comparison = _candidate_checks(root, source, projection, tag, commit)
            rows.extend([
                {"layer": "upstream_candidate_check", "status": "PASS", "detail": f"stable release={tag}; commit={commit}; source_sha256={sha256_file(archive)}"},
                {"layer": "candidate_qualification", "status": comparison,
                 "detail": "isolated candidate matches inspected route and projection" if comparison == "PASS"
                           else "candidate differs from inspected route or projection; review comparison before adoption"},
            ])
    except (OSError, RuntimeError, urllib.error.URLError, TimeoutError, ValueError) as error:
        rows.extend([
            {"layer": "upstream_candidate_check", "status": "UNAVAILABLE", "detail": type(error).__name__ + ":" + str(error)},
            {"layer": "candidate_qualification", "status": "NOT_RUN", "detail": "candidate identity or source was unavailable"},
        ])
    _write(report_root / "maintenance_report.tsv", rows)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-root", required=True)
    parser.add_argument("--report-root", required=True)
    args = parser.parse_args(argv)
    return run(pathlib.Path(args.release_root), pathlib.Path(args.report_root))


if __name__ == "__main__":
    raise SystemExit(main())
