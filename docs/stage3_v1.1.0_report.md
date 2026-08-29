# SOP-GEO-002 v1.1.0 Stage 3 report

Status: PASS — WSL implementation maintenance qualification.

Stage 3 keeps R libraries and the active release outside the bundle. GEOquery
and Biobase remain the declared packages in `config/r_dependencies.tsv`.
Formal execution calls `sop_geo_002_ensure_packages()` with updates disabled:
missing declared packages are installed through the active host BiocManager,
while loadable packages are reused. Namespace, API, version, repository, and
resolved library path are recorded.

`--maintain` is a separate, accession-free mode. It validates the active
manifest and release, runs the current package load/API inventory, runs the
capability/projection/route preflight, and writes a layered maintenance report.
It installs missing declared packages when needed, but does not mutate an
already compatible library during a health run. An operator who explicitly
authorizes package updates may set
`SOP_GEO_002_MAINTAIN_UPGRADE=1`; that request is passed to BiocManager for
declared packages only. The mode never upgrades R, changes the Bioconductor
release line, changes scientific code or formal results, or activates a
candidate fetchngs projection.

## Isolated installation evidence

An archive built from this tree was installed into a temporary HOME using the
host-provided Python 3.9.5, R 4.6.1, Java 21.0.10, Nextflow 25.10.7, a
compatible `date`, GNU Wget, and host MD5 capability. No product-owned runtime
or Conda environment was created. The installed launcher then ran:

```text
SOP-GEO-002 --maintain
```

The isolated run returned 0 and produced `runtime_preflight_status.txt=PASS`.
Its package inventory recorded GEOquery 2.80.0 and Biobase 2.72.0 as
`LOADABLE`, with API probes `PASS` and library paths under the host R library.
The active installed version remained v1.1.0 with the same manifest identity.

## Layered maintenance conclusion

The isolated report recorded the required independent layers:

| Layer | Status | Evidence |
|---|---|---|
| current installation health | PASS | active manifest and package maintenance completed |
| current projection qualification | PASS | fetchngs 1.12.0, commit `8ec2d934f9301c818d961b1e4fdf7fc79610bdc5`, projection SHA `1483fda5b5990bbba7aa38ae4d419ad0e594682850ad24b87bca414a7e36307e` |
| upstream candidate check | UNAVAILABLE | explicitly disabled in the offline maintenance test |
| candidate qualification | NOT_RUN | no candidate was obtained; active projection was not changed |

The candidate-unavailable state leaves the locally verified installation
healthy. A network-enabled maintenance invocation may query only stable
upstream releases and stages any candidate under its occurrence-local cache;
it cannot overwrite or activate the current release.

## Stage conclusion

R dynamic compatibility and `--maintain` behavior are implemented and
qualified on WSL in isolation. Stage 4 integration, final bundle generation,
and Stage 5 handoff remain open.
