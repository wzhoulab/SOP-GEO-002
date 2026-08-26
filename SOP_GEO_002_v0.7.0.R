#!/usr/bin/env Rscript

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- if (length(script_arg) == 1L) sub("^--file=", "", script_arg) else "."
root_override <- Sys.getenv("SOP_GEO_002_ROOT", unset = "")
project_root <- if (nzchar(root_override)) normalizePath(root_override, mustWork = TRUE) else normalizePath(dirname(script_path), mustWork = TRUE)

source(file.path(project_root, "R", "eligibility.R"), local = FALSE)
source(file.path(project_root, "R", "geo_discovery.R"), local = FALSE)

parse_cli <- function(args) {
  if (!is.character(args)) stop("Internal CLI error: args must be character values", call. = FALSE)
  if ("--doctor" %in% args) {
    if (sum(args == "--doctor") != 1L) stop("--doctor may be provided only once", call. = FALSE)
    remaining <- args[args != "--doctor"]
    if (length(remaining) > 1L || (length(remaining) == 1L && !grepl("^GSE[0-9]+$", remaining[[1L]]))) {
      stop("Usage: SOP-GEO-002 [GSE<number>] --doctor or SOP-GEO-002 --doctor", call. = FALSE)
    }
    return(list(mode = "doctor", gse = if (length(remaining)) remaining[[1L]] else ""))
  }
  if ("--resume" %in% args) {
    if (sum(args == "--resume") != 1L) stop("--resume may be provided only once", call. = FALSE)
    remaining <- args[args != "--resume"]
    if (length(remaining) > 1L || (length(remaining) == 1L && !grepl("^GSE[0-9]+$", remaining[[1L]]))) {
      stop("Usage: SOP-GEO-002 [GSE<number>] --resume or SOP-GEO-002 --resume", call. = FALSE)
    }
    return(list(mode = "resume", gse = if (length(remaining)) remaining[[1L]] else ""))
  }
  if (length(args) != 1L || startsWith(args[[1L]], "-") || !grepl("^GSE[0-9]+$", args[[1L]])) {
    stop("Usage: SOP-GEO-002 GSE<number>", call. = FALSE)
  }
  list(mode = "ordinary", gse = args[[1L]])
}

normalize_gse_accession <- function(value) {
  gse <- trimws(value)
  if (!nzchar(gse) || !grepl("^GSE[0-9]+$", gse)) stop("GSE must be one uppercase accession such as GSE148465", call. = FALSE)
  gse
}

check_home_directory <- function(current_directory = getwd(), home_directory = path.expand("~")) {
  current <- normalizePath(current_directory, winslash = "/", mustWork = TRUE)
  home <- normalizePath(home_directory, winslash = "/", mustWork = TRUE)
  list(allowed = identical(current, home), current_directory = current, home_directory = home)
}

product_parent <- function(home_directory = path.expand("~")) {
  normalizePath(file.path(home_directory, "Lab_Project", "Public_GEO_RNAseq_FASTQ"), winslash = "/", mustWork = FALSE)
}

new_invocation_paths <- function(parent, gse) {
  dir.create(parent, recursive = TRUE, showWarnings = FALSE)
  run_id <- paste0(format(Sys.time(), "%Y%m%dT%H%M%SZ", tz = "UTC"), "-", Sys.getpid())
  candidate <- file.path(parent, paste0(".", gse, ".candidate.", run_id))
  work <- file.path(parent, paste0(".", gse, ".work.", run_id))
  if (file.exists(candidate) || dir.exists(candidate) || file.exists(work) || dir.exists(work)) stop("Could not allocate a unique invocation root", call. = FALSE)
  dir.create(candidate, recursive = TRUE, showWarnings = FALSE)
  dir.create(work, recursive = TRUE, showWarnings = FALSE)
  list(candidate = normalizePath(candidate, winslash = "/", mustWork = TRUE), work = normalizePath(work, winslash = "/", mustWork = TRUE), parent = normalizePath(parent, winslash = "/", mustWork = TRUE), gse = gse)
}

cleanup_invocation_paths <- function(paths) {
  if (is.null(paths)) return(invisible(NULL))
  parent <- normalizePath(paths$parent, winslash = "/", mustWork = FALSE)
  candidate <- normalizePath(paths$candidate, winslash = "/", mustWork = FALSE)
  work <- normalizePath(paths$work, winslash = "/", mustWork = FALSE)
  if (!identical(dirname(candidate), parent) || !identical(dirname(work), parent) || !startsWith(basename(candidate), paste0(".", paths$gse, ".candidate.")) || !startsWith(basename(work), paste0(".", paths$gse, ".work.")) || identical(candidate, parent) || identical(work, parent)) stop("Refusing to clean an unsafe invocation path", call. = FALSE)
  if (dir.exists(candidate) || file.exists(candidate)) unlink(candidate, recursive = TRUE, force = TRUE)
  if (dir.exists(work) || file.exists(work)) unlink(work, recursive = TRUE, force = TRUE)
  if (dir.exists(candidate) || file.exists(candidate) || dir.exists(work) || file.exists(work)) stop("Invocation cleanup did not remove its exact roots", call. = FALSE)
  invisible(NULL)
}

emit_stage <- function(description) message("[STAGE] ", description)

read_one_tsv <- function(path) {
  if (!file.exists(path)) return(data.frame())
  utils::read.delim(path, sep = "\t", quote = "", check.names = FALSE, stringsAsFactors = FALSE)
}

display_acquisition_summary <- function(identity_out, validation_root, gse, formal) {
  identity <- read_one_tsv(file.path(identity_out, "identity_summary.tsv"))
  expected <- read_one_tsv(file.path(validation_root, "expected_artifacts.tsv"))
  value <- function(data, field, fallback = "UNKNOWN") {
    if (nrow(data) == 1L && field %in% names(data) && !is.na(data[[field]][[1L]]) && nzchar(as.character(data[[field]][[1L]]))) as.character(data[[field]][[1L]]) else fallback
  }
  expected_bytes <- if (nrow(expected) && "expected_bytes" %in% names(expected)) sum(as.numeric(expected$expected_bytes), na.rm = TRUE) else "UNKNOWN"
  cat("\nAcquisition summary\n", "GSE: ", gse, "\n", "Selected GSMs: ", value(identity, "selected_gsm_count", "0"), "\n", "Approved SRRs: ", value(identity, "approved_srr_count", "0"), "\n", "Expected FASTQ objects: ", if (nrow(expected)) nrow(expected) else "0", "\n", "Read layout: ", value(identity, "layout_summary"), "\n", "Expected bytes: ", expected_bytes, "\n", "Formal destination: ", formal, "\n", sep = "")
  invisible(NULL)
}

read_authorization_line <- function(prompt) {
  cat(prompt)
  value <- readLines("stdin", n = 1L)
  if (!length(value)) return(NA_character_)
  value[[1L]]
}

prompt_authorization <- function(input_fn = read_authorization_line, output_fn = cat) {
  output_fn("Proceed [P]\nQuit [Q]\n\n")
  repeat {
    response <- tryCatch(input_fn("Authorization: "), error = function(error) NA_character_)
    if (length(response) == 0L || is.na(response)) return("EOF")
    response <- trimws(response)
    if (response %in% c("Proceed", "P")) return("PROCEED")
    if (response %in% c("Quit", "Q")) return("QUIT")
    output_fn("Rejected authorization: enter Proceed, P, Quit, or Q.\n")
  }
}

emit_final_result <- function(root) {
  summary <- read_one_tsv(file.path(root, "09_manifest", "run_summary.tsv"))
  if (!nrow(summary)) summary <- read_one_tsv(file.path(root, "run_summary.tsv"))
  if (nrow(summary) != 1L) return(invisible(NULL))
  workflow <- read_one_tsv(file.path(root, "09_manifest", "workflow_manifest.tsv"))
  value <- function(field, fallback = "UNKNOWN") {
    if (field %in% names(summary) && !is.na(summary[[field]][[1L]]) && nzchar(as.character(summary[[field]][[1L]]))) as.character(summary[[field]][[1L]]) else fallback
  }
  workflow_value <- function(field, fallback = "UNKNOWN") {
    if (nrow(workflow) == 1L && field %in% names(workflow) && !is.na(workflow[[field]][[1L]]) && nzchar(as.character(workflow[[field]][[1L]]))) as.character(workflow[[field]][[1L]]) else fallback
  }
  emit_stage("Final result")
  cat("Status: ", value("top_level_result"), "\n", "Delivery completeness: ", value("delivery_completeness"), "\n", "Selected GSM count: ", value("selected_gsm_count", "0"), "\n", "Complete GSM count: ", value("complete_selected_gsm_count", "0"), "\n", "BRS-ready GSM count: ", value("selected_brs_ready_count", "0"), "\n", "Formal project location: ", value("formal_project_location", "none"), "\n", sep = "")
  if (!identical(value("top_level_result"), "SUCCESS")) {
    stage <- workflow_value("failure_stage", workflow_value("checkpoint_stage"))
    reason <- value("primary_reason_code", workflow_value("last_failure_code"))
    evidence <- workflow_value("last_failure_evidence_ref")
    next_action <- if (value("gse_accession") != "UNKNOWN" && stage != "UNKNOWN") paste0("Run `SOP-GEO-002 ", value("gse_accession"), " --doctor` to inspect retained evidence.") else "NO_SAFE_ACTION"
    cat("Stage: ", stage, "\n", "Reason: ", reason, "\n", "Evidence: ", evidence, "\n", "Next action: ", next_action, "\n", sep = "")
  }
  invisible(NULL)
}

run_resume_or_doctor <- function(args, python, formal_root) {
  home <- check_home_directory()
  if (!home$allowed) stop("Resume and doctor are available only from the canonical home directory; cd ~ and retry.", call. = FALSE)
  if (args$mode == "doctor") {
    doctor <- file.path(project_root, "python", "doctor.py")
    doctor_args <- c(shQuote(doctor), "--formal-root", shQuote(formal_root))
    if (nzchar(args$gse)) doctor_args <- c(doctor_args, "--gse", args$gse)
    return(as.integer(system2(python, args = doctor_args)))
  }
  deliver <- file.path(project_root, "python", "deliver.py")
  resume_args <- c(shQuote(deliver), "--resume", "--formal-root", shQuote(formal_root), "--project-root", shQuote(project_root))
  if (nzchar(args$gse)) resume_args <- c(resume_args, "--gse", args$gse)
  status <- as.integer(system2(python, args = resume_args))
  if (identical(status, 0L) && nzchar(args$gse)) emit_final_result(file.path(formal_root, args$gse))
  status
}

main <- function() {
  args <- parse_cli(commandArgs(trailingOnly = TRUE))
  python <- Sys.which("python3")
  if (!nzchar(python)) stop("Missing required runtime: python3. Install it explicitly before running; this script does not install dependencies.", call. = FALSE)
  home <- check_home_directory()
  if (!home$allowed) stop("SOP-GEO-002 must be run from the canonical home directory; cd ~ and retry.", call. = FALSE)
  formal_root <- product_parent(home$home_directory)
  if (args$mode %in% c("resume", "doctor")) return(run_resume_or_doctor(args, python, formal_root))

  gse <- normalize_gse_accession(args$gse)
  formal <- file.path(formal_root, gse)
  if (file.exists(formal) || dir.exists(formal)) stop("Formal delivery target already exists; refusing overwrite or merge", call. = FALSE)
  paths <- new_invocation_paths(formal_root, gse)
  preauthorization_cleanup <- TRUE
  authorized <- FALSE
  on.exit({ if (preauthorization_cleanup && !authorized) cleanup_invocation_paths(paths) }, add = TRUE)
  identity_out <- file.path(paths$candidate, "01_metadata")

  emit_stage("GEO discovery and eligibility")
  discovery <- discover_geo(gse, identity_out)
  if (!identical(discovery$summary$run_result[[1L]], "SUCCESS")) {
    preauthorization_cleanup <- FALSE
    message("Scientific/product review stop; evidence retained at ", paths$candidate)
    return(2L)
  }

  emit_stage("Identity resolution")
  resolver <- file.path(project_root, "python", "resolve_identity.py")
  resolver_env <- c("SOP_GEO_002_PRODUCT_VERSION=0.7.0", paste0("SOP_GEO_002_FORMAL_ROOT=", formal_root), paste0("SOP_GEO_002_R_VERSION=", as.character(getRversion())), paste0("SOP_GEO_002_GEOQUERY_VERSION=", as.character(utils::packageVersion("GEOquery"))), paste0("SOP_GEO_002_BIOBASE_VERSION=", as.character(utils::packageVersion("Biobase"))))
  status <- as.integer(system2(python, args = c(shQuote(resolver), "--gse", gse, "--outdir", shQuote(identity_out)), env = resolver_env))
  if (identical(status, 3L)) {
    message("Run cancelled; no current-invocation evidence was retained.")
    return(0L)
  }
  if (identical(status, 4L)) {
    message("Input ended before GSM selection; no current-invocation evidence was retained.")
    return(130L)
  }
  if (identical(status, 2L)) {
    preauthorization_cleanup <- FALSE
    message("Identity/selection stopped for review; evidence retained at ", paths$candidate)
    return(2L)
  }
  if (!identical(status, 0L)) stop("Identity resolution failed before acquisition authorization", call. = FALSE)

  identity_summary <- read_one_tsv(file.path(identity_out, "identity_summary.tsv"))
  if (nrow(identity_summary) == 1L && "selection_mode" %in% names(identity_summary) && identical(identity_summary$selection_mode[[1L]], "NONE")) {
    preauthorization_cleanup <- FALSE
    emit_stage("Final result")
    cat("Status: SUCCESS\nDelivery completeness: NOT_EVALUATED\nSelected GSM count: 0\nComplete GSM count: 0\nBRS-ready GSM count: 0\nFormal project location: none\n")
    message("No final ELIGIBLE GSM is selectable; no acquisition state was created. Evidence retained at ", paths$candidate)
    return(0L)
  }

  approved_path <- file.path(identity_out, "approved_srrs.txt")
  validation_root <- file.path(paths$work, "metadata-validation")
  if (file.exists(approved_path)) {
    tool_root <- Sys.getenv("SOP_GEO_002_TOOL_ROOT", unset = "")
    if (!nzchar(tool_root)) stop("SOP_GEO_002_TOOL_ROOT is required for an authorized delivery", call. = FALSE)
    emit_stage("Acquisition preflight")
    validator <- file.path(project_root, "python", "validate_phase_ii_metadata.py")
    metadata_status <- as.integer(system2(python, args = c(shQuote(validator), "--maintainer-metadata-only", "--identity-dir", shQuote(identity_out), "--validation-root", shQuote(validation_root), "--tool-root", shQuote(tool_root)), env = resolver_env))
    if (!identical(metadata_status, 0L)) {
      preauthorization_cleanup <- FALSE
      message("Acquisition preflight stopped before authorization; evidence retained at ", paths$candidate)
      return(if (identical(metadata_status, 2L)) 2L else 1L)
    }
  } else {
    emit_stage("Acquisition preflight")
  }

  display_acquisition_summary(identity_out, validation_root, gse, formal)
  authorization <- prompt_authorization()
  if (identical(authorization, "QUIT")) {
    message("Run cancelled; no current-invocation evidence was retained.")
    return(0L)
  }
  if (identical(authorization, "EOF")) {
    message("Input ended before acquisition authorization; no current-invocation evidence was retained.")
    return(130L)
  }
  authorized <- TRUE

  deliver <- file.path(project_root, "python", "deliver.py")
  delivery_args <- c(shQuote(deliver), "--gse", gse, "--identity-dir", shQuote(identity_out), "--metadata-validation-dir", shQuote(validation_root), "--authorized-download", "--authorization-source", "Proceed", "--candidate", shQuote(paths$candidate), "--work", shQuote(paths$work), "--formal", shQuote(formal), "--project-root", shQuote(project_root))
  delivery_status <- as.integer(system2(python, args = delivery_args, env = resolver_env))
  result_root <- if (dir.exists(formal)) formal else paths$candidate
  if (dir.exists(result_root)) emit_final_result(result_root)
  if (identical(delivery_status, 2L)) {
    message("Delivery stopped for review; occurrence evidence was retained at ", paths$candidate, " and ", paths$work)
    return(2L)
  }
  if (!identical(delivery_status, 0L)) {
    message("Delivery failed; occurrence evidence was retained at ", paths$candidate, " and ", paths$work)
    return(1L)
  }
  invisible(0L)
}

if (sys.nframe() == 0L) {
  exit_status <- main()
  if (!identical(exit_status, 0L)) quit(save = "no", status = exit_status, runLast = FALSE)
}
