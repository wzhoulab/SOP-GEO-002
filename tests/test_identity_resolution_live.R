args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L || !nzchar(args[1L])) stop("Usage: Rscript tests/test_identity_resolution_live.R <empty-temp-root>")

all_args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", all_args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
output_root <- normalizePath(args[1L], mustWork = FALSE)
dir.create(output_root, recursive = TRUE, showWarnings = FALSE)
if (length(list.files(output_root, all.files = TRUE, no.. = TRUE))) stop("Live test root must be empty")

source(file.path(root, "R", "eligibility.R"))
source(file.path(root, "R", "geo_discovery.R"))

runs <- file.path(output_root, c("run1", "run2"))
for (run in runs) {
  dir.create(run, recursive = TRUE, showWarnings = FALSE)
  discovery <- discover_geo("GSE148465", run)
  if (discovery$summary$run_result[[1L]] != "SUCCESS") stop("GEO discovery failed for ", run)
  status <- system2(
    command = "python3",
    args = c(shQuote(file.path(root, "python", "resolve_identity.py")), "--gse", "GSE148465", "--outdir", shQuote(run)),
    input = "All\n",
    stdout = TRUE,
    stderr = TRUE
  )
  exit <- attr(status, "status")
  if (!is.null(exit) && exit != 0L) stop("Identity live run failed:\n", paste(status, collapse = "\n"))
}

read_tsv <- function(path) utils::read.delim(path, sep = "\t", quote = "\"", check.names = FALSE, stringsAsFactors = FALSE)
expected_gsm <- c("GSM4472051", "GSM4472052", "GSM4472053", "GSM4472054")
expected_srx <- c("SRX8094592", "SRX8094593", "SRX8094594", "SRX8094595")
expected_srr <- c("SRR11523530", "SRR11523531", "SRR11523532", "SRR11523533")

manifest1 <- read_tsv(file.path(runs[1L], "accession_manifest.tsv"))
manifest2 <- read_tsv(file.path(runs[2L], "accession_manifest.tsv"))
nodes1 <- read_tsv(file.path(runs[1L], "identity_nodes.tsv"))
nodes2 <- read_tsv(file.path(runs[2L], "identity_nodes.tsv"))
edges1 <- read_tsv(file.path(runs[1L], "identity_edges.tsv"))
edges2 <- read_tsv(file.path(runs[2L], "identity_edges.tsv"))
evidence1 <- read_tsv(file.path(runs[1L], "identity_evidence.tsv"))
summary1 <- read_tsv(file.path(runs[1L], "identity_summary.tsv"))
summary2 <- read_tsv(file.path(runs[2L], "identity_summary.tsv"))
approved1 <- readBin(file.path(runs[1L], "approved_srrs.txt"), "raw", n = file.info(file.path(runs[1L], "approved_srrs.txt"))$size)
approved2 <- readBin(file.path(runs[2L], "approved_srrs.txt"), "raw", n = file.info(file.path(runs[2L], "approved_srrs.txt"))$size)
hash1 <- readLines(file.path(runs[1L], "approved_srrs.sha256"), warn = FALSE)
hash2 <- readLines(file.path(runs[2L], "approved_srrs.sha256"), warn = FALSE)
gse_gsm_edges <- edges1[
  edges1$source_object_type == "GSE" & edges1$source_accession == "GSE148465" &
    edges1$relation == "HAS_SAMPLE" & edges1$target_object_type == "GSM",
]
gse_gsm_evidence <- evidence1[
  evidence1$source_system == "GEO" & evidence1$query_accession == "GSE148465" &
    evidence1$record_type == "GSM" & evidence1$field_name == "!Series_sample_id",
]

stopifnot(
  identical(manifest1$gsm_accession, expected_gsm),
  identical(manifest1$srx_accession, expected_srx),
  identical(manifest1$srr_accession, expected_srr),
  all(manifest1$assay_eligibility == "ELIGIBLE"),
  all(manifest1$identity_state == "CONFIRMED"),
    all(manifest1$availability_state == "AVAILABLE"),
  all(manifest1$approval_state == "APPROVED"),
  all(manifest1$gsm_srx_equality == "EQUAL"),
  all(manifest1$sra_ena_srr_equality == "EQUAL"),
  nrow(gse_gsm_edges) == 4L,
  identical(sort(gse_gsm_edges$target_accession), expected_gsm),
  nrow(gse_gsm_evidence) == 4L,
  identical(sort(gse_gsm_evidence$record_accession), expected_gsm),
  all(nzchar(nodes1$supporting_source)),
  all(nzchar(nodes1$reason_code[nodes1$resolution_state %in% c("CONFLICT", "MISSING")])),
  identical(manifest1, manifest2),
  identical(nodes1, nodes2),
  identical(edges1, edges2),
  identical(approved1, approved2),
  identical(hash1, hash2),
  identical(hash1, "7c64a170b76d7a47c10401c57070999c04655f306d004ae3b37d9bec3a48e2f8  approved_srrs.txt"),
  summary1$approved_srr_count == 4L,
  summary1$top_level_result == "SUCCESS",
  summary1$approved_set_sha256 == summary2$approved_set_sha256,
  summary1$all_geo_sra_srx_sets_equal,
  summary1$all_sra_ena_srr_sets_equal
)

all_files <- list.files(output_root, recursive = TRUE, full.names = TRUE, all.files = TRUE)
if (any(grepl("\\.(fastq|fq)(\\.gz)?$|\\.(sra|bam|cram)$", all_files, ignore.case = TRUE))) stop("Sequencing file detected")
if (any(grepl("series_matrix|WeightedCount", all_files, ignore.case = TRUE))) stop("Processed matrix detected")

cat("PASS: GSE148465 identity graph and approved set repeated deterministically twice\n")
