args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L || !nzchar(args[1L])) stop("Usage: Rscript tests/test_geo_discovery_live.R <empty-temp-output-root>")

all_args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", all_args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
output_root <- normalizePath(args[1L], mustWork = FALSE)
dir.create(output_root, recursive = TRUE, showWarnings = FALSE)
if (length(list.files(output_root, all.files = TRUE, no.. = TRUE))) stop("Live test root must be empty")

`%||%` <- function(x, y) if (is.null(x)) y else x

expected <- sort(readLines(file.path(root, "tests", "fixtures", "GSE148465_expected_gsms.txt"), warn = FALSE))
runs <- file.path(output_root, c("run1", "run2"))

for (run in runs) {
  status <- system2(
    command = file.path(R.home("bin"), "Rscript"),
    args = c(shQuote(file.path(root, "SOP_GEO_002_v0.1.0-dev.R")), "--gse", shQuote(" gse148465 "), "--outdir", shQuote(run)),
    stdout = TRUE,
    stderr = TRUE
  )
  exit <- attr(status, "status") %||% 0L
  if (exit != 0L) stop("Discovery command failed for ", run, ":\n", paste(status, collapse = "\n"))
}

read_tsv <- function(path) utils::read.delim(path, sep = "\t", quote = "\"", check.names = FALSE, stringsAsFactors = FALSE)
samples1 <- read_tsv(file.path(runs[1L], "sample_metadata.tsv"))
samples2 <- read_tsv(file.path(runs[2L], "sample_metadata.tsv"))
summary1 <- read_tsv(file.path(runs[1L], "discovery_summary.tsv"))
evidence1 <- read_tsv(file.path(runs[1L], "metadata_evidence.tsv"))

stopifnot(
  identical(sort(samples1$gsm_accession), expected),
  length(unique(samples1$gsm_accession)) == 4L,
  nrow(samples1) == 4L,
  all(samples1$eligibility_state == "ELIGIBLE"),
  all(samples1$bulk_assessment == "POSITIVE"),
  all(samples1$rnaseq_assessment == "POSITIVE"),
  all(samples1$coverage_assessment == "POSITIVE"),
  all(samples1$short_read_assessment == "POSITIVE"),
  summary1$series_roster_count == 4L,
  summary1$geoquery_roster_count == 4L,
  summary1$final_roster_count == 4L,
  summary1$series_vs_geoquery_equal,
  summary1$geoquery_vs_final_equal,
  summary1$series_vs_final_equal,
  summary1$eligible_count == 4L,
  summary1$run_result == "SUCCESS",
  identical(samples1, samples2),
  any(duplicated(evidence1[c("gsm_accession", "field_name")])),
  all(c("!Sample_characteristics_ch1", "!Sample_relation") %in% evidence1$field_name)
)

forbidden <- list.files(output_root, recursive = TRUE, full.names = TRUE, all.files = TRUE)
if (any(grepl("\\.(fastq|fq)(\\.gz)?$|\\.sra$", forbidden, ignore.case = TRUE))) stop("Sequencing file detected")
if (any(grepl("series_matrix|WeightedCount|suppl", forbidden, ignore.case = TRUE))) stop("Processed matrix or supplementary file detected")

cat("PASS: GSE148465 live discovery repeated twice with identical roster and eligibility\n")
