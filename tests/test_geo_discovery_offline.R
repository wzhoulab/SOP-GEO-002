args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
source(file.path(root, "R", "eligibility.R"))
Sys.setenv(SOP_GEO_002_ROOT = root)
source(file.path(root, "SOP_GEO_002_v1.6.0.R"))
Sys.unsetenv("SOP_GEO_002_ROOT")

expect_error <- function(expression) {
  failed <- FALSE
  tryCatch(force(expression), error = function(e) failed <<- TRUE)
  if (!failed) stop("Expected an error but expression succeeded")
}

stopifnot(identical(normalize_gse_accession("GSE148465"), "GSE148465"))
expect_error(normalize_gse_accession("  gse148465  "))
stopifnot(identical(parse_cli(c("GSE148465"))$gse, "GSE148465"))
expect_error(normalize_gse_accession("SRR9984183"))
expect_error(normalize_gse_accession("GSE148465,GSE1"))
expect_error(normalize_gse_accession(""))
expect_error(parse_cli(character()))
expect_error(parse_cli(c("GSE148465", "GSE2")))
expect_error(parse_cli(c("--gse", "GSE148465", "--outdir", "/tmp/example")))

strategy_fields <- list(
  title = "bulk RNA-seq from cultured cells",
  source_name = "cell line",
  sample_type = "SRA",
  molecule = "total RNA",
  library_strategy = c("RNA-Seq", "RNA-Seq"),
  library_source = "transcriptomic",
  library_selection = "cDNA",
  instrument_model = "Illumina HiSeq 2000",
  protocol = "Cells were harvested and total RNA was extracted. Poly(A) RNA was purified and cDNA libraries were constructed."
)
repeated_strategy <- assess_eligibility(strategy_fields)
stopifnot(
  identical(repeated_strategy$rnaseq_assessment, "POSITIVE"),
  identical(repeated_strategy$eligibility_state, "ELIGIBLE"),
  identical(repeated_strategy$eligibility_reason_code, "TARGET_ASSAY_CONFIRMED"),
  nzchar(repeated_strategy$eligibility_explanation),
  grepl("RNA-Seq", repeated_strategy$supporting_evidence, fixed = TRUE)
)

strategy_fields$library_strategy <- c("RNA-Seq", "ChIP-Seq")
conflicting_strategy <- assess_eligibility(strategy_fields)
stopifnot(
  identical(conflicting_strategy$rnaseq_assessment, "CONFLICT"),
  identical(conflicting_strategy$eligibility_state, "REVIEW_REQUIRED"),
  identical(conflicting_strategy$eligibility_reason_code, "ELIGIBILITY_EVIDENCE_CONFLICT"),
  "conventional_task" %in% strsplit(conflicting_strategy$conflicting_evidence_fields, ";", fixed = TRUE)[[1L]],
  grepl("ChIP-Seq", conflicting_strategy$supporting_evidence, fixed = TRUE)
)

all_eligible <- aggregate_gse_eligibility(c("ELIGIBLE", "ELIGIBLE"))
mixed_explicit <- aggregate_gse_eligibility(c("ELIGIBLE", "NOT_ELIGIBLE"))
unresolved <- aggregate_gse_eligibility(c("ELIGIBLE", "REVIEW_REQUIRED"))
zero_eligible <- aggregate_gse_eligibility(c("NOT_ELIGIBLE", "NOT_ELIGIBLE"))
stopifnot(
  identical(all_eligible$run_result, "SUCCESS"),
  all_eligible$counts[["ELIGIBLE"]] == 2L,
  identical(mixed_explicit$run_result, "SUCCESS"),
  mixed_explicit$counts[["NOT_ELIGIBLE"]] == 1L,
  identical(unresolved$run_result, "STOPPED_FOR_REVIEW"),
  identical(unresolved$reason_codes, "ELIGIBILITY_REVIEW_REQUIRED"),
  identical(zero_eligible$run_result, "STOPPED_FOR_REVIEW"),
  all(c("NO_ELIGIBLE_GSM", "OUTSIDE_SUPPORTED_ASSAY_SCOPE") %in% zero_eligible$reason_codes)
)

fixture <- utils::read.delim(file.path(root, "tests", "fixtures", "eligibility_cases.tsv"), sep = "\t", quote = "", check.names = FALSE, stringsAsFactors = FALSE)

observed <- vapply(seq_len(nrow(fixture)), function(i) {
  row <- fixture[i, ]
  fields <- list(
    title = row$title,
    source_name = row$source_name,
    sample_type = row$sample_type,
    molecule = row$molecule,
    library_strategy = row$library_strategy,
    library_source = row$library_source,
    library_selection = row$library_selection,
    instrument_model = row$instrument_model,
    protocol = row$protocol
  )
  assess_eligibility(fields, series_context = row$series_summary)$eligibility_state
}, character(1))

if (!identical(observed, fixture$expected_state)) {
  failures <- paste(fixture$case_id[observed != fixture$expected_state], observed[observed != fixture$expected_state], fixture$expected_state[observed != fixture$expected_state], sep = ":", collapse = ", ")
  stop("Offline eligibility failures: ", failures)
}

cat(sprintf("PASS: %d offline eligibility cases\n", nrow(fixture)))
cat("PASS: 2 repeated library strategy cases\n")
cat("PASS: 4 GSE-level eligibility aggregation cases\n")

supplementary <- parse_soft(c(
  "!Series_sample_id = GSM1",
  "!Series_supplementary_file = https://example.org/series.FASTQ.GZ",
  "!Series_supplementary_file = https://example.org/container.tar.gz",
  "^SAMPLE = GSM1",
  "!Sample_supplementary_file = ftp://example.org/sample.fq",
  "!Sample_supplementary_file = ftp://example.org/sample.Fq.Gz",
  "!Sample_relation = SRA:SRX1"
), "GSE1")
stopifnot(nrow(supplementary$supplementary_candidates) == 3L)
stopifnot(all(supplementary$supplementary_candidates$disposition == "DISCOVERY_ONLY"))
stopifnot(any(supplementary$supplementary_candidates$source_level == "series" & supplementary$supplementary_candidates$gsm_accession == ""))
stopifnot(any(supplementary$supplementary_candidates$source_level == "sample" & supplementary$supplementary_candidates$gsm_accession == "GSM1"))
stopifnot(!any(grepl("tar", supplementary$supplementary_candidates$original_url_or_name, ignore.case = TRUE)))
stopifnot(all(supplementary$supplementary_candidates$size == "UNKNOWN"))
cat("PASS: supplementary FASTQ/FQ candidate discovery is direct, case-insensitive, and discovery-only\n")

roster_asymmetry <- resolve_complete_roster(list(
  list(source = "qualified", state = "POSITIVE", complete = TRUE, values = c("GSM1", "GSM2")),
  list(source = "cross-check", state = "EMPTY", complete = FALSE, values = character())
))
stopifnot(roster_asymmetry$state == "CONFIRMED", roster_asymmetry$asymmetry, identical(roster_asymmetry$roster, c("GSM1", "GSM2")))
roster_conflict <- resolve_complete_roster(list(
  list(source = "route1", state = "POSITIVE", complete = TRUE, values = "GSM1"),
  list(source = "route2", state = "POSITIVE", complete = TRUE, values = "GSM2")
))
stopifnot(roster_conflict$state == "REVIEW_REQUIRED", "GEO_COMPLETE_ROSTER_CONFLICT" %in% roster_conflict$reason_codes)
cat("PASS: complete-roster positive proof, asymmetry, and contradictory-route review\n")
