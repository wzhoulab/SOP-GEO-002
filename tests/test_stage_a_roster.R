args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", grep("^--file=", args, value = TRUE))
root <- normalizePath(file.path(dirname(script), ".."), mustWork = TRUE)
source(file.path(root, "R", "geo_discovery.R"))

parsed <- parse_soft(c(
  "^SERIES = GSE1", "!Series_geo_accession = GSE1",
  "!Series_sample_id = GSM1", "!Series_sample_id = GSM2",
  "!Series_supplementary_file_1 = ftp://example.org/series.FQ.GZ",
  "!Series_supplementary_file_2 = ftp://example.org/RAW.tar",
  "^SAMPLE = GSM1",
  "!Sample_extract_protocol_ch1 = RNA was isolated from pooled cells.",
  "!Sample_extract_protocol_ch1 = Libraries were prepared from this RNA.",
  "!Sample_supplementary_file_1 = ftp://example.org/current.fastq.gz",
  "!Sample_supplementary_file_2 = ftp://example.org/processed.bam"
), "GSE1")
stopifnot(parsed$series_identity_confirmed,
          identical(parsed$roster, c("GSM1", "GSM2")),
          identical(parsed$absent_sample_blocks, "GSM2"),
          length(parsed$block_only_gsms) == 0L,
          nrow(parsed$evidence) == 4L,
          identical(parsed$evidence$occurrence_index[1:2], 1:2))
candidates <- parsed$supplementary_candidates
stopifnot(nrow(candidates) == 2L,
          identical(candidates$original_source_field,
                    c("!Series_supplementary_file_1", "!Sample_supplementary_file_1")),
          identical(candidates$gsm_accession, c("", "GSM1")),
          all(candidates$disposition == "DISCOVERY_ONLY"))

extra <- parse_soft(c("^SERIES = GSE1", "!Series_sample_id = GSM1",
                      "^SAMPLE = GSM1", "^SAMPLE = GSM3"), "GSE1")
stopifnot(identical(extra$roster, c("GSM1", "GSM3")),
          identical(extra$block_only_gsms, "GSM3"))
duplicate <- parse_soft(c("^SERIES = GSE1", "!Series_sample_id = GSM1",
                          "!Series_sample_id = GSM1", "^SAMPLE = GSM1",
                          "!Sample_title = first", "^SAMPLE = GSM1",
                          "!Sample_title = second"), "GSE1")
stopifnot(length(duplicate$series_gsms_raw) == 2L,
          length(duplicate$block_gsms_raw) == 2L,
          identical(duplicate$evidence$value, c("first", "second")))

zero <- parse_soft(c("^SERIES = GSE1", "!Series_geo_accession = GSE1",
                     "!Series_relation = SuperSeries of: GSE2"), "GSE1")
stopifnot(zero$series_identity_confirmed, length(zero$roster) == 0L,
          nrow(zero$evidence) == 0L, "field_name" %in% names(zero$evidence))
empty_proof <- resolve_complete_roster(list(
  list(state = "POSITIVE", complete = TRUE, values = character()),
  list(state = "EMPTY", complete = FALSE, values = character())
))
missing <- resolve_complete_roster(list(
  list(state = "EMPTY", complete = FALSE, values = character())
))
stopifnot(empty_proof$state == "CONFIRMED", length(empty_proof$roster) == 0L,
          missing$state == "UNRESOLVED")
wrong <- parse_soft(c("^SERIES = GSE2", "!Series_geo_accession = GSE1"), "GSE1")
stopifnot(!wrong$series_identity_confirmed)

# Current original SOFT retains the exact link and current single-cell fields
# used by the experiment materialization regression; no eligibility assertion.
official <- parse_soft(read_soft_lines(file.path(root, "tests", "fixtures", "stage_a", "GSE268256_family.soft.gz")), "GSE268256")
stopifnot(official$series_identity_confirmed, length(official$roster) == 17L,
          identical(evidence_values(official$evidence, "GSM8288773", "!Sample_title"), "pDNA_12h_scRNA-seq"),
          identical(evidence_values(official$evidence, "GSM8288773", "!Sample_library_source"), "transcriptomic single cell"),
          any(grepl("SRX24646573", evidence_values(official$evidence, "GSM8288773", "!Sample_relation"), fixed = TRUE)))

# Labeled transport/parser diagnostic: the real discovery function must retain
# an original downloaded before GEOquery's object parser fails. No network.
local({
  original <- get("getGEO", envir = asNamespace("GEOquery"))
  on.exit(assignInNamespace("getGEO", original, ns = "GEOquery"), add = TRUE)
  assignInNamespace("getGEO", function(GEO, destdir, ...) {
    connection <- gzfile(file.path(destdir, paste0(GEO, "_family.soft.gz")), "wt")
    writeLines(c(paste0("^SERIES = ", GEO), paste0("!Series_geo_accession = ", GEO),
                 "!Series_overall_design = Reused external GSM999; no own samples."), connection)
    close(connection)
    stop("diagnostic GEOquery object parser failure")
  }, ns = "GEOquery")
  out <- tempfile("geo002-roster-parser-")
  on.exit(unlink(out, recursive = TRUE), add = TRUE)
  result <- discover_geo("GSE1", out)
  stopifnot(result$summary$roster_resolution_state == "CONFIRMED",
            result$summary$series_identity_confirmed,
            result$summary$final_roster_count == 0L,
            result$summary$geoquery_observation == "PARSER_FAILURE_WITH_RETAINED_SOURCE",
            result$summary$run_result == "STOPPED_FOR_REVIEW",
            !grepl("GEO_ROSTER_TEMPORARY_UNAVAILABLE", result$summary$reason_codes),
            file.exists(file.path(out, result$summary$source_file)))
})
cat("PASS: Stage A roster provenance, absent blocks, duplicates, explicit empty identity, and numbered attachment ownership\n")
