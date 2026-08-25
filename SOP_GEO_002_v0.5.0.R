#!/usr/bin/env Rscript

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- if (length(script_arg) == 1L) sub("^--file=", "", script_arg) else "."
root_override <- Sys.getenv("SOP_GEO_002_ROOT", unset = "")
project_root <- if (nzchar(root_override)) normalizePath(root_override, mustWork = TRUE) else normalizePath(dirname(script_path), mustWork = TRUE)

source(file.path(project_root, "R", "eligibility.R"), local = FALSE)
source(file.path(project_root, "R", "geo_discovery.R"), local = FALSE)

parse_cli <- function(args) {
  execute <- "--execute-download" %in% args
  if (sum(args == "--execute-download") > 1L) stop("--execute-download may be provided only once", call. = FALSE)
  args <- args[args != "--execute-download"]
  allowed <- c("--gse", "--outdir")
  if (length(args) == 0L || length(args) %% 2L != 0L) stop("Usage: Rscript SOP_GEO_002_v0.5.0.R --gse GSE<number> --outdir <path> [--execute-download]", call. = FALSE)
  keys <- args[seq.int(1L, length(args), by = 2L)]
  values <- args[seq.int(2L, length(args), by = 2L)]
  if (any(!keys %in% allowed)) stop("Unknown argument: ", keys[which(!keys %in% allowed)[1L]], call. = FALSE)
  if (anyDuplicated(keys)) stop("Each argument may be provided only once", call. = FALSE)
  parsed <- stats::setNames(as.list(values), sub("^--", "", keys))
  if (!all(c("gse", "outdir") %in% names(parsed))) stop("Both --gse and --outdir are required", call. = FALSE)
  parsed$execute_download <- execute
  parsed
}

normalize_gse_accession <- function(value) {
  gse <- toupper(trimws(value))
  if (!nzchar(gse) || !grepl("^GSE[0-9]+$", gse)) stop("--gse must contain exactly one valid GSE accession", call. = FALSE)
  gse
}

main <- function() {
  args <- parse_cli(commandArgs(trailingOnly = TRUE))
  gse <- normalize_gse_accession(args$gse)
  outdir <- trimws(args$outdir)
  if (!nzchar(outdir)) stop("--outdir must be a non-empty explicit path", call. = FALSE)

  protected_root <- normalizePath(Sys.getenv("SOP_GEO_002_FORMAL_ROOT", unset = "~/Lab_Project/Public_GEO_RNAseq_FASTQ"), mustWork = FALSE)
  requested <- normalizePath(path.expand(outdir), mustWork = FALSE)
  if (!args$execute_download && (identical(requested, protected_root) || startsWith(requested, paste0(protected_root, .Platform$file.sep)))) stop("Issue #2 discovery must not write to the formal project output root", call. = FALSE)

  identity_out <- requested
  candidate <- work <- ""
  if (args$execute_download) {
    if (file.exists(requested) || dir.exists(requested)) stop("Formal delivery target already exists; refusing overwrite or merge", call. = FALSE)
    parent <- dirname(requested)
    dir.create(parent, recursive = TRUE, showWarnings = FALSE)
    run_id <- paste0(format(Sys.time(), "%Y%m%dT%H%M%SZ", tz = "UTC"), "-", Sys.getpid())
    candidate <- file.path(parent, paste0(".", gse, ".candidate.", run_id))
    work <- file.path(parent, paste0(".", gse, ".work.", run_id))
    identity_out <- file.path(work, "identity")
  }

  python <- Sys.which("python3")
  if (!nzchar(python)) stop("Missing required runtime: python3. Install it explicitly before running; this script does not install dependencies.", call. = FALSE)
  summary_writer <- file.path(project_root, "python", "run_summary.py")
  write_summary <- function(root) {
    summary_status <- system2(python, args = c(shQuote(summary_writer), "--root", shQuote(root)))
    if (!identical(summary_status, 0L)) stop("Run Summary generation failed; machine-readable controller facts were retained", call. = FALSE)
  }

  discovery <- discover_geo(gse, identity_out)
  write_summary(identity_out)
  if (!identical(discovery$summary$run_result[[1L]], "SUCCESS")) {
    message("Scientific/product review stop; see discovery_summary.tsv and README.md in ", identity_out)
    return(2L)
  }

  resolver <- file.path(project_root, "python", "resolve_identity.py")
  resolver_env <- c(
    paste0("SOP_GEO_002_PRODUCT_VERSION=0.5.0"),
    paste0("SOP_GEO_002_FORMAL_ROOT=", protected_root),
    paste0("SOP_GEO_002_R_VERSION=", as.character(getRversion())),
    paste0("SOP_GEO_002_GEOQUERY_VERSION=", as.character(utils::packageVersion("GEOquery"))),
    paste0("SOP_GEO_002_BIOBASE_VERSION=", as.character(utils::packageVersion("Biobase")))
  )
  status <- system2(python, args = c(shQuote(resolver), "--gse", gse, "--outdir", shQuote(identity_out)), env = resolver_env)
  if (file.exists(file.path(identity_out, "identity_summary.tsv"))) write_summary(identity_out)
  if (identical(status, 2L)) {
    message("Identity/selection stopped for review; see identity_summary.tsv and README.md in ", identity_out)
    return(2L)
  }
  if (!identical(status, 0L)) stop("Identity resolution failed; acquired source evidence has been retained in --outdir", call. = FALSE)
  if (args$execute_download) {
    deliver <- file.path(project_root, "python", "deliver.py")
    if (!file.exists(file.path(identity_out, "approved_srrs.txt"))) {
      delivery_status <- system2(python, args = c(shQuote(deliver), "--gse", gse, "--identity-dir", shQuote(identity_out), "--metadata-validation-dir", shQuote(identity_out), "--authorized-download", "--candidate", shQuote(candidate), "--work", shQuote(work), "--formal", shQuote(requested), "--project-root", shQuote(project_root)), env = resolver_env)
      if (identical(delivery_status, 2L)) {
        message("Selected population has no conclusive direct FASTQ delivery; review evidence at ", candidate, " ; ", work)
        quit(save = "no", status = 2L, runLast = FALSE)
      }
      if (!identical(delivery_status, 0L)) stop("Metadata-only delivery failed; evidence retained", call. = FALSE)
      return(invisible(0L))
    }
    tool_root <- Sys.getenv("SOP_GEO_002_TOOL_ROOT", unset = "")
    if (!nzchar(tool_root)) stop("SOP_GEO_002_TOOL_ROOT is required for an authorized delivery", call. = FALSE)
    metadata_validation <- file.path(work, "metadata-validation")
    validator <- file.path(project_root, "python", "validate_phase_ii_metadata.py")
    metadata_status <- system2(python, args = c(shQuote(validator), "--maintainer-metadata-only", "--identity-dir", shQuote(identity_out), "--validation-root", shQuote(metadata_validation), "--tool-root", shQuote(tool_root)), env = resolver_env)
    if (!identical(metadata_status, 0L)) stop("Fresh metadata validation did not authorize delivery; evidence retained", call. = FALSE)
    delivery_status <- system2(python, args = c(shQuote(deliver), "--gse", gse, "--identity-dir", shQuote(identity_out), "--metadata-validation-dir", shQuote(metadata_validation), "--authorized-download", "--candidate", shQuote(candidate), "--work", shQuote(work), "--formal", shQuote(requested), "--project-root", shQuote(project_root)), env = resolver_env)
    if (identical(delivery_status, 2L)) {
      message("Delivery stopped for review; candidate and work evidence were retained: ", candidate, " ; ", work)
      quit(save = "no", status = 2L, runLast = FALSE)
    }
    if (!identical(delivery_status, 0L)) stop("Delivery failed; candidate and work evidence were retained", call. = FALSE)
  }
  invisible(0L)
}

if (sys.nframe() == 0L) {
  exit_status <- main()
  if (!identical(exit_status, 0L)) quit(save = "no", status = exit_status, runLast = FALSE)
}
