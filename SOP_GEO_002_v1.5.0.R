#!/usr/bin/env Rscript

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- if (length(script_arg) == 1L) sub("^--file=", "", script_arg) else "."
root_override <- Sys.getenv("SOP_GEO_002_ROOT", unset = "")
project_root <- if (nzchar(root_override)) normalizePath(root_override, mustWork = TRUE) else normalizePath(dirname(script_path), mustWork = TRUE)

source(file.path(project_root, "R", "runtime_compat.R"), local = FALSE)
source(file.path(project_root, "R", "eligibility.R"), local = FALSE)
source(file.path(project_root, "R", "geo_discovery.R"), local = FALSE)

parse_cli <- function(args) {
  if (!is.character(args)) stop("Internal CLI error: args must be character values", call. = FALSE)
  if ("--maintain" %in% args) {
    if (sum(args == "--maintain") != 1L || length(args) != 1L) stop("--maintain does not accept a GSE or acquisition argument", call. = FALSE)
    return(list(mode = "maintain", gse = ""))
  }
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
  configured <- Sys.getenv("SOP_GEO_002_FORMAL_ROOT", unset = "")
  path <- if (nzchar(configured)) configured else file.path(home_directory, "Lab_Project", "Public_GEO_RNAseq_FASTQ")
  if (!grepl("^/", path)) stop("Product output root must be an absolute path", call. = FALSE)
  if (file.exists(path) && !dir.exists(path)) stop("Product output root is not a directory", call. = FALSE)
  normalizePath(path, winslash = "/", mustWork = FALSE)
}

new_invocation_paths <- function(parent, gse) {
  dir.create(parent, recursive = TRUE, showWarnings = FALSE)
  parent <- normalizePath(parent, winslash = "/", mustWork = TRUE)
  random_part <- basename(tempfile("sop-geo-invocation-"))
  run_id <- paste0(format(Sys.time(), "%Y%m%dT%H%M%SZ", tz = "UTC"), "-", Sys.getpid(), "-", random_part)
  candidate <- file.path(parent, paste0(".", gse, ".candidate.", run_id))
  if (file.exists(candidate) || dir.exists(candidate)) stop("Could not allocate a unique invocation root", call. = FALSE)
  if (!dir.create(candidate, recursive = FALSE, showWarnings = FALSE)) stop("Could not create the invocation root", call. = FALSE)
  work <- file.path(candidate, "work")
  if (!dir.create(work, recursive = FALSE, showWarnings = FALSE)) {
    unlink(candidate, recursive = TRUE, force = TRUE)
    stop("Could not create the invocation work root", call. = FALSE)
  }
  paths <- list(candidate = normalizePath(candidate, winslash = "/", mustWork = TRUE),
                work = normalizePath(work, winslash = "/", mustWork = TRUE), parent = parent,
                gse = gse, invocation_id = run_id,
                ownership_marker = file.path(normalizePath(candidate, winslash = "/", mustWork = TRUE), ".sop_geo_002_invocation_owner"))
  marker_tmp <- paste0(paths$ownership_marker, ".tmp")
  writeLines(c("schema=SOP_GEO_002_PREAUTH_OWNERSHIP_V0.7", paste0("gse_accession=", gse),
               paste0("candidate=", paths$candidate), paste0("run_identifier=", run_id)), marker_tmp, useBytes = TRUE)
  if (!file.rename(marker_tmp, paths$ownership_marker)) {
    unlink(marker_tmp, force = TRUE)
    unlink(paths$candidate, recursive = TRUE, force = TRUE)
    stop("Could not establish invocation ownership", call. = FALSE)
  }
  paths
}

is_symlink_path <- function(path) {
  value <- Sys.readlink(path)
  is.character(value) && length(value) == 1L && nzchar(value)
}

cleanup_invocation_paths <- function(paths) {
  if (is.null(paths) || !all(c("parent", "candidate", "work", "gse", "invocation_id") %in% names(paths))) stop("Refusing to clean an unproven invocation path", call. = FALSE)
  raw_parent <- as.character(paths$parent); raw_candidate <- as.character(paths$candidate); raw_work <- as.character(paths$work)
  if (any(!nzchar(c(raw_parent, raw_candidate, raw_work, as.character(paths$gse), as.character(paths$invocation_id)))) ||
      any(!grepl("^/", c(raw_parent, raw_candidate, raw_work))) ||
      any(grepl("(^|/)(\\.{1,2})(/|$)", c(raw_parent, raw_candidate, raw_work))) ||
      any(grepl("[*?\\[\\]]", c(raw_parent, raw_candidate, raw_work)))) stop("Refusing to clean an unsafe invocation path", call. = FALSE)
  if (is_symlink_path(raw_parent) || is_symlink_path(raw_candidate) || is_symlink_path(raw_work)) stop("Refusing to clean a symlink invocation path", call. = FALSE)
  if (!dir.exists(raw_parent) || !dir.exists(raw_candidate) || !dir.exists(raw_work)) stop("Refusing to clean a missing invocation root", call. = FALSE)
  parent <- normalizePath(raw_parent, winslash = "/", mustWork = TRUE)
  candidate <- normalizePath(raw_candidate, winslash = "/", mustWork = TRUE)
  work <- normalizePath(raw_work, winslash = "/", mustWork = TRUE)
  expected_name <- paste0(".", paths$gse, ".candidate.", paths$invocation_id)
  if (!identical(dirname(candidate), parent) || !identical(basename(candidate), expected_name) ||
      !identical(work, file.path(candidate, "work")) || identical(candidate, parent)) stop("Refusing to clean an unsafe invocation path", call. = FALSE)
  marker <- file.path(candidate, ".sop_geo_002_invocation_owner")
  if (is_symlink_path(marker) || !file.exists(marker) || !isTRUE(file.info(marker)$isdir == FALSE)) stop("Refusing to clean an unowned invocation root", call. = FALSE)
  expected_marker <- c("schema=SOP_GEO_002_PREAUTH_OWNERSHIP_V0.7", paste0("gse_accession=", paths$gse), paste0("candidate=", candidate), paste0("run_identifier=", paths$invocation_id))
  observed_marker <- tryCatch(readLines(marker, warn = FALSE), error = function(error) character())
  if (!identical(observed_marker, expected_marker)) stop("Refusing to clean an unowned invocation root", call. = FALSE)
  unlink(candidate, recursive = TRUE, force = TRUE)
  if (dir.exists(candidate) || file.exists(candidate)) stop("Invocation cleanup did not remove its exact root", call. = FALSE)
  invisible(NULL)
}

create_proceed_handoff <- function(paths, gse) {
  handoff <- file.path(paths$candidate, ".proceed_handoff")
  temporary <- paste0(handoff, ".tmp")
  token <- basename(tempfile("sop-geo-proceed-"))
  writeLines(c("schema=SOP_GEO_002_PROCEED_HANDOFF_V0.7", paste0("gse_accession=", gse),
               paste0("candidate=", paths$candidate), paste0("run_identifier=", paths$invocation_id),
               paste0("token=", token)), temporary, useBytes = TRUE)
  if (!file.rename(temporary, handoff)) {
    unlink(temporary, force = TRUE)
    stop("Could not establish Proceed handoff", call. = FALSE)
  }
  handoff
}

durable_checkpoint_exists <- function(python, formal_root, gse, paths) {
  if (!nzchar(python)) return(NA)
  code <- paste0(
    "import sys; sys.path.insert(0, ", shQuote(file.path(project_root, "python")), "); ",
    "try:\n import pathlib\n from snapshot_lifecycle import validate_recovery_manifest, discover_resumable_candidates\nexcept Exception:\n raise SystemExit(3)\n",
    "valid=False\n",
    "try:\n validate_recovery_manifest(", shQuote(paths$candidate), ",", shQuote(formal_root), ",", shQuote(gse), ")\n valid=True\nexcept Exception:\n pass\n",
    "if not valid:\n valid=any(item.get('classification')=='UNFINISHED' and item.get('record',{}).get('row',{}).get('gse_accession','').upper()==", shQuote(gse), " for item in discover_resumable_candidates(", shQuote(formal_root), ",", shQuote(gse), "))\n",
    "raise SystemExit(0 if valid else 1)"
  )
  status <- tryCatch(suppressWarnings(system2(python, args = c("-c", shQuote(code)), env = "PYTHONDONTWRITEBYTECODE=1", stdout = FALSE, stderr = FALSE)), error = function(error) NA_integer_)
  status <- if (is.null(attr(status, "status"))) as.integer(status) else as.integer(attr(status, "status"))
  if (!length(status)) status <- 0L
  if (!length(status) || is.na(status)) return(NA)
  if (status == 0L) TRUE else if (status == 1L) FALSE else NA
}

resumable_target <- function(python, formal_root, gse) {
  if (!nzchar(python)) return("")
  code <- paste0(
    "import sys; sys.path.insert(0, ", shQuote(file.path(project_root, "python")), ")\n",
    "try:\n import snapshot_lifecycle as s\nexcept Exception:\n raise SystemExit(3)\n",
    "gse = ", shQuote(gse), " or None\n",
    "cands = s.discover_resumable_candidates(", shQuote(formal_root), ", gse)\n",
    "sel = s.select_resumable_candidate(cands, gse)\n",
    "if sel.get('status') == 'RESUMABLE':\n print(sel['candidate']['path'])\n",
    "raise SystemExit(0)\n")
  out <- tryCatch(suppressWarnings(system2(python, args = c("-c", shQuote(code)), stdout = TRUE, stderr = FALSE, env = "PYTHONDONTWRITEBYTECODE=1")), error = function(error) character())
  if (length(out)) trimws(out[[1]]) else ""
}

emit_stage <- function(description) message("[STAGE] ", description)

read_one_tsv <- function(path) {
  if (!file.exists(path)) return(data.frame())
  utils::read.delim(path, sep = "\t", quote = "", check.names = FALSE, stringsAsFactors = FALSE)
}

canonical_delivery_projection <- function(root, gse) {
  path <- file.path(root, "09_manifest", "delivery_completeness.tsv")
  if (!file.exists(path)) return(list(valid = FALSE, completeness = "", reason = "CANONICAL_COMPLETENESS_MISSING", path = path))
  data <- tryCatch(read_one_tsv(path), error = function(error) NULL)
  required <- c("entity_level", "entity_accession", "parent_gse_accession", "parent_gsm_accession", "parent_srx_accession", "completeness")
  if (is.null(data) || any(!required %in% names(data))) return(list(valid = FALSE, completeness = "", reason = "CANONICAL_COMPLETENESS_INVALID", path = path))
  gse_rows <- data[data$entity_level == "GSE", , drop = FALSE]
  parent_values <- gse_rows[1L, c("parent_gse_accession", "parent_gsm_accession", "parent_srx_accession"), drop = FALSE]
  parent_nonempty <- any(!is.na(parent_values) & nzchar(as.character(parent_values)))
  if (nrow(gse_rows) != 1L || !identical(as.character(gse_rows$entity_accession[[1L]]), gse) ||
      parent_nonempty ||
      !as.character(gse_rows$completeness[[1L]]) %in% c("NOT_EVALUATED", "COMPLETE", "PARTIAL", "NONE", "UNRESOLVED") ||
      ("gse_accession" %in% names(data) && any(!is.na(data$gse_accession) & nzchar(as.character(data$gse_accession)) & data$gse_accession != gse))) {
    return(list(valid = FALSE, completeness = "", reason = "CANONICAL_COMPLETENESS_INVALID", path = path))
  }
  list(valid = TRUE, completeness = as.character(gse_rows$completeness[[1L]]), reason = "", path = path)
}

display_acquisition_summary <- function(identity_out, validation_root, gse, formal) {
  identity <- read_one_tsv(file.path(identity_out, "identity_summary.tsv"))
  expected <- read_one_tsv(file.path(validation_root, "expected_artifacts.tsv"))
  value <- function(data, field, fallback = "UNKNOWN") {
    if (nrow(data) == 1L && field %in% names(data) && !is.na(data[[field]][[1L]]) && nzchar(as.character(data[[field]][[1L]]))) as.character(data[[field]][[1L]]) else fallback
  }
  expected_bytes <- if (nrow(expected) && "expected_bytes" %in% names(expected)) sum(as.numeric(expected$expected_bytes), na.rm = TRUE) else "UNKNOWN"
  cat("\nAcquisition summary\n", "GSE: ", gse, "\n", "Selected GSMs: ", value(identity, "selected_gsm_count", "0"), "\n", "Approved SRRs: ", value(identity, "approved_srr_count", "0"), "\n", "Expected FASTQ objects: ", if (nrow(expected)) nrow(expected) else "0", "\n", "Read layout: ", value(identity, "layout_summary"), "\n", "Expected bytes: ", expected_bytes, "\n", "Formal destination: ", formal, "\n", sep = "")
  if (identical(value(identity, "approved_srr_count", "0"), "0")) {
    cat("Scientific eligibility does not guarantee public runs or FASTQs. No approved run is available for acquisition. Selected GSMs will still count when delivery completeness is reported.\n")
  }
  invisible(NULL)
}

authorization_stdin_connection <- NULL

read_authorization_line <- function(prompt) {
  cat(prompt)
  if (is.null(authorization_stdin_connection) || !isOpen(authorization_stdin_connection)) {
    authorization_stdin_connection <<- file("stdin", open = "r")
  }
  value <- readLines(authorization_stdin_connection, n = 1L)
  if (!length(value)) return(NA_character_)
  value[[1L]]
}

prompt_authorization <- function(input_fn = read_authorization_line, output_fn = cat) {
  output_fn("Proceed [P] / Quit [Q]\n")
  repeat {
    response <- tryCatch(input_fn("Authorization: "), error = function(error) NA_character_)
    if (length(response) == 0L || is.na(response)) return("EOF")
    response <- tolower(trimws(response))
    if (response %in% c("p", "proceed")) return("PROCEED")
    if (response %in% c("q", "quit")) return("QUIT")
    output_fn("Rejected authorization: enter P (Proceed) or Q (Quit).\n")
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
  display_status <- value("top_level_result")
  display_completeness <- value("delivery_completeness")
  canonical <- canonical_delivery_projection(root, value("gse_accession"))
  canonical_conflict <- display_completeness != "NOT_EVALUATED" && (!canonical$valid || !identical(canonical$completeness, display_completeness))
  if (canonical_conflict) {
    display_status <- "STOPPED_FOR_REVIEW"
    display_completeness <- "CANONICAL_RECORD_CONFLICT"
  }
  emit_stage("Final result...")
  cat("Status: ", display_status, "\n", "Delivery completeness: ", display_completeness, "\n", "Selected GSM count: ", value("selected_gsm_count", "0"), "\n", "Complete GSM count: ", value("complete_selected_gsm_count", "0"), "\n", "BRS-ready GSM count: ", value("selected_brs_ready_count", "0"), "\n", "Formal project location: ", value("formal_project_location", "none"), "\n", sep = "")
  location <- value("formal_project_location", "none")
  if (identical(display_status, "SUCCESS")) {
    if (identical(display_completeness, "NONE")) {
      cat("[SUCCESS] SOP-GEO-002 completed; no usable FASTQ deliverable was published (delivery completeness NONE).\n")
    } else if (identical(display_completeness, "PARTIAL")) {
      cat("[SUCCESS] SOP-GEO-002 completed with a PARTIAL delivery; accepted complete units are usable and some selected scope was withheld.\n")
    } else {
      cat("[SUCCESS] SOP-GEO-002 completed.\n")
    }
    if (!identical(location, "none")) cat("Results: ", location, "\n", sep = "")
    if (!identical(location, "none") && file.exists(file.path(location, "README.md"))) {
      cat("Run report: ", file.path(location, "README.md"), "\n", sep = "")
    }
  } else {
    stage <- workflow_value("failure_stage", workflow_value("checkpoint_stage"))
    reason <- value("primary_reason_code", workflow_value("last_failure_code"))
    evidence <- workflow_value("last_failure_evidence_ref")
    if (identical(evidence, "UNKNOWN")) evidence <- root
    if (canonical_conflict) {
      stage <- "final_result"
      reason <- if (canonical$valid) "CANONICAL_WORKFLOW_DISAGREEMENT" else canonical$reason
      evidence <- canonical$path
      next_action <- "NO_SAFE_ACTION"
    } else {
      next_action <- if (value("gse_accession") != "UNKNOWN" && stage != "UNKNOWN") paste0("Run `SOP-GEO-002 ", value("gse_accession"), " --doctor` to inspect retained evidence.") else "NO_SAFE_ACTION"
    }
    cat("[FAIL] SOP-GEO-002 stopped during ", stage, ".\n", sep = "")
    cat("Stage: ", stage, "\n", sep = "")
    cat("Reason: ", reason, "\n", sep = "")
    cat("Evidence: ", evidence, "\n", sep = "")
    cat("Next action: ", next_action, "\n", sep = "")
    if (value("gse_accession") != "UNKNOWN") {
      cat("For more information, run from Home:\n  cd ~\n  SOP-GEO-002 ", value("gse_accession"), " --doctor\n", sep = "")
    }
  }
  invisible(NULL)
}

emit_early_stop <- function(gse, stage, reason, evidence) {
  if (!nzchar(reason)) reason <- "UNKNOWN"
  cat("[FAIL] SOP-GEO-002 stopped during ", stage, ".\n", sep = "")
  cat("Stage: ", stage, "\n", sep = "")
  cat("Reason: ", reason, "\n", sep = "")
  cat("Evidence: ", evidence, "\n", sep = "")
  cat("Next action: Run `SOP-GEO-002 ", gse, " --doctor` to inspect retained evidence.\n", sep = "")
  cat("For more information, run from Home:\n  cd ~\n  SOP-GEO-002 ", gse, " --doctor\n", sep = "")
}

gse_from_path <- function(path) {
  match <- regmatches(path, regexpr("GSE[0-9]+", path))
  if (length(match)) match else ""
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
  target <- resumable_target(python, formal_root, args$gse)
  if (nzchar(target)) {
    cat("Action: resume the retained unfinished occurrence\n")
    cat("Dataset: ", if (nzchar(args$gse)) args$gse else "(selected by the retained occurrence)", "\n", sep = "")
    cat("Output root: ", formal_root, "\n", sep = "")
    cat("Proposed work: continue from the recorded recovery checkpoint; no new scientific selection\n")
    authorization <- prompt_authorization()
    if (identical(authorization, "QUIT")) {
      message("Run cancelled; the recovery action was not started.")
      return(0L)
    }
    if (identical(authorization, "EOF")) {
      message("Input ended before recovery authorization; the recovery action was not started.")
      return(130L)
    }
  }
  resume_args <- c(shQuote(deliver), "--resume", "--formal-root", shQuote(formal_root), "--project-root", shQuote(project_root))
  if (nzchar(args$gse)) resume_args <- c(resume_args, "--gse", args$gse)
  status <- as.integer(system2(python, args = resume_args))
  resolved_gse <- if (nzchar(args$gse)) toupper(args$gse) else gse_from_path(target)
  result_root <- ""
  if (identical(status, 0L)) {
    # Success: render the delivered result for this invocation.
    if (nzchar(resolved_gse)) {
      formal_candidate <- file.path(formal_root, resolved_gse)
      if (dir.exists(formal_candidate)) result_root <- formal_candidate
    }
    if (!nzchar(result_root) && nzchar(target) && dir.exists(target)) result_root <- target
  } else if (nzchar(target) && dir.exists(target)) {
    # Failure/stop: render only this occurrence's retained result, never an
    # unrelated existing formal summary.
    result_root <- target
  }
  has_summary <- nzchar(result_root) && file.exists(file.path(result_root, "09_manifest", "run_summary.tsv"))
  if (has_summary) {
    emit_final_result(result_root)
  } else if (identical(status, 2L)) {
    message("No resumable occurrence was found; no recovery action was taken.")
  } else if (!identical(status, 0L)) {
    emit_early_stop(if (nzchar(resolved_gse)) resolved_gse else "GSE", "recovery", "RECOVERY_FAILED", formal_root)
  }
  status
}

main <- function() {
  args <- parse_cli(commandArgs(trailingOnly = TRUE))
  python <- Sys.which("python3")
  if (!nzchar(python)) stop("Missing required runtime: python3. Install it explicitly before running; this script does not install dependencies.", call. = FALSE)
  if (args$mode == "maintain") {
    maintenance_root <- Sys.getenv("SOP_GEO_002_MAINTENANCE_ROOT", unset = file.path(tempdir(), "sop-geo-002-maintain"))
    report <- file.path(maintenance_root, "r_packages.tsv")
    status <- sop_geo_002_ensure_packages(project_root, maintenance = TRUE, report_path = report)
    cat("R_PACKAGE_MAINTENANCE=PASS\n")
    utils::write.table(status, stdout(), sep = "\t", quote = FALSE, row.names = FALSE, eol = "\n")
    return(0L)
  }
  home <- check_home_directory()
  if (!home$allowed) stop("SOP-GEO-002 must be run from the canonical home directory; cd ~ and retry.", call. = FALSE)
  formal_root <- product_parent(home$home_directory)
  if (args$mode %in% c("resume", "doctor")) return(run_resume_or_doctor(args, python, formal_root))

  gse <- normalize_gse_accession(args$gse)
  formal <- file.path(formal_root, gse)
  if (file.exists(formal) || dir.exists(formal)) stop("Formal delivery target already exists; refusing overwrite or merge", call. = FALSE)
  paths <- new_invocation_paths(formal_root, gse)
  preauthorization_cleanup <- TRUE
  durable_authorization <- FALSE
  on.exit({ if (preauthorization_cleanup && !durable_authorization) cleanup_invocation_paths(paths) }, add = TRUE)
  identity_out <- file.path(paths$candidate, "01_metadata")

  emit_stage("GEO discovery and eligibility...")
  discovery <- discover_geo(gse, identity_out)
  if (!identical(discovery$summary$run_result[[1L]], "SUCCESS")) {
    preauthorization_cleanup <- FALSE
    reason_codes <- if ("reason_codes" %in% names(discovery$summary)) strsplit(as.character(discovery$summary$reason_codes[[1L]]), ";")[[1]] else character()
    reason <- if (length(reason_codes) && nzchar(reason_codes[[1L]])) reason_codes[[1L]] else "DISCOVERY_REVIEW_REQUIRED"
    emit_early_stop(gse, "geo_discovery", reason, paths$candidate)
    message("Scientific/product review stop; evidence retained at ", paths$candidate)
    return(2L)
  }

  emit_stage("Identity resolution...")
  resolver <- file.path(project_root, "python", "resolve_identity.py")
  product_version <- trimws(readLines(file.path(project_root, "VERSION"), n = 1L, warn = FALSE))
  resolver_env <- c("PYTHONDONTWRITEBYTECODE=1", paste0("SOP_GEO_002_PRODUCT_VERSION=", product_version), paste0("SOP_GEO_002_FORMAL_ROOT=", formal_root), paste0("SOP_GEO_002_PROJECT_ROOT=", project_root), paste0("SOP_GEO_002_R_VERSION=", as.character(getRversion())), paste0("SOP_GEO_002_GEOQUERY_VERSION=", as.character(utils::packageVersion("GEOquery"))), paste0("SOP_GEO_002_BIOBASE_VERSION=", as.character(utils::packageVersion("Biobase"))))
  status <- as.integer(system2(python, args = c(shQuote(resolver), "--gse", gse, "--outdir", shQuote(identity_out)), env = resolver_env))
  if (identical(status, 3L)) {
    message("Run cancelled; the formal action was not started.")
    return(0L)
  }
  if (identical(status, 4L)) {
    message("Input ended before GSM selection; no current-invocation evidence was retained.")
    return(130L)
  }
  if (identical(status, 2L)) {
    preauthorization_cleanup <- FALSE
    id_rows <- read_one_tsv(file.path(identity_out, "identity_summary.tsv"))
    id_codes <- if (nrow(id_rows) == 1L && "reason_codes" %in% names(id_rows)) strsplit(as.character(id_rows$reason_codes[[1L]]), ";")[[1]] else character()
    reason <- if (length(id_codes) && nzchar(id_codes[[1L]])) id_codes[[1L]] else "IDENTITY_OR_SELECTION_REVIEW"
    emit_early_stop(gse, "identity_resolution", reason, paths$candidate)
    message("Identity/selection stopped for review; evidence retained at ", paths$candidate)
    return(2L)
  }
  if (!identical(status, 0L)) stop("Identity resolution failed before acquisition authorization", call. = FALSE)

  identity_summary <- read_one_tsv(file.path(identity_out, "identity_summary.tsv"))
  if (nrow(identity_summary) == 1L && "selection_mode" %in% names(identity_summary) && identical(identity_summary$selection_mode[[1L]], "NONE")) {
    preauthorization_cleanup <- FALSE
    emit_stage("Final result...")
    cat("Status: SUCCESS\nDelivery completeness: NOT_EVALUATED\nSelected GSM count: 0\nComplete GSM count: 0\nBRS-ready GSM count: 0\nFormal project location: none\n")
    cat("[SUCCESS] SOP-GEO-002 completed; no final ELIGIBLE GSM is selectable and no acquisition was created.\n")
    message("No final ELIGIBLE GSM is selectable; no acquisition state was created. Evidence retained at ", paths$candidate)
    return(0L)
  }

  approved_path <- file.path(identity_out, "approved_srrs.txt")
  validation_root <- file.path(paths$work, "metadata-validation")
  if (file.exists(approved_path)) {
    emit_stage("Acquisition preflight...")
    validator <- file.path(project_root, "python", "validate_phase_ii_metadata.py")
    metadata_status <- as.integer(system2(python, args = c(shQuote(validator), "--maintainer-metadata-only", "--identity-dir", shQuote(identity_out), "--validation-root", shQuote(validation_root), "--tool-root", shQuote(project_root)), env = resolver_env))
    if (!identical(metadata_status, 0L)) {
      preauthorization_cleanup <- FALSE
      pf_rows <- read_one_tsv(file.path(validation_root, "metadata_validation_summary.tsv"))
      pf_codes <- if (nrow(pf_rows) == 1L && "reason_codes" %in% names(pf_rows)) strsplit(as.character(pf_rows$reason_codes[[1L]]), ";")[[1]] else character()
      reason <- if (length(pf_codes) && nzchar(pf_codes[[1L]])) pf_codes[[1L]] else if (identical(metadata_status, 2L)) "PREFLIGHT_REVIEW" else "PREFLIGHT_FAILED"
      emit_early_stop(gse, "acquisition_preflight", reason, paths$candidate)
      message("Acquisition preflight stopped before authorization; evidence retained at ", paths$candidate)
      return(if (identical(metadata_status, 2L)) 2L else 1L)
    }
  } else {
    emit_stage("Acquisition preflight...")
  }

  display_acquisition_summary(identity_out, validation_root, gse, formal)
  authorization <- prompt_authorization()
  if (identical(authorization, "QUIT")) {
    message("Run cancelled; the formal action was not started.")
    return(0L)
  }
  if (identical(authorization, "EOF")) {
    message("Input ended before acquisition authorization; no current-invocation evidence was retained.")
    return(130L)
  }
  handoff <- create_proceed_handoff(paths, gse)
  # Proceed ends the preauthorization cleanup boundary.  Any later failure is
  # retained at this exact occurrence root for diagnosis; only a validated
  # checkpoint makes it resumable.
  preauthorization_cleanup <- FALSE

  deliver <- file.path(project_root, "python", "deliver.py")
  delivery_args <- c(shQuote(deliver), "--gse", gse, "--identity-dir", shQuote(identity_out), "--metadata-validation-dir", shQuote(validation_root), "--proceed-handoff", shQuote(handoff), "--candidate", shQuote(paths$candidate), "--work", shQuote(paths$work), "--formal", shQuote(formal), "--project-root", shQuote(project_root))
  delivery_status <- as.integer(system2(python, args = delivery_args, env = resolver_env))
  checkpoint_state <- durable_checkpoint_exists(python, formal_root, gse, paths)
  if (isTRUE(checkpoint_state) || (!dir.exists(paths$candidate) && dir.exists(formal))) {
    durable_authorization <- TRUE
    preauthorization_cleanup <- FALSE
  } else if (is.na(checkpoint_state)) {
    # Never delete an occurrence when the existing validator itself could not
    # establish whether the durable boundary was reached.
    preauthorization_cleanup <- FALSE
    message("Could not validate the durable recovery checkpoint; occurrence evidence was retained at ", paths$candidate)
  }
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
