#!/usr/bin/env python3
"""L2 offline check of the real Nextflow FASTQ command boundary.

A fake wget records its arguments and creates a small local file.  No ENA or
SRA connection is made, and no reads are transferred.  The test inspects the
actual generated .command.sh and proves that command substitution is rejected
before wget is invoked.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / "vendor" / "fetchngs-1.13.0" / "modules" / "local" / "sra_fastq_ftp" / "main.nf"
NEXTFLOW = shutil.which("nextflow")
PAYLOAD = b"FAKE_FASTQ_PAYLOAD\n"
PAYLOAD_MD5 = hashlib.md5(PAYLOAD).hexdigest()


def write(path: pathlib.Path, text: str, mode: int | None = None) -> None:
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)


@unittest.skipUnless(NEXTFLOW, "Nextflow is not available")
class NextflowUrlBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="stage-g-nextflow-url-")
        self.root = pathlib.Path(self.temporary.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "wget.log"
        self.pwned = self.root / "PWNED"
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

    def workflow(self, name: str, body: str) -> pathlib.Path:
        path = self.root / name
        write(path, "nextflow.enable.dsl=2\n"
                    f"include {{ SRA_FASTQ_FTP }} from '{MODULE}'\n"
                    "workflow {\n"
                    "  ch = Channel.of(\n"
                    f"    {body}\n"
                    "  )\n"
                    "  SRA_FASTQ_FTP(ch)\n"
                    "}\n")
        return path

    def run_workflow(self, workflow: pathlib.Path, log: pathlib.Path) -> subprocess.CompletedProcess:
        environment = dict(os.environ)
        environment["PATH"] = str(self.bin) + os.pathsep + environment.get("PATH", "")
        environment["G6_WGET_LOG"] = str(log)
        environment["NXF_HOME"] = str(self.root / "nxf-home")
        environment["NXF_ANSI_LOG"] = "false"
        return subprocess.run(
            [NEXTFLOW, "-c", str(self.root / "nextflow.config"), "run", str(workflow),
             "-work-dir", str(self.root / (workflow.stem + "-work"))],
            cwd=self.root, env=environment, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=120, check=False,
        )

    def command_scripts(self, workflow: pathlib.Path) -> list[str]:
        return [path.read_text(encoding="utf-8") for path in
                (self.root / (workflow.stem + "-work")).rglob(".command.sh")]

    def test_valid_single_and_paired_and_malicious_url(self):
        single = self.workflow("single.nf", (
            "[ [id:'SRX000001_SRR000001', single_end:true, md5_1:'" + PAYLOAD_MD5 + "'], "
            "['https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/001/SRR000001/SRR000001.fastq.gz'] ]"
        ))
        result = self.run_workflow(single, self.log)
        self.assertEqual(result.returncode, 0, result.stdout)
        scripts = self.command_scripts(single)
        self.assertEqual(len(scripts), 1)
        self.assertIn("validate_ena_url", scripts[0])
        self.assertIn("-- \"$url_1_value\"", scripts[0])
        self.assertIn("https://ftp.sra.ebi.ac.uk/", self.log.read_text(encoding="utf-8"))

        paired_log = self.root / "wget-paired.log"
        paired = self.workflow("paired.nf", (
            "[ [id:'SRX000002_SRR000002', single_end:false, md5_1:'" + PAYLOAD_MD5 +
            "', md5_2:'" + PAYLOAD_MD5 + "'], "
            "['https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_1.fastq.gz', "
            "'https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/002/SRR000002/SRR000002_2.fastq.gz'] ]"
        ))
        result = self.run_workflow(paired, paired_log)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(paired_log.read_text(encoding="utf-8").count("https://ftp.sra.ebi.ac.uk/"), 2)
        paired_scripts = self.command_scripts(paired)
        self.assertEqual(len(paired_scripts), 1)
        self.assertIn("_1.fastq.gz", paired_scripts[0])
        self.assertIn("_2.fastq.gz", paired_scripts[0])

        malicious_log = self.root / "wget-malicious.log"
        malicious = self.workflow("malicious.nf", (
            "[ [id:'SRX000003_SRR000003', single_end:true, md5_1:'" + PAYLOAD_MD5 + "'], "
            "['https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR000/003/SRR000003/SRR000003$(touch "
            + str(self.pwned) + ").fastq.gz'] ]"
        ))
        result = self.run_workflow(malicious, malicious_log)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsafe ENA FASTQ URL", result.stdout)
        self.assertFalse(malicious_log.exists(), "wget must not be invoked for an unsafe URL")
        self.assertFalse(self.pwned.exists(), "command substitution must not execute")
        scripts = self.command_scripts(malicious)
        self.assertEqual(len(scripts), 1)
        self.assertIn("url_1_value='https://ftp.sra.ebi.ac.uk/", scripts[0])
        self.assertIn("$(touch ", scripts[0])
        self.assertLess(scripts[0].index("validate_ena_url \"$url_1_value\""),
                        scripts[0].index("wget \\"))


if __name__ == "__main__":
    unittest.main()
