#!/usr/bin/env Rscript

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- if (length(script_arg) == 1L) sub("^--file=", "", script_arg) else "."
root_override <- Sys.getenv("SOP_GEO_002_ROOT", unset = "")
project_root <- if (nzchar(root_override)) normalizePath(root_override, mustWork = TRUE) else normalizePath(dirname(script_path), mustWork = TRUE)

source(file.path(project_root, "R", "eligibility.R"), local = FALSE)
source(file.path(project_root, "R", "geo_discovery.R"), local = FALSE)

parse_cli <- function(args) {
  allowed <- c("--gse", "--outdir")
  if (length(args) == 0L || length(args) %% 2L != 0L) {
    stop("Usage: Rscript SOP_GEO_002_v0.1.0-dev.R --gse GSE<number> --outdir <path>", call. = FALSE)
  }
  keys <- args[seq.int(1L, length(args), by = 2L)]
  values <- args[seq.int(2L, length(args), by = 2L)]
  if (any(!keys %in% allowed)) stop("Unknown argument: ", keys[which(!keys %in% allowed)[1L]], call. = FALSE)
  if (anyDuplicated(keys)) stop("Each argument may be provided only once", call. = FALSE)
  parsed <- stats::setNames(as.list(values), sub("^--", "", keys))
  if (!all(c("gse", "outdir") %in% names(parsed))) stop("Both --gse and --outdir are required", call. = FALSE)
  parsed
}

normalize_gse_accession <- function(value) {
  gse <- toupper(trimws(value))
  if (!nzchar(gse) || !grepl("^GSE[0-9]+$", gse)) {
    stop("--gse must contain exactly one valid GSE accession", call. = FALSE)
  }
  gse
}

main <- function() {
  args <- parse_cli(commandArgs(trailingOnly = TRUE))
  gse <- normalize_gse_accession(args$gse)
  outdir <- trimws(args$outdir)
  if (!nzchar(outdir)) stop("--outdir must be a non-empty explicit path", call. = FALSE)

  protected_root <- normalizePath(path.expand("~/Lab_Project/Public_GEO_RNAseq_FASTQ"), mustWork = FALSE)
  requested <- normalizePath(path.expand(outdir), mustWork = FALSE)
  if (identical(requested, protected_root) || startsWith(requested, paste0(protected_root, .Platform$file.sep))) {
    stop("Issue #2 discovery must not write to the formal project output root", call. = FALSE)
  }

  discover_geo(gse, requested)
}

if (sys.nframe() == 0L) main()
