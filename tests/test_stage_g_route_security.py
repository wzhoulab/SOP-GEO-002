#!/usr/bin/env python3
"""L2 real Nextflow route-invariant tests for GEO-002 FTP-only execution.

The route block is extracted from the actual controlled workflow at test time,
so this exercises the production routing code rather than a hand-copied model.
Only fake/inert local downloaders are used; no ENA or SRA reads are requested.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "vendor" / "fetchngs-1.13.0" / "workflows" / "fetchngs.nf"
MODULE_ROOT = ROOT / "vendor" / "fetchngs-1.13.0"
NEXTFLOW = shutil.which("nextflow")
PAYLOAD = b"FAKE_FASTQ_PAYLOAD\n"
PAYLOAD_MD5 = hashlib.md5(PAYLOAD).hexdigest()


def write(path: pathlib.Path, text: str, mode: int | None = None) -> None:
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)


def route_block() -> str:
    source = WORKFLOW.read_text(encoding="utf-8")
    start = source.index("        ch_sra_reads = ch_sra_metadata.branch")
    end = source.index("        // Isolate FASTQ channel", start)
    block = source[start:end]
    assert "GEO-002_FTP_ONLY_ROUTE" in block
    assert "if (download_method == 'ftp')" in block
    return block


@unittest.skipUnless(NEXTFLOW, "Nextflow is not available")
class NextflowFtpOnlyRouteTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="stage-g-route-")
        self.root = pathlib.Path(self.temporary.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        write(self.bin / "wget", """#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" == "--version" ]]; then echo "GNU Wget 1.25.0"; exit 0; fi
printf '%s\\n' "$@" >> "${G6_WGET_LOG:?}"
out=""
prev=""
for arg in "$@"; do
  if [[ "$prev" == "-O" ]]; then out="$arg"; fi
  prev="$arg"
done
[[ -n "$out" ]] || { echo "fake wget: missing -O" >&2; exit 9; }
printf 'FAKE_FASTQ_PAYLOAD\\n' > "$out"
""", 0o755)
        write(self.root / "nextflow.config", """conda.enabled = false
docker.enabled = false
singularity.enabled = false
podman.enabled = false
apptainer.enabled = false
process {
  withName: 'SRA_FASTQ_FTP' { ext.args = '' }
}
""")

    def tearDown(self):
        self.temporary.cleanup()

    def workflow(self, name: str, meta: str) -> pathlib.Path:
        includes = f"""include {{ SRA_FASTQ_FTP }} from '{MODULE_ROOT}/modules/local/sra_fastq_ftp/main.nf'
include {{ FASTQ_DOWNLOAD_PREFETCH_FASTERQDUMP_SRATOOLS }} from '{MODULE_ROOT}/subworkflows/nf-core/fastq_download_prefetch_fasterqdump_sratools/main.nf'
include {{ ASPERA_CLI }} from '{MODULE_ROOT}/modules/local/aspera_cli/main.nf'
include {{ FASTQDL }} from '{MODULE_ROOT}/modules/nf-core/fastqdl/main.nf'
"""
        text = (
            "nextflow.enable.dsl=2\n"
            + includes
            + "workflow {\n"
            + "  def download_method = 'ftp'\n"
            + "  def skip_fastq_download = false\n"
            + "  def dbgap_key = ''\n"
            + "  ch_sra_metadata = Channel.of(\n"
            + f"    {meta}\n"
            + "  )\n"
            + route_block()
            + "}\n"
        )
        path = self.root / name
        write(path, text)
        return path

    def run_workflow(self, workflow: pathlib.Path, log: pathlib.Path) -> subprocess.CompletedProcess:
        environment = dict(os.environ)
        environment["PATH"] = str(self.bin) + os.pathsep + environment.get("PATH", "")
        environment["G6_WGET_LOG"] = str(log)
        environment["NXF_HOME"] = str(self.root / "nxf-home")
        environment["NXF_ANSI_LOG"] = "false"
        work = self.root / (workflow.stem + "-work")
        return subprocess.run(
            [NEXTFLOW, "-c", str(self.root / "nextflow.config"), "run", str(workflow),
             "-work-dir", str(work)],
            cwd=self.root, env=environment, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=120, check=False,
        )

    def command_scripts(self, workflow: pathlib.Path) -> list[str]:
        return [path.read_text(encoding="utf-8") for path in
                (self.root / (workflow.stem + "-work")).rglob(".command.sh")]

    def test_valid_ftp_single_and_paired_use_only_ftp_task(self):
        single = self.workflow("single.nf", (
            "[id:'SRX000001_SRR000001', single_end:true, md5_1:'" + PAYLOAD_MD5 + "', "
            "fastq_1:'https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz', "
            "fastq_2:'', fastq_aspera:'', run_accession:'SRR000001']"
        ))
        log = self.root / "single-wget.log"
        result = self.run_workflow(single, log)
        self.assertEqual(result.returncode, 0, result.stdout)
        scripts = self.command_scripts(single)
        self.assertTrue(scripts)
        self.assertTrue(all("wget" in script for script in scripts))
        self.assertFalse(any(token in script for script in scripts
                             for token in ("prefetch", "fasterq-dump", "ascp", "fastq-dl")))
        self.assertIn("https://ftp.sra.ebi.ac.uk/", log.read_text(encoding="utf-8"))

        paired = self.workflow("paired.nf", (
            "[id:'SRX000002_SRR000002', single_end:false, md5_1:'" + PAYLOAD_MD5 +
            "', md5_2:'" + PAYLOAD_MD5 + "', "
            "fastq_1:'https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_1.fastq.gz', "
            "fastq_2:'https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_2.fastq.gz', "
            "fastq_aspera:'', run_accession:'SRR000002']"
        ))
        paired_log = self.root / "paired-wget.log"
        result = self.run_workflow(paired, paired_log)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(paired_log.read_text(encoding="utf-8").count("https://ftp.sra.ebi.ac.uk/"), 2)
        scripts = self.command_scripts(paired)
        self.assertTrue(scripts)
        self.assertTrue(all("wget" in script for script in scripts))
        self.assertFalse(any(token in script for script in scripts
                             for token in ("prefetch", "fasterq-dump", "ascp", "fastq-dl")))

    def test_missing_ftp_facts_fail_before_any_download_task(self):
        for name, fastq_aspera in (("missing.nf", ""), ("aspera_only.nf", "fasp.sra.ebi.ac.uk:/vol1/fastq/SRR000/009/SRR000009/SRR000009.fastq.gz")):
            with self.subTest(case=name):
                workflow = self.workflow(name, (
                    "[id:'SRX000009_SRR000009', single_end:true, md5_1:'" + PAYLOAD_MD5 + "', "
                    "fastq_1:'', fastq_2:'', fastq_aspera:'" + fastq_aspera + "', run_accession:'SRR000009']"
                ))
                log = self.root / (name + ".wget.log")
                result = self.run_workflow(workflow, log)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("GEO-002_FTP_ONLY_ROUTE", result.stdout)
                self.assertFalse(log.exists(), "no downloader may be invoked")
                self.assertEqual(self.command_scripts(workflow), [],
                                 "no download task may be submitted before the route failure")


if __name__ == "__main__":
    unittest.main()
