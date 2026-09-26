require_dependencies <- function() {
  if (exists("sop_geo_002_ensure_packages", mode = "function", inherits = TRUE)) {
    sop_geo_002_ensure_packages(project_root = get("project_root", inherits = TRUE))
    return(invisible(TRUE))
  }
  required <- c("GEOquery", "Biobase")
  missing <- required[!vapply(required, requireNamespace, logical(1), quietly = TRUE)]
  if (length(missing)) {
    stop("Missing required R package(s): ", paste(missing, collapse = ", "), ". Install them explicitly before running; this script does not install packages.", call. = FALSE)
  }
}

read_soft_lines <- function(path) {
  connection <- if (grepl("\\.gz$", path, ignore.case = TRUE)) gzfile(path, open = "rt") else file(path, open = "rt")
  on.exit(close(connection), add = TRUE)
  readLines(connection, warn = FALSE, encoding = "UTF-8")
}

recognize_supplementary_candidate <- function(value) {
  value <- trimws(value)
  leaf <- basename(sub("[?#].*$", "", value))
  if (!grepl("\\.(fastq|fq)(\\.gz)?$", leaf, ignore.case = TRUE)) return(NULL)
  list(
    original_url_or_name = value,
    recognized_candidate_kind = if (grepl("\\.fastq", leaf, ignore.case = TRUE)) "FASTQ" else "FQ",
    compression = if (grepl("\\.gz$", leaf, ignore.case = TRUE)) "GZIP" else "NONE"
  )
}

parse_soft <- function(lines, gse_accession) {
  series_headers <- trimws(sub("^\\^SERIES[[:space:]]*=[[:space:]]*", "", grep("^\\^SERIES[[:space:]]*=", lines, value = TRUE)))
  series_accessions <- trimws(sub("^!Series_geo_accession[[:space:]]*=[[:space:]]*", "", grep("^!Series_geo_accession[[:space:]]*=", lines, value = TRUE)))
  series_values <- sub("^!Series_sample_id[[:space:]]*=[[:space:]]*", "", grep("^!Series_sample_id[[:space:]]*=", lines, value = TRUE))
  series_gsms_raw <- trimws(series_values)
  series_gsms <- sort(unique(series_gsms_raw))

  entity_lines <- grep("^\\^", lines)
  sample_starts <- grep("^\\^SAMPLE[[:space:]]*=[[:space:]]*GSM[0-9]+", lines)
  platform_starts <- grep("^\\^PLATFORM[[:space:]]*=[[:space:]]*GPL[0-9]+", lines)
  platforms <- list()
  for (start in platform_starts) {
    gpl <- trimws(sub("^\\^PLATFORM[[:space:]]*=[[:space:]]*", "", lines[start]))
    next_entities <- entity_lines[entity_lines > start]
    end <- if (length(next_entities)) next_entities[1L] - 1L else length(lines)
    block <- lines[seq.int(start + 1L, end)]
    values <- function(name) sub("^[^=]+=[[:space:]]*", "", grep(paste0("^!Platform_", name, "[[:space:]]*="), block, value = TRUE))
    platforms[[gpl]] <- list(platform_title = values("title"), platform_technology = values("technology"))
  }
  evidence_rows <- list()
  supplementary_rows <- list()
  gsm_blocks <- character()
  row_number <- 0L

  add_candidate <- function(value, source_level, gsm, field_name) {
    value <- trimws(value)
    candidate <- recognize_supplementary_candidate(value)
    if (is.null(candidate)) return(invisible(NULL))
    supplementary_rows[[length(supplementary_rows) + 1L]] <<- data.frame(
      schema_version = "0.3.0-dev", gse_accession = gse_accession,
      gsm_accession = gsm, source_level = source_level,
      original_source_field = field_name, original_url_or_name = value,
      recognized_candidate_kind = candidate$recognized_candidate_kind, compression = candidate$compression,
      size = "UNKNOWN", checksum = "UNKNOWN",
      observation_utc = format(Sys.time(), tz = "UTC", usetz = TRUE),
      disposition = "DISCOVERY_ONLY", stringsAsFactors = FALSE
    )
    invisible(NULL)
  }

  series_supplementary <- grep("^!Series_supplementary_file(_[0-9]+)?[[:space:]]*=", lines, value = TRUE)
  for (entry in series_supplementary) add_candidate(sub("^[^=]+=[[:space:]]*", "", entry), "series", "", trimws(sub("[[:space:]]*=.*$", "", entry)))

  for (start in sample_starts) {
    gsm <- trimws(sub("^\\^SAMPLE[[:space:]]*=[[:space:]]*", "", lines[start]))
    gsm_blocks <- c(gsm_blocks, gsm)
    next_entities <- entity_lines[entity_lines > start]
    end <- if (length(next_entities)) next_entities[1L] - 1L else length(lines)
    block <- lines[seq.int(start + 1L, end)]
    metadata <- block[grepl("^!Sample_[^=]+[[:space:]]*=", block)]
    occurrence <- integer()
    names(occurrence) <- character()

    for (entry in metadata) {
      field_name <- trimws(sub("[[:space:]]*=.*$", "", entry))
      value <- sub("^[^=]+=[[:space:]]*", "", entry)
      current <- if (field_name %in% names(occurrence)) occurrence[[field_name]] + 1L else 1L
      occurrence[[field_name]] <- current
      row_number <- row_number + 1L
      evidence_rows[[row_number]] <- data.frame(
        schema_version = "0.3.0-dev",
        gse_accession = gse_accession,
        gsm_accession = gsm,
        field_name = field_name,
        occurrence_index = current,
        record_index = row_number,
        value = value,
        stringsAsFactors = FALSE
      )
      if (grepl("^!Sample_supplementary_file(_[0-9]+)?$", field_name)) add_candidate(value, "sample", gsm, field_name)
    }
  }

  evidence <- if (length(evidence_rows)) do.call(rbind, evidence_rows) else data.frame(
    schema_version = character(), gse_accession = character(), gsm_accession = character(),
    field_name = character(), occurrence_index = integer(), record_index = integer(),
    value = character(), stringsAsFactors = FALSE
  )
  list(
    series_headers = series_headers,
    series_accessions = series_accessions,
    series_identity_confirmed = length(series_headers) == 1L && identical(series_headers, gse_accession) &&
      (!length(series_accessions) || all(series_accessions == gse_accession)),
    series_gsms_raw = series_gsms_raw,
    series_gsms = series_gsms,
    block_gsms_raw = gsm_blocks,
    block_gsms = sort(unique(gsm_blocks)),
    roster = sort(unique(c(series_gsms, gsm_blocks))),
    absent_sample_blocks = setdiff(series_gsms, gsm_blocks),
    block_only_gsms = setdiff(gsm_blocks, series_gsms),
    evidence = evidence,
    platforms = platforms,
    series_title = sub("^[^=]+=[[:space:]]*", "", grep("^!Series_title[[:space:]]*=", lines, value = TRUE)),
    series_overall_design = sub("^[^=]+=[[:space:]]*", "", grep("^!Series_overall_design[[:space:]]*=", lines, value = TRUE)),
    supplementary_candidates = if (length(supplementary_rows)) do.call(rbind, supplementary_rows) else data.frame(
      schema_version = character(), gse_accession = character(), gsm_accession = character(),
      source_level = character(), original_source_field = character(), original_url_or_name = character(),
      recognized_candidate_kind = character(), compression = character(), size = character(), checksum = character(),
      observation_utc = character(), disposition = character(), stringsAsFactors = FALSE
    )
  )
}

evidence_values <- function(evidence, gsm, field_name) {
  evidence$value[evidence$gsm_accession == gsm & evidence$field_name == field_name]
}

first_or_empty <- function(x) if (length(x)) x[1L] else ""

sample_fields_from_evidence <- function(evidence, gsm) {
  values <- function(field) evidence_values(evidence, gsm, field)
  fields <- list(
    title = values("!Sample_title"),
    source_name = values("!Sample_source_name_ch1"),
    organism = values("!Sample_organism_ch1"),
    tax_id = c(values("!Sample_taxid_ch1"), values("!Sample_taxid")),
    reference_text = c(values("!Sample_reference"), values("!Sample_reference_genome")),
    assembly_text = c(values("!Sample_assembly"), values("!Sample_genome_build"), values("!Sample_genome_assembly")),
    preservation = c(values("!Sample_preservation"), values("!Sample_storage"), values("!Sample_tissue_preservation")),
    ffpe_status = c(values("!Sample_ffpe"), values("!Sample_FFPE"), values("!Sample_ffpe_status")),
    sample_type = values("!Sample_type"),
    molecule = values("!Sample_molecule_ch1"),
    library_strategy = values("!Sample_library_strategy"),
    library_source = values("!Sample_library_source"),
    library_selection = values("!Sample_library_selection"),
    library_prep_text = c(values("!Sample_library_prep"), values("!Sample_library_preparation"), values("!Sample_library_construction")),
    strandedness = c(values("!Sample_strandedness"), values("!Sample_strand"), values("!Sample_strand_specificity")),
    instrument_model = values("!Sample_instrument_model"),
    gpl_accession = values("!Sample_platform_id"),
    relation = values("!Sample_relation"),
    characteristics = values("!Sample_characteristics_ch1")
  )
  for (name in unique(evidence$field_name[evidence$gsm_accession == gsm])) {
    fields[[sub("^!Sample_", "", name)]] <- values(name)
  }
  fields
}

make_sample_metadata <- function(evidence, gse_accession, roster, series_summary, parsed_context = NULL) {
  samples <- setNames(lapply(roster, function(gsm) {
    fields <- sample_fields_from_evidence(evidence, gsm)
    if (!is.null(parsed_context)) {
      for (gpl in fields$gpl_accession) {
        platform <- parsed_context$platforms[[gpl]]
        fields$platform_title <- c(fields$platform_title, platform$platform_title)
        fields$platform_technology <- c(fields$platform_technology, platform$platform_technology)
      }
      fields$`_series_title` <- parsed_context$series_title
      fields$series_overall_design <- parsed_context$series_overall_design
      fields$`_evidence_path` <- parsed_context$evidence_path %||% ""
    }
    fields
  }), roster)
  assessments <- assess_eligibility_many(samples)
  rows <- lapply(roster, function(gsm) {
    fields <- samples[[gsm]]
    assessment <- assessments[[gsm]]
    sra_relations <- fields$relation[grepl("(^|[[:space:]])SRA:", fields$relation, ignore.case = TRUE)]
    data.frame(
      schema_version = "0.4.0-dev",
      gse_accession = gse_accession,
      gsm_accession = gsm,
      title = first_or_empty(fields$title),
      source_name = first_or_empty(fields$source_name),
      organism = first_or_empty(fields$organism),
      tax_id = first_or_empty(fields$tax_id),
      reference_text = first_or_empty(fields$reference_text),
      assembly_text = first_or_empty(fields$assembly_text),
      preservation = first_or_empty(fields$preservation),
      ffpe_status = first_or_empty(fields$ffpe_status),
      sample_type = first_or_empty(fields$sample_type),
      extracted_molecule = first_or_empty(fields$molecule),
      library_strategy = first_or_empty(fields$library_strategy),
      library_source = first_or_empty(fields$library_source),
      library_selection = first_or_empty(fields$library_selection),
      library_prep_text = first_or_empty(fields$library_prep_text),
      strandedness = first_or_empty(fields$strandedness),
      instrument_model = first_or_empty(fields$instrument_model),
      gpl_accession = first_or_empty(fields$gpl_accession),
      sra_relation = paste(sra_relations, collapse = " | "),
      assessment_scope = "GEO_METADATA_ONLY",
      eligibility_state = assessment$eligibility_state,
      eligibility_reason_code = assessment$eligibility_reason_code,
      eligibility_explanation = assessment$eligibility_explanation,
      bulk_assessment = assessment$bulk_assessment,
      rnaseq_assessment = assessment$rnaseq_assessment,
      coverage_assessment = assessment$coverage_assessment,
      short_read_assessment = assessment$short_read_assessment,
      supporting_evidence = assessment$supporting_evidence,
      missing_evidence_fields = assessment$missing_evidence_fields,
      conflicting_evidence_fields = assessment$conflicting_evidence_fields,
      stringsAsFactors = FALSE
    )
  })
  do.call(rbind, rows)
}

write_tsv <- function(data, path) {
  utils::write.table(data, file = path, sep = "\t", quote = TRUE, qmethod = "double", row.names = FALSE, col.names = TRUE, na = "", fileEncoding = "UTF-8")
}

aggregate_gse_eligibility <- function(states, roster_reasons = character()) {
  allowed <- c("ELIGIBLE", "NOT_ELIGIBLE", "REVIEW_REQUIRED")
  if (any(!states %in% allowed)) stop("Invalid GSM eligibility state", call. = FALSE)
  counts <- c(ELIGIBLE = 0L, NOT_ELIGIBLE = 0L, REVIEW_REQUIRED = 0L)
  if (length(states)) counts[] <- as.integer(table(factor(states, levels = names(counts))))
  reasons <- roster_reasons
  if (!length(roster_reasons) && counts[["REVIEW_REQUIRED"]] > 0L) {
    reasons <- c(reasons, "ELIGIBILITY_REVIEW_REQUIRED")
  }
  if (!length(roster_reasons) && counts[["ELIGIBLE"]] == 0L && counts[["REVIEW_REQUIRED"]] == 0L) {
    reasons <- c(reasons, "NO_ELIGIBLE_GSM", "OUTSIDE_SUPPORTED_ASSAY_SCOPE")
  }
  reasons <- sort(unique(reasons))
  list(counts = counts, run_result = if (length(reasons)) "STOPPED_FOR_REVIEW" else "SUCCESS", reason_codes = reasons)
}

resolve_complete_roster <- function(assertions) {
  # A qualified explicit empty roster is different from a missing response.
  qualified <- assertions[vapply(assertions, function(item) isTRUE(item$complete) && identical(item$state, "POSITIVE"), logical(1))]
  if (!length(qualified)) return(list(state = "UNRESOLVED", roster = character(), asymmetry = FALSE, reason_codes = "COMPLETE_GEO_ROSTER_UNRESOLVED"))
  sets <- lapply(qualified, function(item) sort(unique(item$values)))
  contradictory <- length(sets) > 1L && length(unique(vapply(sets, paste, collapse = "|", FUN.VALUE = character(1)))) > 1L
  absent_or_failed <- any(vapply(assertions, function(item) !isTRUE(item$complete) || !identical(item$state, "POSITIVE"), logical(1)))
  list(
    state = if (contradictory) "REVIEW_REQUIRED" else "CONFIRMED",
    roster = sets[[1L]], asymmetry = absent_or_failed,
    reason_codes = paste(c(if (absent_or_failed && !contradictory) "GEO_ROSTER_SOURCE_ASYMMETRY" else character(), if (contradictory) "GEO_COMPLETE_ROSTER_CONFLICT" else character()), collapse = ";")
  )
}

discover_geo <- function(gse_accession, outdir) {
  require_dependencies()
  if (dir.exists(outdir) && length(list.files(outdir, all.files = TRUE, no.. = TRUE))) {
    stop("--outdir must not already contain files", call. = FALSE)
  }
  dir.create(outdir, recursive = TRUE, showWarnings = FALSE)
  source_dir <- file.path(outdir, "source")
  dir.create(source_dir, recursive = TRUE, showWarnings = FALSE)

  retrieval_utc <- format(Sys.time(), tz = "UTC", usetz = TRUE)
  geo_query_error <- NULL
  gse <- tryCatch(
    GEOquery::getGEO(gse_accession, destdir = source_dir, GSEMatrix = FALSE, AnnotGPL = FALSE),
    error = function(error) {
      geo_query_error <<- conditionMessage(error)
      NULL
    }
  )
  source_candidates <- list.files(source_dir, pattern = paste0("^", gse_accession, ".*\\.soft\\.gz$"), full.names = TRUE, ignore.case = TRUE)
  # GEOquery can download a valid original and then fail while constructing
  # its objects (including a Series with no own Sample entities). Its parser
  # failure must not erase the independently inspectable original record.
  if (!is.null(geo_query_error) && length(source_candidates) != 1L) {
    summary <- data.frame(
      schema_version = "0.3.0-dev", gse_accession = gse_accession, retrieval_utc = retrieval_utc,
      source_url = "", source_file = "", series_roster_count = 0L, geoquery_roster_count = 0L,
      final_roster_count = 0L, series_vs_geoquery_equal = FALSE, geoquery_vs_final_equal = FALSE,
      series_vs_final_equal = FALSE, roster_resolution_state = "UNRESOLVED", roster_source_asymmetry = FALSE,
      valid_gsm_accessions = FALSE, no_duplicate_gsms = TRUE, eligible_count = 0L,
      not_eligible_count = 0L, review_required_count = 0L, run_result = "FAILURE",
      reason_codes = "GEO_ROSTER_TEMPORARY_UNAVAILABLE", failure_reason = geo_query_error,
      r_version = as.character(getRversion()), geoquery_version = as.character(utils::packageVersion("GEOquery")),
      biobase_version = as.character(utils::packageVersion("Biobase")), stringsAsFactors = FALSE
    )
    write_tsv(data.frame(schema_version = character(), gse_accession = character(), gsm_accession = character(), field_name = character(), occurrence_index = integer(), record_index = integer(), value = character(), stringsAsFactors = FALSE), file.path(outdir, "metadata_evidence.tsv"))
    write_tsv(data.frame(schema_version = character(), gse_accession = character(), gsm_accession = character(), source_level = character(), original_source_field = character(), original_url_or_name = character(), recognized_candidate_kind = character(), compression = character(), size = character(), checksum = character(), observation_utc = character(), disposition = character(), stringsAsFactors = FALSE), file.path(outdir, "supplementary_candidates.tsv"))
    write_tsv(summary, file.path(outdir, "discovery_summary.tsv"))
    return(invisible(list(summary = summary, sample_metadata = data.frame(), evidence = data.frame())))
  }
  if (length(source_candidates) != 1L) stop("Expected exactly one downloaded family SOFT file", call. = FALSE)
  source_file <- normalizePath(source_candidates[1L], mustWork = TRUE)

  lines <- read_soft_lines(source_file)
  parsed <- parse_soft(lines, gse_accession)
  parsed$evidence_path <- file.path("source", basename(source_file))
  geoquery_gsms_raw <- if (is.null(gse)) character() else names(GEOquery::GSMList(gse))
  geoquery_gsms <- sort(unique(geoquery_gsms_raw))
  # Keep declared members even when their blocks are absent. The block route
  # is then a partial observation, not a contradictory complete roster.
  final_roster <- parsed$roster

  valid_accessions <- all(grepl("^GSM[0-9]+$", c(parsed$series_gsms, geoquery_gsms, final_roster)))
  no_duplicates <- length(parsed$series_gsms_raw) == length(unique(parsed$series_gsms_raw)) &&
    length(geoquery_gsms_raw) == length(unique(geoquery_gsms_raw)) &&
    length(parsed$block_gsms_raw) == length(unique(parsed$block_gsms_raw))
  roster_resolution <- resolve_complete_roster(list(
    list(source = "GEO_SOFT", state = if (parsed$series_identity_confirmed) "POSITIVE" else "EMPTY", complete = parsed$series_identity_confirmed, values = parsed$series_gsms),
    list(source = "GEOQUERY", state = if (!is.null(geo_query_error)) "PARSER_FAILURE" else if (length(geoquery_gsms)) "POSITIVE" else "EMPTY", complete = is.null(geo_query_error) && length(geoquery_gsms) > 0L && length(parsed$absent_sample_blocks) == 0L, values = geoquery_gsms),
    list(source = "GEO_SAMPLE_BLOCKS", state = if (length(parsed$block_gsms)) "POSITIVE" else "EMPTY", complete = length(parsed$absent_sample_blocks) == 0L && length(parsed$block_gsms) > 0L, values = parsed$block_gsms)
  ))
  sets_equal <- identical(parsed$series_gsms, geoquery_gsms) && identical(geoquery_gsms, final_roster)

  series_summary <- sub("^!Series_summary[[:space:]]*=[[:space:]]*", "", grep("^!Series_summary[[:space:]]*=", lines, value = TRUE))
  sample_metadata <- if (valid_accessions && no_duplicates && length(final_roster)) {
    make_sample_metadata(parsed$evidence, gse_accession, final_roster, series_summary, parsed)
  } else {
    data.frame()
  }

  roster_reasons <- character()
  if (!parsed$series_identity_confirmed) roster_reasons <- c(roster_reasons, "GSE_IDENTITY_UNRESOLVED_OR_CONFLICTING")
  if (identical(roster_resolution$state, "REVIEW_REQUIRED")) roster_reasons <- c(roster_reasons, "GEO_COMPLETE_ROSTER_CONFLICT")
  if (!valid_accessions) roster_reasons <- c(roster_reasons, "INVALID_GSM_ACCESSION")
  if (!no_duplicates) roster_reasons <- c(roster_reasons, "DUPLICATE_GSM_ROSTER_ENTRY")
  if (nzchar(roster_resolution$reason_codes)) roster_reasons <- c(roster_reasons, strsplit(roster_resolution$reason_codes, ";", fixed = TRUE)[[1L]])
  aggregation <- aggregate_gse_eligibility(if (nrow(sample_metadata)) sample_metadata$eligibility_state else character(), character())
  counts <- aggregation$counts
  reasons <- aggregation$reason_codes
  run_result <- if (parsed$series_identity_confirmed && identical(roster_resolution$state, "CONFIRMED") && valid_accessions && no_duplicates && length(final_roster)) "SUCCESS" else "STOPPED_FOR_REVIEW"
  source_url <- sprintf("https://ftp.ncbi.nlm.nih.gov/geo/series/%snnn/%s/soft/%s_family.soft.gz", substr(gse_accession, 1L, nchar(gse_accession) - 3L), gse_accession, gse_accession)

  summary <- data.frame(
    schema_version = "0.3.0-dev",
    gse_accession = gse_accession,
    retrieval_utc = retrieval_utc,
    source_url = source_url,
    source_file = file.path("source", basename(source_file)),
    series_roster_count = length(parsed$series_gsms),
    geoquery_roster_count = length(geoquery_gsms),
    final_roster_count = length(final_roster),
    series_vs_geoquery_equal = identical(parsed$series_gsms, geoquery_gsms),
    geoquery_vs_final_equal = identical(geoquery_gsms, final_roster),
    series_vs_final_equal = identical(parsed$series_gsms, final_roster),
    roster_resolution_state = roster_resolution$state,
    roster_source_asymmetry = roster_resolution$asymmetry,
    valid_gsm_accessions = valid_accessions,
    no_duplicate_gsms = no_duplicates,
    series_identity_confirmed = parsed$series_identity_confirmed,
    absent_sample_block_count = length(parsed$absent_sample_blocks),
    absent_sample_blocks = paste(parsed$absent_sample_blocks, collapse = ";"),
    block_only_gsm_count = length(parsed$block_only_gsms),
    block_only_gsms = paste(parsed$block_only_gsms, collapse = ";"),
    geoquery_observation = if (!is.null(geo_query_error)) "PARSER_FAILURE_WITH_RETAINED_SOURCE" else "SUCCESS",
    geoquery_error = if (!is.null(geo_query_error)) geo_query_error else "",
    eligible_count = counts[["ELIGIBLE"]],
    not_eligible_count = counts[["NOT_ELIGIBLE"]],
    review_required_count = counts[["REVIEW_REQUIRED"]],
    run_result = run_result,
    reason_codes = paste(sort(unique(c(roster_reasons, if (nrow(sample_metadata)) character() else "COMPLETE_ROSTER_EMPTY"))), collapse = ";"),
    r_version = as.character(getRversion()),
    geoquery_version = as.character(utils::packageVersion("GEOquery")),
    biobase_version = as.character(utils::packageVersion("Biobase")),
    stringsAsFactors = FALSE
  )

  write_tsv(parsed$evidence, file.path(outdir, "metadata_evidence.tsv"))
  if (nrow(sample_metadata)) write_tsv(sample_metadata, file.path(outdir, "sample_metadata.tsv"))
  write_tsv(parsed$supplementary_candidates, file.path(outdir, "supplementary_candidates.tsv"))
  write_tsv(summary, file.path(outdir, "discovery_summary.tsv"))

  invisible(list(summary = summary, sample_metadata = sample_metadata, evidence = parsed$evidence))
}
