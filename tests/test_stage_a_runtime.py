"""Cache boundary diagnostics; the live test uses the installed host runtime."""
import os
import csv
import importlib.util
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import runtime_preflight as preflight


class EnaTransportTests(unittest.TestCase):
    def test_transport_preserves_supported_source_facts_and_rejects_unexpected_hosts(self):
        spec = importlib.util.spec_from_file_location(
            "runinfo_to_ftp", ROOT / "vendor/fetchngs-1.13.0/bin/sra_runinfo_to_ftp.py")
        module = importlib.util.module_from_spec(spec)
        # Importing the controlled vendor projection must not add bytecode files
        # that invalidate its independently checked inventory.
        with mock.patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temporary:
            source = pathlib.Path(temporary) / "runinfo.tsv"
            output = pathlib.Path(temporary) / "files.tsv"
            fields = ["run_accession", "experiment_accession", "library_layout", "fastq_ftp", "fastq_md5"]
            urls = "ftp.sra.ebi.ac.uk/vol1/fastq/read_1.fastq.gz;ftp.sra.ebi.ac.uk/vol1/fastq/read_2.fastq.gz"
            records = [
                ["SRR1", "SRX1", "PAIRED", urls, "a" * 32 + ";" + "b" * 32],
                ["SRR2", "SRX2", "SINGLE", "https://ftp.sra.ebi.ac.uk/vol1/read.fastq.gz", "c" * 32],
            ]
            with source.open("w", newline="") as handle:
                writer = csv.writer(handle, delimiter="\t")
                writer.writerow(fields)
                writer.writerows(records)
            module.sra_runinfo_to_ftp([source], output)
            with output.open() as handle:
                rows = list(csv.DictReader(handle, delimiter="\t"))
            self.assertEqual(rows[0]["fastq_ftp"], urls)
            self.assertEqual(rows[0]["fastq_1"], "https://" + urls.split(";")[0])
            self.assertEqual(rows[0]["fastq_2"], "https://" + urls.split(";")[1])
            self.assertEqual((rows[0]["md5_1"], rows[0]["md5_2"]), ("a" * 32, "b" * 32))
            self.assertEqual(rows[0]["id"], "SRX1_SRR1")
            self.assertEqual(rows[0]["single_end"], "false")
            self.assertEqual(rows[1]["fastq_1"], records[1][3])
            with self.assertRaises(RuntimeError):
                module.validate_ena_fastq_url("example.org/read.fastq.gz")
            with self.assertRaises(RuntimeError):
                module.validate_ena_fastq_url("https://ftp.sra.ebi.ac.uk/read.fastq.gz")


class CacheBoundaryTests(unittest.TestCase):
    def test_product_does_not_require_or_precreate_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            cache = work / "absent-cache"
            with mock.patch.dict(os.environ, {"SOP_GEO_002_NXF_HOME": str(cache)}):
                environment = preflight._probe_environment(work)
            self.assertEqual(environment["NXF_HOME"], str(cache))
            self.assertFalse(cache.exists())

    def test_file_cannot_be_cache_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "file"
            path.write_text("user content")
            with mock.patch.dict(os.environ, {"SOP_GEO_002_NXF_HOME": str(path)}):
                with self.assertRaisesRegex(preflight.PreflightError, "NXF_HOME_NOT_DIRECTORY"):
                    preflight._probe_environment(path.parent)
            self.assertEqual(path.read_text(), "user content")

    @unittest.skipUnless(shutil.which("nextflow"), "host Nextflow is unavailable")
    def test_host_runtime_starts_with_absent_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            cache = work / "absent-cache"
            with mock.patch.dict(os.environ, {"SOP_GEO_002_NXF_HOME": str(cache)}):
                environment = preflight._probe_environment(work)
            self.assertFalse(cache.exists())
            status, raw = preflight._probe([shutil.which("nextflow"), "-version"], work, environment)
            self.assertEqual(status, 0, raw)
            self.assertNotEqual(preflight._version("Nextflow", raw), "UNPARSED")


if __name__ == "__main__":
    unittest.main()
