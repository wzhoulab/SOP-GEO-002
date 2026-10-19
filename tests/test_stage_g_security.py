#!/usr/bin/env python3
"""Stage G P1 security regression tests.

These tests are fully offline.  They exercise the actual vendor URL validator,
the samplesheet facts consumed by the Nextflow task, and the optional
maintenance archive extractor.  They do not download reads or contact ENA.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import pathlib
import sys
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "python"))

import maintenance


def load_vendor_transport():
    path = ROOT / "vendor" / "fetchngs-1.13.0" / "bin" / "sra_runinfo_to_ftp.py"
    spec = importlib.util.spec_from_file_location("stage_g_vendor_transport", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VENDOR = load_vendor_transport()
RUNINFO_FIELDS = [
    "run_accession", "experiment_accession", "library_layout",
    "fastq_ftp", "fastq_md5", "fastq_bytes",
]


def make_runinfo(path: pathlib.Path, rows: list[dict[str, str]]) -> None:
    extras = sorted({key for row in rows for key in row if key not in RUNINFO_FIELDS})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RUNINFO_FIELDS + extras, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def valid_row(layout="SINGLE", run="SRR000001", experiment="SRX000001"):
    if layout == "PAIRED":
        path = (
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_1.fastq.gz;"
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_2.fastq.gz"
        )
        md5 = "1" * 32 + ";" + "2" * 32
        size = "10;20"
    else:
        path = "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz"
        md5 = "0" * 32
        size = "10"
    return {"run_accession": run, "experiment_accession": experiment,
            "library_layout": layout, "fastq_ftp": path,
            "fastq_md5": md5, "fastq_bytes": size}


class EnaFastqUrlTests(unittest.TestCase):
    def test_valid_single_and_paired_urls(self):
        single = VENDOR.validate_ena_fastq_url(
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz")
        self.assertEqual(single, "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz")
        paired_1 = VENDOR.validate_ena_fastq_url(
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_1.fastq.gz", 1)
        paired_2 = VENDOR.validate_ena_fastq_url(
            "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_2.fastq.gz", 2)
        self.assertTrue(paired_1.endswith("_1.fastq.gz"))
        self.assertTrue(paired_2.endswith("_2.fastq.gz"))

    def test_shell_metacharacter_urls_are_rejected(self):
        bad = [
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz; touch /tmp/pwn",
            'ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz"',
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz'",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz | id",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz && id",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz$(touch /tmp/pwn)",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz`id`",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz\n touch /tmp/pwn",
            " ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz",
        ]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    VENDOR.validate_ena_fastq_url(value)

    def test_unexpected_host_or_path_is_rejected(self):
        bad = [
            "https://evil.example/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz",
            "http://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz",
            "ftp.sra.ebi.ac.uk/other/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz",
            "ftp.sra.ebi.ac.uk/vol1/../SRR000001.fastq.gz",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz?x=1",
            "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz#x",
            "https://user@ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz",
        ]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    VENDOR.validate_ena_fastq_url(value)

    def test_normal_url_is_not_rejected(self):
        self.assertTrue(VENDOR.validate_ena_fastq_url(
            "ftp.sra.ebi.ac.uk/vol1/fastq/ERR000/001/ERR000001/ERR000001.fastq.gz").startswith("https://"))
        self.assertTrue(VENDOR.validate_ena_fastq_url(
            "https://ftp.sra.ebi.ac.uk/vol1/fastq/DRR000/001/DRR000001/DRR000001_1.fastq.gz", 1).endswith("_1.fastq.gz"))

    def test_md5_grammar(self):
        self.assertEqual(VENDOR.validate_md5("A" * 32), "a" * 32)
        for value in ("", "a" * 31, "g" * 32, "a" * 32 + "; id"):
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    VENDOR.validate_md5(value)


class SamplesheetTests(unittest.TestCase):
    def test_valid_samplesheet_preserves_single_paired_facts(self):
        with tempfile.TemporaryDirectory(prefix="stage-g-url-") as temporary:
            root = pathlib.Path(temporary)
            source = root / "runinfo.tsv"
            output = root / "samplesheet.tsv"
            make_runinfo(source, [valid_row("SINGLE", run="SRR000001", experiment="SRX000001"), valid_row("PAIRED", run="SRR000002", experiment="SRX000002")])
            VENDOR.sra_runinfo_to_ftp([source], output)
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle, delimiter="\t"))
            single = next(row for row in rows if row["run_accession"] == "SRR000001")
            paired = next(row for row in rows if row["run_accession"] == "SRR000002")
            self.assertEqual(single["fastq_1"], "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz")
            self.assertEqual(single["fastq_2"], "")
            self.assertEqual(single["md5_1"], "0" * 32)
            self.assertEqual(single["single_end"], "true")
            self.assertEqual(paired["fastq_1"], "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_1.fastq.gz")
            self.assertEqual(paired["fastq_2"], "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_2.fastq.gz")
            self.assertEqual(paired["md5_2"], "2" * 32)
            self.assertEqual(paired["single_end"], "false")

    def test_metadata_cannot_override_validated_fastq_fields(self):
        with tempfile.TemporaryDirectory(prefix="stage-g-url-override-") as temporary:
            root = pathlib.Path(temporary)
            source = root / "runinfo.tsv"
            output = root / "samplesheet.tsv"
            row = valid_row()
            row["fastq_1"] = "$(touch /tmp/pwn)"
            row["fastq_2"] = "`id`"
            make_runinfo(source, [row])
            VENDOR.sra_runinfo_to_ftp([source], output)
            with output.open(encoding="utf-8", newline="") as handle:
                result = next(csv.DictReader(handle, delimiter="\t"))
            self.assertTrue(result["fastq_1"].startswith("https://ftp.sra.ebi.ac.uk/"))
            self.assertEqual(result["fastq_2"], "")

    def test_full_cardinality_is_not_truncated(self):
        base = valid_row("PAIRED", run="SRR000010", experiment="SRX000010")
        urls = base["fastq_ftp"].split(";")
        md5s = base["fastq_md5"].split(";")
        cases = {
            "three_urls_three_md5": (";".join(urls + [urls[1]]), ";".join(md5s + [md5s[1]])),
            "three_urls_two_md5": (";".join(urls + [urls[1]]), ";".join(md5s)),
            "two_urls_one_md5": (";".join(urls), md5s[0]),
            "one_url_two_md5": (urls[0], ";".join(md5s)),
            "empty_field": (";".join([urls[0], ""]), ";".join(md5s)),
        }
        with tempfile.TemporaryDirectory(prefix="stage-g-cardinality-") as temporary:
            root = pathlib.Path(temporary)
            for name, (fastq_ftp, fastq_md5) in cases.items():
                with self.subTest(name=name):
                    row = dict(base, fastq_ftp=fastq_ftp, fastq_md5=fastq_md5)
                    source = root / f"{name}.tsv"
                    make_runinfo(source, [row])
                    with self.assertRaises(RuntimeError):
                        VENDOR.parse_sra_runinfo(source)

            for name, layout, fastq_ftp, fastq_md5 in (
                ("paired_layout_single_url", "PAIRED", urls[0], md5s[0]),
                ("single_layout_paired_urls", "SINGLE", ";".join(urls), ";".join(md5s)),
            ):
                with self.subTest(name=name):
                    row = dict(base, library_layout=layout, fastq_ftp=fastq_ftp, fastq_md5=fastq_md5)
                    source = root / f"{name}.tsv"
                    make_runinfo(source, [row])
                    with self.assertRaises(RuntimeError):
                        VENDOR.parse_sra_runinfo(source)

            preflight = root / "cardinality-preflight.tsv"
            full = root / "cardinality-full.tsv"
            make_runinfo(preflight, [base])
            VENDOR.parse_sra_runinfo(preflight)
            drifted = dict(base, fastq_ftp=";".join(urls + [urls[1]]),
                           fastq_md5=";".join(md5s + [md5s[1]]))
            make_runinfo(full, [drifted])
            with self.assertRaises(RuntimeError):
                VENDOR.parse_sra_runinfo(full)

    def test_full_execution_refetch_rejects_new_unsafe_url(self):
        with tempfile.TemporaryDirectory(prefix="stage-g-url-drift-") as temporary:
            root = pathlib.Path(temporary)
            preflight = root / "preflight.tsv"
            full = root / "full.tsv"
            make_runinfo(preflight, [valid_row()])
            self.assertTrue(VENDOR.parse_sra_runinfo(preflight)[0]["SRX000001"][0]["fastq_1"].startswith("https://"))
            drifted = valid_row()
            drifted["fastq_ftp"] = "ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz$(touch /tmp/pwn)"
            make_runinfo(full, [drifted])
            with self.assertRaises(RuntimeError):
                VENDOR.parse_sra_runinfo(full)


class MaintenanceExtractionTests(unittest.TestCase):
    @staticmethod
    def build_archive(path: pathlib.Path, entries: list[tuple[str, str, bytes | None, str]], *, fmt=tarfile.PAX_FORMAT):
        with tarfile.open(path, "w:gz", format=fmt) as archive:
            for name, kind, data, linkname in entries:
                info = tarfile.TarInfo(name)
                if kind == "dir":
                    info.type = tarfile.DIRTYPE
                    info.mode = 0o755
                    archive.addfile(info)
                elif kind == "file":
                    payload = data if data is not None else b"payload\n"
                    info.type = tarfile.REGTYPE
                    info.mode = 0o644
                    info.size = len(payload)
                    archive.addfile(info, io.BytesIO(payload))
                elif kind == "symlink":
                    info.type = tarfile.SYMTYPE
                    info.linkname = linkname
                    archive.addfile(info)
                elif kind == "hardlink":
                    info.type = tarfile.LNKTYPE
                    info.linkname = linkname
                    archive.addfile(info)
                elif kind == "char":
                    info.type = tarfile.CHRTYPE
                    archive.addfile(info)
                elif kind == "block":
                    info.type = tarfile.BLKTYPE
                    archive.addfile(info)
                elif kind == "fifo":
                    info.type = tarfile.FIFOTYPE
                    archive.addfile(info)
                else:
                    raise AssertionError(kind)

    def test_valid_single_root_archive_extracts(self):
        with tempfile.TemporaryDirectory(prefix="stage-g-tar-") as temporary:
            root = pathlib.Path(temporary)
            archive = root / "valid.tar.gz"
            target = root / "target"
            target.mkdir()
            self.build_archive(archive, [
                ("fetchngs-1.13.0", "dir", None, ""),
                ("fetchngs-1.13.0/bin", "dir", None, ""),
                ("fetchngs-1.13.0/bin/tool.py", "file", b"#!/usr/bin/env python\n", ""),
            ])
            extracted = maintenance._safe_extract(archive, target)
            self.assertEqual(extracted, target / "fetchngs-1.13.0")
            self.assertEqual((extracted / "bin/tool.py").read_bytes(), b"#!/usr/bin/env python\n")

    def test_malicious_archives_are_rejected(self):
        cases = {
            "absolute": [("/etc/passwd", "file", b"x", "")],
            "traversal": [("fetchngs-1.13.0", "dir", None, ""),
                          ("fetchngs-1.13.0/../escape", "file", b"x", "")],
            "symlink": [("fetchngs-1.13.0", "dir", None, ""),
                        ("fetchngs-1.13.0/link", "symlink", None, "/etc/passwd")],
            "hardlink": [("fetchngs-1.13.0", "dir", None, ""),
                         ("fetchngs-1.13.0/hard", "hardlink", None, "fetchngs-1.13.0/file")],
            "char": [("fetchngs-1.13.0", "dir", None, ""),
                     ("fetchngs-1.13.0/char", "char", None, "")],
            "block": [("fetchngs-1.13.0", "dir", None, ""),
                      ("fetchngs-1.13.0/block", "block", None, "")],
            "fifo": [("fetchngs-1.13.0", "dir", None, ""),
                     ("fetchngs-1.13.0/fifo", "fifo", None, "")],
            "mixed_roots": [("first", "dir", None, ""), ("second/file", "file", b"x", "")],
        }
        with tempfile.TemporaryDirectory(prefix="stage-g-tar-") as temporary:
            root = pathlib.Path(temporary)
            for name, entries in cases.items():
                with self.subTest(name=name):
                    archive = root / f"{name}.tar.gz"
                    target = root / f"{name}-target"
                    target.mkdir()
                    self.build_archive(archive, entries)
                    with self.assertRaises(RuntimeError):
                        maintenance._safe_extract(archive, target)

    def test_existing_symlink_at_target_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="stage-g-tar-") as temporary:
            root = pathlib.Path(temporary)
            archive = root / "valid.tar.gz"
            target = root / "target"
            outside = root / "outside"
            target.mkdir()
            outside.mkdir()
            (target / "fetchngs-1.13.0").symlink_to(outside, target_is_directory=True)
            self.build_archive(archive, [
                ("fetchngs-1.13.0", "dir", None, ""),
                ("fetchngs-1.13.0/file", "file", b"x", ""),
            ])
            with self.assertRaises(RuntimeError):
                maintenance._safe_extract(archive, target)
            self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
