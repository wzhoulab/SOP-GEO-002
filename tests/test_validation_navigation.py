#!/usr/bin/env python3
"""G7 version-first validation navigation and migration checks."""

from __future__ import annotations

import csv
import hashlib
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ValidationNavigationTests(unittest.TestCase):
    def test_relative_markdown_links_resolve(self):
        files = [ROOT / "README.md", ROOT / "CHANGELOG.md"]
        files += sorted((ROOT / "docs").glob("*.md"))
        files += sorted((ROOT / "validation").rglob("*.md"))
        bad = []
        for path in files:
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
                target = match.group(1).split("#")[0].strip()
                if not target or "://" in target or target.startswith("mailto:"):
                    continue
                if not (path.parent / target).resolve().exists():
                    bad.append(f"{path.relative_to(ROOT)} -> {target}")
        self.assertEqual(bad, [])

    def test_quick_start_heading_anchor(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("## Quick Start\n", readme)
        self.assertIn("(../README.md#quick-start)", (ROOT / "docs/installation_and_runtime.md").read_text(encoding="utf-8"))

    def test_post_inventory_matches_current_bytes(self):
        inventory = ROOT / "validation/v1.7.0/qualification/validation_inventory_post.tsv"
        with inventory.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertGreater(len(rows), 350)
        for row in rows:
            path = ROOT / row["path"]
            self.assertTrue(path.is_file(), row["path"])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row["sha256"], row["path"])
            self.assertEqual(subprocess.check_output(["git", "hash-object", str(path)], text=True).strip(), row["git_blob_sha"], row["path"])

    def test_relocation_ledger_preserves_bytes(self):
        ledger = ROOT / "validation/v1.7.0/qualification/relocation_ledger.tsv"
        with ledger.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertFalse((ROOT / row["old_path"]).exists(), row["old_path"])
            new = ROOT / row["new_path"]
            self.assertTrue(new.is_file(), row["new_path"])
            data = new.read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), row["sha256_before"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), row["sha256_after"])
            self.assertEqual(subprocess.check_output(["git", "hash-object", str(new)], text=True).strip(), row["git_blob_before"])
            self.assertEqual(row["git_blob_before"], row["git_blob_after"])

    def test_original_frozen_snapshot_still_verifies(self):
        snapshot = ROOT / "validation/stage_g/frozen_inventory.tsv"
        with snapshot.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual(len(rows), 347)
        missing, changed = [], []
        for row in rows:
            path = ROOT / row["path"]
            if not path.is_file():
                missing.append(row["path"])
            elif hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                changed.append(row["path"])
        self.assertEqual((missing, changed), ([], []))

    def test_agents_and_revision_status(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("SOP_GEO_002_v1.7.0.R", agents)
        self.assertNotIn("SOP_GEO_002_v1.6.2.R", agents)
        revision = (ROOT / "validation/revision_history.md").read_text(encoding="utf-8")
        self.assertIn("r9 full rounds", revision)
        self.assertNotIn("r1 full rounds", revision)


if __name__ == "__main__":
    unittest.main()
