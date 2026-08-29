# v1.1 host capability probe

v1.1 records capabilities rather than shipping a product-owned toolchain.
The active bundle contains no Conda lock, R/Python/Java runtime, Nextflow
binary or framework JAR, GNU wget binary, MD5 binary, or Conda environment.

The preflight resolves and probes only capabilities reached by the current
call chain:

| Capability | Probe | Recorded fact |
| --- | --- | --- |
| R | `Rscript --version` and declared package load/API probes | version and each actual R library path |
| Python | `python3 --version` and stdlib imports used by the controller | version and resolved executable |
| Java | `java -version` | version and resolved executable |
| Nextflow | `nextflow -version` | version and resolved executable |
| Conda | `conda --version` | version and resolved executable |
| GNU wget | `wget --version` and GNU identity | version and resolved executable |
| MD5 | `md5sum --version` or `md5 -h` | utility and resolved executable |

The WSL development host was observed with Python 3.14.4, R 4.6.1,
GEOquery 2.80.0, Biobase 2.72.0, GNU Wget 1.25.0, and uutils md5sum. Java
and Nextflow were absent from the ordinary PATH at the initial audit. These
values are host evidence, not permanent qualification pins. A host that lacks
a capability receives a specific install/remediation message and GEO-002
does not install or upgrade it.

The workflow environment removes inherited `CONDA_*` and route-changing
`NXF_*` state, places occurrence-local Nextflow/Conda cache paths first, and
keeps the resolved host executable directories first in `PATH`. The active
fetchngs projection is always the local bundle path. No remote GitHub fetch is
performed for formal execution.

Historical v1.0 exact versions and platform-specific lock files are retained
only in Git history and old qualification evidence. They are not v1.1
authority.
