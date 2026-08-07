# Toolchain Probe

## Conclusion

Validation was performed on 2026-08-05. The selected combination is Nextflow `25.10.7`, nf-core/fetchngs `1.12.0` at commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, Java `21.0.10`, and the `conda` profile. It completed metadata-only execution without `NXF_SYNTAX_PARSER` or another syntax-parser override.

This combination is executable but exposes a mandatory adaptation boundary: when given one SRR, fetchngs can expand it to every public run under the same SRX. GEO-002 must therefore compare the execution-time resolved SRR set with the frozen approved SRR set and reject or isolate additions before any download. fetchngs output is execution evidence and cannot define the expected identity set.

No FASTQ, FQ, or SRA file was created by any probe. No GEO control-layer feature was implemented.

## Official version evidence

- Nextflow `26.04.6`: <https://github.com/nextflow-io/nextflow/releases/tag/v26.04.6>
- Nextflow `25.10.7`: <https://github.com/nextflow-io/nextflow/releases/tag/v25.10.7>
- Nextflow `24.10.9`: <https://github.com/nextflow-io/nextflow/releases/tag/v24.10.9>
- fetchngs `1.12.0`: <https://github.com/nf-core/fetchngs/releases/tag/1.12.0>
- fetchngs tag commit: <https://github.com/nf-core/fetchngs/commit/8ec2d934f9301c818d961b1e4fdf7fc79610bdc5>
- fetchngs 1.12.0 usage: <https://github.com/nf-core/fetchngs/blob/1.12.0/docs/usage.md>
- Nextflow Java requirements: <https://www.nextflow.io/docs/latest/install.html#requirements>

The release, tag, and commit facts above were rechecked from the official projects on 2026-08-05. The fetchngs tag is a direct commit tag at `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`.

## Probe environment

- WSL2 kernel: `6.18.33.2-microsoft-standard-WSL2`
- Distribution: Ubuntu 26.04 LTS
- Architecture and CPU: x86_64, 8 logical CPUs, Intel Core Ultra 7 258V
- Bash: `5.3.9(1)-release`
- Java: isolated Conda OpenJDK `21.0.10`
- Conda: `26.5.3`; channel order `conda-forge, bioconda, defaults`
- Containers: Docker, Podman, Apptainer, and Singularity absent
- Existing Nextflow: absent
- Disk at start: approximately 946 GiB available in the repository filesystem and 7.7 GiB in `/tmp`
- Network: HTTPS access to GitHub, Nextflow distribution services, Conda repositories, NCBI, and ENA succeeded during the probes
- Temporary root: `/tmp/sop-geo-002-issue1.cBCiQR`

Ubuntu 26.04 supplied `date` from uutils coreutils `0.8.0`. Its `date +%s%3N` produced a 19-digit value that the tested Nextflow task wrappers rejected. The isolated runtime therefore placed GNU coreutils `9.5` first on `PATH`; it produced the expected 13-digit millisecond timestamp. This is a required condition on this tested host, not a change to the system installation.

The host exposed 15.4 GB of memory while a fetchngs metadata process requested 18 GB. The standard nf-core option `--max_memory 12.GB` was therefore required. `NXF_HOME`, `NXF_CONDA_CACHEDIR`, work directories, outputs, Java, and GNU coreutils were all isolated below the temporary root.

## Candidate matrix

| Nextflow | Parser setting | Probe result | Decision |
| --- | --- | --- | --- |
| `26.04.6` | default | `nextflow info` exit 0; fixed fetchngs `--help` and `--version` exit 1 because the v2 parser rejected `nextflow.config` line 230 | Rejected: does not load the pinned pipeline by default |
| `26.04.6` | `NXF_SYNTAX_PARSER=v1` | fixed fetchngs `--help` exit 0 | Not selected: requires a special compatibility override when an earlier stable version does not |
| `25.10.7` | default | load/help/version exit 0; metadata-only Probes B and C exit 0 after documented host runtime conditions | Selected: newest tested version with complete success and no parser override |
| `24.10.9` | default | load/help/version exit 0; metadata task produced runinfo but wrapper failed with the host uutils timestamp before the runtime condition was identified | Not selected; no reason to prefer it after `25.10.7` passed |

Only three exact Nextflow versions were tested. No edge, development branch, branch HEAD, or unpublished build was used.

## Probe A: load and parameter contract

The launcher was obtained from `https://get.nextflow.io`. The essential commands were:

```bash
export PATH="$PROBE_ROOT/java-env/bin:$PATH"
export NXF_HOME="$PROBE_ROOT/nxf-home-25.10.7"
export NXF_VER=25.10.7
export NXF_CONDA_CACHEDIR="$PROBE_ROOT/conda-cache"
export CONDARC="$PROBE_ROOT/condarc"
unset NXF_SYNTAX_PARSER

$PROBE_ROOT/nextflow info
$PROBE_ROOT/nextflow run nf-core/fetchngs -r 1.12.0 -profile conda --help
$PROBE_ROOT/nextflow run nf-core/fetchngs -r 1.12.0 -profile conda --version
```

All three selected-version commands exited 0. Output identified Nextflow `25.10.7`, OpenJDK `21.0.10`, fetchngs `1.12.0-g8ec2d93`, and revision `8ec2d934f9`. Help confirmed that `--input` is a file containing one database identifier per line, `--outdir` sets the result directory, `--skip_fastq_download` is a boolean metadata-only option, and `-profile conda` is a supported execution profile.

The validation plugin accepts input extensions CSV, TSV, YML, and YAML; a `.txt` path failed before execution with exit 1. The committed `.txt` fixtures preserve the exact accession inputs requested for review. For execution, each was staged unchanged as a one-line `.csv` file.

## Probe B: one public SRR, metadata only

- Submitted run: `SRR9984183`
- Resolved experiment: `SRX6725035`
- Start: `2026-08-05T19:31:15Z`
- End: `2026-08-05T19:31:27Z`
- Exit code: `0`

```bash
$PROBE_ROOT/nextflow run nf-core/fetchngs \
  -r 1.12.0 \
  -profile conda \
  --input "$PROBE_ROOT/ids_single_srr.csv" \
  --outdir "$PROBE_ROOT/probe-b-passing/out" \
  --skip_fastq_download \
  --max_memory 12.GB \
  -work-dir "$PROBE_ROOT/probe-b-passing/work"
```

The log reported `Pipeline completed successfully`. The output contained:

```text
metadata/SRR9984183.runinfo_ftp.tsv
pipeline_info/execution_report_*.html
pipeline_info/execution_timeline_*.html
pipeline_info/execution_trace_*.txt
pipeline_info/nf_core_fetchngs_software_mqc_versions.yml
pipeline_info/params_*.json
pipeline_info/pipeline_dag_*.html
samplesheet/id_mappings.csv
samplesheet/multiqc_config.yml
samplesheet/samplesheet.csv
```

The runinfo and samplesheet contained one row for `SRR9984183` and explicitly recorded `SRX6725035`. URL and checksum metadata were present, but no sequencing artifact was downloaded.

Two bounded setup failures were retained in the temporary evidence: the `.txt` extension was rejected, and the default 18 GB request exceeded available host memory. A later attempt exposed the uutils timestamp incompatibility. The final command above includes the resulting reproducible conditions and exited 0.

## Probe C: approved-set expansion guard

- Submitted run: `SRR13055517`
- Resolved experiment: `SRX9504942`
- Other runs known under the same experiment: `SRR13055518`, `SRR13055519`, `SRR13055520`
- Start: `2026-08-05T19:31:53Z`
- End: `2026-08-05T19:32:06Z`
- Exit code: `0`

```bash
$PROBE_ROOT/nextflow run nf-core/fetchngs \
  -r 1.12.0 \
  -profile conda \
  --input "$PROBE_ROOT/ids_subset_guard.csv" \
  --outdir "$PROBE_ROOT/probe-c/out" \
  --skip_fastq_download \
  --max_memory 12.GB \
  -work-dir "$PROBE_ROOT/probe-c/work"
```

fetchngs expanded the submitted set. The runinfo and samplesheet contained four rows:

```text
SRR13055517  SRX9504942
SRR13055518  SRX9504942
SRR13055519  SRX9504942
SRR13055520  SRX9504942
```

The samplesheet retained separate `run_accession` and `experiment_accession` columns, and the metadata identifier combined experiment and run as `SRX9504942_SRR...`. No files were merged and no SRR granularity was lost in metadata. However, three unsubmitted SRRs were added. A control-layer post-resolution equality check is therefore mandatory before a future non-metadata execution; unexpected additions must be blocked or isolated, never silently approved.

Testing stopped after this result, as required by the scientific contract.

## Limits

The implemented two-stage guard and first live delivery are documented in [Download and delivery](download_delivery.md). This probe remains the historical tool-selection evidence.

The delivery controller now observes and exact-matches the selected versions and loaded fetchngs asset before every new preflight; this does not alter the historical probe results above.

- These probes validate tool loading and metadata-only behavior, not FASTQ delivery.
- The `conda` profile was tested because no container runtime was present. No container profile was tested.
- The committed fixtures are reviewable accession lists, not a user-facing input contract or a control-layer implementation.
- The selected versions do not waive the requirement to use `-r 1.12.0` on every fetchngs invocation.
- At probe time, execution-time expansion was an architecture blocker because this historical probe change did not yet contain the control layer. The current implementation now enforces approved/resolved exact-set equality before download; the historical probe evidence itself is unchanged.
