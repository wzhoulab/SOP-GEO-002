args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
Sys.setenv(SOP_GEO_002_ROOT = root)
source(file.path(root, "SOP_GEO_002_v1.6.0.R"))
Sys.unsetenv("SOP_GEO_002_ROOT")

expect_error <- function(expression) {
  failed <- FALSE
  tryCatch(force(expression), error = function(e) failed <<- TRUE)
  if (!failed) stop("Expected an error but expression succeeded")
}

stopifnot(
  identical(parse_cli(c("GSE148465"))$mode, "ordinary"),
  identical(parse_cli(c("GSE148465"))$gse, "GSE148465"),
  identical(parse_cli(c("GSE148465", "--resume"))$mode, "resume"),
  identical(parse_cli(c("--resume"))$mode, "resume"),
  identical(parse_cli(c("GSE148465", "--doctor"))$mode, "doctor"),
  identical(parse_cli(c("--doctor"))$mode, "doctor"),
  identical(normalize_gse_accession("GSE148465"), "GSE148465")
)
for (bad in list(character(), c("GSE1", "GSE2"), c("gse1"), c("--gse", "GSE1"), c("GSE1", "--execute-download"), c("--resume", "--doctor"))) {
  expect_error(parse_cli(bad))
}
expect_error(normalize_gse_accession("gse148465"))

home <- tempfile("sopgeo-v07-home-"); dir.create(home)
other <- tempfile("sopgeo-v07-other-"); dir.create(other)
on.exit(unlink(c(home, other), recursive = TRUE, force = TRUE), add = TRUE)
stopifnot(check_home_directory(home, home)$allowed, !check_home_directory(other, home)$allowed)
stopifnot(grepl("Lab_Project/Public_GEO_RNAseq_FASTQ$", product_parent(home)))

outputs <- character()
responses <- c("", "yes", "P")
index <- 0L
fake_input <- function(prompt) {
  index <<- index + 1L
  responses[[index]]
}
fake_output <- function(value) outputs <<- c(outputs, value)
stopifnot(identical(prompt_authorization(fake_input, fake_output), "PROCEED"))
stopifnot(any(grepl("Proceed \\[P\\]", outputs)), any(grepl("Rejected authorization", outputs)))

paths <- new_invocation_paths(home, "GSE1")
writeLines("owned", file.path(paths$candidate, "owned.txt"))
writeLines("owned", file.path(paths$work, "owned.txt"))
cleanup_invocation_paths(paths)
stopifnot(!dir.exists(paths$candidate), !dir.exists(paths$work))

# Cleanup requires the exact current root and marker; same-pattern neighbors
# and a symlink alias cannot authorize deletion.
paths <- new_invocation_paths(home, "GSE1")
foreign <- file.path(home, ".GSE1.candidate.foreign")
dir.create(file.path(foreign, "work"), recursive = TRUE)
writeLines("foreign", file.path(foreign, "sentinel"))
foreign_paths <- paths
foreign_paths$candidate <- foreign
foreign_paths$work <- file.path(foreign, "work")
expect_error(cleanup_invocation_paths(foreign_paths))
stopifnot(file.exists(file.path(foreign, "sentinel")))
unlink(foreign, recursive = TRUE, force = TRUE)

# A current-shaped root with a foreign ownership identifier is also refused.
foreign_marker <- new_invocation_paths(home, "GSE1")
writeLines(c(
  "schema=SOP_GEO_002_PREAUTH_OWNERSHIP_V0.7",
  "gse_accession=GSE1",
  paste0("candidate=", foreign_marker$candidate),
  "run_identifier=foreign-ownership"
), foreign_marker$ownership_marker, useBytes = TRUE)
expect_error(cleanup_invocation_paths(foreign_marker))
stopifnot(dir.exists(foreign_marker$candidate), dir.exists(foreign_marker$work))
writeLines(c(
  "schema=SOP_GEO_002_PREAUTH_OWNERSHIP_V0.7",
  "gse_accession=GSE1",
  paste0("candidate=", foreign_marker$candidate),
  paste0("run_identifier=", foreign_marker$invocation_id)
), foreign_marker$ownership_marker, useBytes = TRUE)
cleanup_invocation_paths(foreign_marker)

historical <- file.path(home, ".GSE1.candidate.historical")
dir.create(historical)
writeLines("historical", file.path(historical, "sentinel"))
alias <- file.path(home, ".GSE1.candidate.alias")
file.symlink(historical, alias)
alias_paths <- paths
alias_paths$candidate <- alias
alias_paths$work <- file.path(alias, "work")
expect_error(cleanup_invocation_paths(alias_paths))
stopifnot(file.exists(file.path(historical, "sentinel")))
unlink(alias, force = TRUE); unlink(historical, recursive = TRUE, force = TRUE)

external <- file.path(home, "external-sentinel")
writeLines("external", external)
internal <- new_invocation_paths(home, "GSE1")
file.symlink(external, file.path(internal$candidate, "internal-link"))
cleanup_invocation_paths(internal)
stopifnot(file.exists(external), readLines(external, warn = FALSE) == "external")
unlink(external, force = TRUE)

unsafe <- paths
unsafe$candidate <- "/"
unsafe$work <- "/work"
expect_error(cleanup_invocation_paths(unsafe))

# Production-shaped routine fixture: the launcher is copied outside the
# repository and receives a fake offline GEO discovery plus fake Python
# resolver/validator/delivery executables.  This exercises the actual main()
# handoff and its side-effect ordering without network or acquisition.
fixture_project <- tempfile("sopgeo-v07-project-")
dir.create(file.path(fixture_project, "R"), recursive = TRUE)
invisible(file.copy(file.path(root, "SOP_GEO_002_v1.6.0.R"), fixture_project))
invisible(file.copy(file.path(root, "VERSION"), fixture_project))
invisible(file.copy(file.path(root, "R", "runtime_compat.R"), file.path(fixture_project, "R")))
writeLines("discover_geo <- function(gse, outdir) { dir.create(outdir, recursive = TRUE, showWarnings = FALSE); list(summary = data.frame(run_result = 'SUCCESS', stringsAsFactors = FALSE)) }", file.path(fixture_project, "R", "geo_discovery.R"))
writeLines("invisible(NULL)", file.path(fixture_project, "R", "eligibility.R"))
bin <- file.path(fixture_project, "bin"); dir.create(bin)
tool <- file.path(fixture_project, "tool"); dir.create(tool)
log <- file.path(fixture_project, "calls.log")
fake_python <- file.path(bin, "python3")
writeLines(c(
  "#!/bin/sh",
  "set -eu",
  "printf '%s\\n' \"$*\" >> \"$SOP_GEO_002_TEST_LOG\"",
  "case \"$*\" in",
  "  -c*) exit 1;;",
  "  *resolve_identity.py*)",
  "    if [ \"${SOP_GEO_002_TEST_MODE:-}\" = \"resolver-failure\" ]; then exit 1; fi",
  "    outdir=",
  "    while [ \"$#\" -gt 0 ]; do case \"$1\" in --outdir) outdir=\"$2\"; shift 2;; *) shift;; esac; done",
  "    IFS= read -r selection || true",
  "    if [ \"$selection\" = \"Quit\" ] || [ \"$selection\" = \"Q\" ]; then exit 3; fi",
  "    mkdir -p \"$outdir\"",
  "    printf 'selection_mode\\tselected_gsm_count\\tapproved_srr_count\\tlayout_summary\\nALL\\t1\\t1\\tSINGLE=1\\n' > \"$outdir/identity_summary.tsv\"",
  "    printf 'SRR1\\n' > \"$outdir/approved_srrs.txt\"",
  "    exit 0;;",
  "  *validate_phase_ii_metadata.py*)",
  "    validation=",
  "    while [ \"$#\" -gt 0 ]; do case \"$1\" in --validation-root) validation=\"$2\"; shift 2;; *) shift;; esac; done",
  "    mkdir -p \"$validation\"",
  "    printf 'expected_bytes\\n' > \"$validation/expected_artifacts.tsv\"",
  "    exit 0;;",
  "  *deliver.py*)",
  "    if [ \"${SOP_GEO_002_TEST_MODE:-}\" = \"delivery-failure\" ]; then exit 1; fi",
  "    candidate= formal=",
  "    while [ \"$#\" -gt 0 ]; do case \"$1\" in --candidate) candidate=\"$2\"; shift 2;; --formal) formal=\"$2\"; shift 2;; *) shift;; esac; done",
  "    mv \"$candidate\" \"$formal\"",
  "    exit 0;;",
  "  *) exit 0;;",
  "esac"
), fake_python)
Sys.chmod(fake_python, "0755")
launcher <- file.path(fixture_project, "SOP_GEO_002_v1.6.0.R")
run_launcher <- function(cwd, input, mode = "") {
  previous <- getwd()
  on.exit(setwd(previous), add = TRUE)
  setwd(cwd)
  output <- system2(
    file.path(R.home("bin"), "Rscript"),
    args = c(shQuote(launcher), "GSE1"),
    input = input,
    stdout = TRUE,
    stderr = TRUE,
    env = c(paste0("HOME=", home), paste0("PATH=", bin, ":/usr/bin:/bin"), paste0("SOP_GEO_002_TEST_LOG=", log), paste0("SOP_GEO_002_TOOL_ROOT=", tool), paste0("SOP_GEO_002_TEST_MODE=", mode))
  )
  list(output = output, status = if (is.null(attr(output, "status"))) 0L else as.integer(attr(output, "status")))
}
formal_parent <- product_parent(home)
no_invocation_roots <- function() {
  if (!dir.exists(formal_parent)) return(TRUE)
  !any(grepl("^\\.GSE1\\.(candidate|work)\\.", list.files(formal_parent, all.files = TRUE)))
}
non_home <- suppressWarnings(run_launcher(other, "All\n"))
stopifnot(non_home$status != 0L, !dir.exists(formal_parent), !file.exists(log))
preauth_exception <- run_launcher(home, "All\n", "resolver-failure")
preauth_exception_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(preauth_exception$status != 0L, length(preauth_exception_calls) == 1L, grepl("resolve_identity.py", preauth_exception_calls), no_invocation_roots())
unlink(log, force = TRUE)
selection_quit <- run_launcher(home, "Quit\n")
selection_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(selection_quit$status == 0L, length(selection_calls) == 1L, grepl("resolve_identity.py", selection_calls), no_invocation_roots())
unlink(log, force = TRUE)
selection_q <- run_launcher(home, "Q\n")
selection_q_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(selection_q$status == 0L, length(selection_q_calls) == 1L, grepl("resolve_identity.py", selection_q_calls), no_invocation_roots())
unlink(log, force = TRUE)
auth_quit <- run_launcher(home, "All\nQuit\n")
auth_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(auth_quit$status == 0L, length(auth_calls) == 2L, any(grepl("resolve_identity.py", auth_calls)), any(grepl("validate_phase_ii_metadata.py", auth_calls)), !any(grepl("deliver.py", auth_calls)), no_invocation_roots())
unlink(log, force = TRUE)
auth_q <- run_launcher(home, "All\nQ\n")
auth_q_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(auth_q$status == 0L, length(auth_q_calls) == 2L, any(grepl("resolve_identity.py", auth_q_calls)), any(grepl("validate_phase_ii_metadata.py", auth_q_calls)), !any(grepl("deliver.py", auth_q_calls)), no_invocation_roots())
unlink(log, force = TRUE)
auth_invalid_q <- run_launcher(home, "All\ninvalid\nQ\n")
auth_invalid_q_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(auth_invalid_q$status == 0L, length(auth_invalid_q_calls) == 2L, any(grepl("validate_phase_ii_metadata.py", auth_invalid_q_calls)), !any(grepl("deliver.py", auth_invalid_q_calls)), no_invocation_roots())
unlink(log, force = TRUE)
auth_eof <- run_launcher(home, "All\n")
auth_eof_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(auth_eof$status != 0L, length(auth_eof_calls) == 2L, any(grepl("validate_phase_ii_metadata.py", auth_eof_calls)), !any(grepl("deliver.py", auth_eof_calls)), no_invocation_roots())
unlink(log, force = TRUE)
proceed <- run_launcher(home, "All\nProceed\n")
proceed_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
stopifnot(proceed$status == 0L, any(grepl("deliver.py", proceed_calls)), any(grepl("--proceed-handoff", proceed_calls)), !any(grepl("--authorized-download", proceed_calls)), no_invocation_roots())
unlink(file.path(formal_parent, "GSE1"), recursive = TRUE, force = TRUE)
unlink(log, force = TRUE)
post_proceed_failure <- run_launcher(home, "All\nP\n", "delivery-failure")
post_proceed_calls <- if (file.exists(log)) readLines(log, warn = FALSE) else character()
retained <- list.files(formal_parent, all.files = TRUE, full.names = TRUE, pattern = "^\\.GSE1\\.candidate\\.")
stopifnot(post_proceed_failure$status != 0L, any(grepl("deliver.py", post_proceed_calls)), length(retained) == 1L, dir.exists(file.path(retained, "work")))
unlink(retained, recursive = TRUE, force = TRUE)
unlink(fixture_project, recursive = TRUE, force = TRUE)

result_root <- tempfile("sopgeo-v07-result-"); dir.create(file.path(result_root, "09_manifest"), recursive = TRUE)
writeLines(c(
  "top_level_result\tdelivery_completeness\tselected_gsm_count\tcomplete_selected_gsm_count\tselected_brs_ready_count\tformal_project_location\tprimary_reason_code\tgse_accession",
  "STOPPED_FOR_REVIEW\tUNRESOLVED\t1\t0\t0\t\tEXPECTED_FACT_CONFLICT\tGSE1"
), file.path(result_root, "09_manifest", "run_summary.tsv"))
writeLines(c(
  "failure_stage\tcheckpoint_stage\tlast_failure_code\tlast_failure_evidence_ref",
  "preflight_state\tPREFLIGHT_STOPPED\tEXPECTED_FACT_CONFLICT\t09_manifest/workflow_manifest.tsv"
), file.path(result_root, "09_manifest", "workflow_manifest.tsv"))
writeLines(c(
  "entity_level\tentity_accession\tparent_gse_accession\tparent_gsm_accession\tparent_srx_accession\tcompleteness",
  "GSE\tGSE1\t\t\t\tUNRESOLVED"
), file.path(result_root, "09_manifest", "delivery_completeness.tsv"))
result_output <- capture.output(emit_final_result(result_root))
stopifnot(any(grepl("Stage: preflight_state", result_output)), any(grepl("Reason: EXPECTED_FACT_CONFLICT", result_output)), any(grepl("Evidence: 09_manifest/workflow_manifest.tsv", result_output)), any(grepl("Next action: Run `SOP-GEO-002 GSE1 --doctor`", result_output)))
unlink(result_root, recursive = TRUE, force = TRUE)

# A stale summary cannot override the canonical completeness record.
conflict_root <- tempfile("sopgeo-v07-conflict-"); dir.create(file.path(conflict_root, "09_manifest"), recursive = TRUE)
writeLines(c(
  "top_level_result\tdelivery_completeness\tselected_gsm_count\tcomplete_selected_gsm_count\tselected_brs_ready_count\tformal_project_location\tprimary_reason_code\tgse_accession",
  "SUCCESS\tCOMPLETE\t1\t1\t1\t/tmp/formal/GSE1\t\tGSE1"
), file.path(conflict_root, "09_manifest", "run_summary.tsv"))
writeLines(c(
  "entity_level\tentity_accession\tparent_gse_accession\tparent_gsm_accession\tparent_srx_accession\tcompleteness",
  "GSE\tGSE1\t\t\t\tPARTIAL"
), file.path(conflict_root, "09_manifest", "delivery_completeness.tsv"))
writeLines(c("failure_stage\tcheckpoint_stage\tlast_failure_code\tlast_failure_evidence_ref", "\t\t\t\t"), file.path(conflict_root, "09_manifest", "workflow_manifest.tsv"))
conflict_output <- capture.output(emit_final_result(conflict_root))
stopifnot(any(grepl("Status: STOPPED_FOR_REVIEW", conflict_output)), any(grepl("Delivery completeness: CANONICAL_RECORD_CONFLICT", conflict_output)), any(grepl("Reason: CANONICAL_WORKFLOW_DISAGREEMENT", conflict_output)), any(grepl("Next action: NO_SAFE_ACTION", conflict_output)))
unlink(conflict_root, recursive = TRUE, force = TRUE)

cat("PASS: v0.7 launcher grammar, Home gate, authorization reprompt, and exact invocation cleanup\n")
