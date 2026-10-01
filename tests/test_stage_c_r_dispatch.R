#!/usr/bin/env Rscript
# Focused Stage C R-dispatch presentation checks: early stop and final result
# renderers from the actual entry source (main is not executed when sourced).

root <- normalizePath(getwd(), winslash = "/", mustWork = TRUE)
Sys.setenv(SOP_GEO_002_ROOT = root)
suppressWarnings(suppressMessages(source(file.path(root, "SOP_GEO_002_v1.6.0.R"), local = FALSE)))

write_table <- function(path, fields, values) {
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  frame <- as.data.frame(as.list(values), stringsAsFactors = FALSE, check.names = FALSE)
  utils::write.table(frame, path, sep = "\t", quote = FALSE, row.names = FALSE, col.names = TRUE, eol = "\n")
}

# Early stop: discovery/identity/preflight review stops must render [FAIL].
out <- capture.output(emit_early_stop("GSE1", "acquisition_preflight", "PREFLIGHT_FAILED", "/tmp/evidence"))
stopifnot(any(grepl("^\\[FAIL\\] SOP-GEO-002 stopped during acquisition_preflight\\.$", out)))
stopifnot(any(grepl("^Stage: acquisition_preflight$", out)))
stopifnot(any(grepl("^Reason: PREFLIGHT_FAILED$", out)))
stopifnot(any(grepl("SOP-GEO-002 GSE1 --doctor", out)))

# Failed delivery final result from a candidate result root.
failed <- tempfile("sopgeo-r-failed-")
write_table(file.path(failed, "09_manifest", "run_summary.tsv"),
            c("gse_accession", "top_level_result", "primary_reason_code", "delivery_completeness",
              "selected_gsm_count", "complete_selected_gsm_count", "selected_brs_ready_count",
              "formal_project_location", "sop_version"),
            list(gse_accession = "GSE1", top_level_result = "FAILURE", primary_reason_code = "PREFLIGHT_FAILED",
                 delivery_completeness = "NOT_EVALUATED", selected_gsm_count = "1", complete_selected_gsm_count = "0",
                 selected_brs_ready_count = "0", formal_project_location = "none", sop_version = "1.2.0"))
write_table(file.path(failed, "09_manifest", "workflow_manifest.tsv"),
            c("failure_stage", "last_failure_code", "last_failure_evidence_ref"),
            list(failure_stage = "acquisition_preflight", last_failure_code = "PREFLIGHT_FAILED",
                 last_failure_evidence_ref = failed))
out <- capture.output(emit_final_result(failed))
stopifnot(any(grepl("^\\[FAIL\\] SOP-GEO-002 stopped during acquisition_preflight\\.$", out)))
stopifnot(any(grepl("^Reason: PREFLIGHT_FAILED$", out)))
stopifnot(any(grepl("--doctor", out)))

# Successful delivery final result must point to the existing Run README.
ok <- tempfile("sopgeo-r-ok-")
write_table(file.path(ok, "09_manifest", "run_summary.tsv"),
            c("gse_accession", "top_level_result", "primary_reason_code", "delivery_completeness",
              "selected_gsm_count", "complete_selected_gsm_count", "selected_brs_ready_count",
              "formal_project_location", "sop_version"),
            list(gse_accession = "GSE1", top_level_result = "SUCCESS", primary_reason_code = "",
                 delivery_completeness = "COMPLETE", selected_gsm_count = "1", complete_selected_gsm_count = "1",
                 selected_brs_ready_count = "1", formal_project_location = ok, sop_version = "1.2.0"))
writeLines("# run report", file.path(ok, "README.md"))
write_table(file.path(ok, "09_manifest", "delivery_completeness.tsv"),
            c("entity_level", "entity_accession", "parent_gse_accession", "parent_gsm_accession",
              "parent_srx_accession", "completeness"),
            list(entity_level = "GSE", entity_accession = "GSE1", parent_gse_accession = "",
                 parent_gsm_accession = "", parent_srx_accession = "", completeness = "COMPLETE"))
out <- capture.output(emit_final_result(ok))
stopifnot(any(grepl("^\\[SUCCESS\\] SOP-GEO-002 completed\\.$", out)))
stopifnot(any(grepl(paste0("^Results: ", ok, "$"), out)))
stopifnot(any(grepl(paste0("^Run report: ", file.path(ok, "README.md"), "$"), out)))

cat("PASS: Stage C R dispatch early-stop and final-result presentation\n")
