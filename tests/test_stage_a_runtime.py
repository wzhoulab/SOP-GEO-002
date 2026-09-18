"""Cache boundary diagnostics; the live test uses the installed host runtime."""
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import runtime_preflight as preflight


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
