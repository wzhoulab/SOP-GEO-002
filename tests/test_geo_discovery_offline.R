args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
source(file.path(root, "R", "eligibility.R"))
Sys.setenv(SOP_GEO_002_ROOT = root)
source(file.path(root, "SOP_GEO_002_v0.1.0-dev.R"))
Sys.unsetenv("SOP_GEO_002_ROOT")

expect_error <- function(expression) {
  failed <- FALSE
  tryCatch(force(expression), error = function(e) failed <<- TRUE)
  if (!failed) stop("Expected an error but expression succeeded")
}

stopifnot(
  identical(normalize_gse_accession("  gse148465  "), "GSE148465"),
  identical(parse_cli(c("--gse", "GSE148465", "--outdir", "/tmp/example"))$gse, "GSE148465")
)
expect_error(normalize_gse_accession("SRR9984183"))
expect_error(normalize_gse_accession("GSE148465,GSE1"))
expect_error(normalize_gse_accession(""))
expect_error(parse_cli(c("--gse", "GSE148465")))
expect_error(parse_cli(c("--gse", "GSE1", "--gse", "GSE2", "--outdir", "/tmp/example")))

strategy_fields <- list(
  title = "bulk RNA from cultured cells",
  source_name = "cell line",
  sample_type = "SRA",
  molecule = "total RNA",
  library_strategy = c("RNA-Seq", "RNA-Seq"),
  library_source = "transcriptomic",
  library_selection = "cDNA",
  instrument_model = "Illumina HiSeq 2000",
  protocol = "one million cells were seeded; total cellular RNA"
)
repeated_strategy <- assess_eligibility(strategy_fields)
stopifnot(
  identical(repeated_strategy$rnaseq_assessment, "POSITIVE"),
  identical(repeated_strategy$eligibility_state, "ELIGIBLE"),
  grepl("RNA-Seq \\| RNA-Seq", repeated_strategy$supporting_evidence)
)

strategy_fields$library_strategy <- c("RNA-Seq", "ChIP-Seq")
conflicting_strategy <- assess_eligibility(strategy_fields)
stopifnot(
  identical(conflicting_strategy$rnaseq_assessment, "CONFLICT"),
  identical(conflicting_strategy$eligibility_state, "REVIEW_REQUIRED"),
  "library_strategy" %in% strsplit(conflicting_strategy$conflicting_evidence_fields, ";", fixed = TRUE)[[1L]],
  grepl("RNA-Seq \\| ChIP-Seq", conflicting_strategy$supporting_evidence)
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
