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
| Date | `date +%s%3N` with a 10–13 digit result | probe result and resolved executable |
| GNU wget | `wget --version` and GNU identity | version and resolved executable |
| MD5 | `md5sum --version` or `md5 -h` | utility and resolved executable |

The WSL development host was observed with Python 3.14.4, R 4.6.1,
GEOquery 2.80.0, Biobase 2.72.0, GNU Wget 1.25.0, and host MD5. Python 3.14
is incompatible with the original fetchngs helper because its `cgi` module is
absent; preflight reports this rather than selecting or creating another
environment. The Nextflow task-time probe also requires a `date` implementation
whose millisecond result is 10–13 digits. Java and Nextflow were absent from
the ordinary PATH at the initial audit. These values are host evidence, not
permanent qualification pins. A host that lacks a capability receives a
specific install/remediation message and GEO-002 does not install or upgrade
it.

The workflow environment removes inherited `CONDA_*`, route-changing `NXF_*`,
and library-selection state, keeps only an explicitly supplied existing host
`NXF_HOME`, and places the resolved host executable directories first in
`PATH`. A host launcher that needs `NXF_VER` to select an already cached
version may receive the explicit `SOP_GEO_002_NEXTFLOW_VERSION_HINT`; it is
not a bundle pin or download fallback. The active fetchngs projection is
always the local bundle path. No remote GitHub fetch, Conda environment, or
Nextflow cache is created for formal execution.

Historical v1.0 exact versions and platform-specific lock files are retained
only in Git history and old qualification evidence. They are not v1.1
authority.
