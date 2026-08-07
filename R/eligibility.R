normalize_text <- function(values) {
  values <- values[!is.na(values) & nzchar(values)]
  tolower(paste(values, collapse = " | "))
}

has_pattern <- function(text, patterns) {
  any(vapply(patterns, function(pattern) grepl(pattern, text, perl = TRUE), logical(1)))
}

assess_dimension <- function(positive, negative, positive_evidence, negative_evidence, missing_label) {
  if (positive && negative) {
    return(list(state = "CONFLICT", evidence = paste(c(positive_evidence, negative_evidence), collapse = "; "), missing = "", conflict = missing_label))
  }
  if (negative) return(list(state = "NEGATIVE", evidence = paste(negative_evidence, collapse = "; "), missing = "", conflict = ""))
  if (positive) return(list(state = "POSITIVE", evidence = paste(positive_evidence, collapse = "; "), missing = "", conflict = ""))
  list(state = "MISSING", evidence = "", missing = missing_label, conflict = "")
}

assess_eligibility <- function(sample_fields, series_context = "") {
  object_text <- normalize_text(unlist(sample_fields, use.names = FALSE))
  field <- function(name) normalize_text(sample_fields[[name]] %||% character())

  single_cell_terms <- c("single[- ]cell", "single[- ]nucleus", "scrna[- ]?seq", "snrna[- ]?seq", "10x[[:space:]]+chromium", "drop[- ]?seq", "spatial transcript")
  bulk_terms <- c("\\bbulk\\b", "cell line", "cellular rna", "[0-9]+x10[0-9]+ cells", "cells (were|was) seeded", "tissue homogen", "pooled cells")
  bulk_positive <- has_pattern(object_text, bulk_terms)
  bulk_negative <- has_pattern(object_text, single_cell_terms)
  bulk <- assess_dimension(
    bulk_positive,
    bulk_negative,
    if (bulk_positive) "GSM-level cell population/cell-line/tissue evidence" else character(),
    if (bulk_negative) "GSM-level single-cell/single-nucleus/spatial evidence" else character(),
    "bulk"
  )

  strategies <- as.character(sample_fields[["library_strategy"]] %||% character())
  strategies <- trimws(strategies[!is.na(strategies)])
  strategies <- strategies[nzchar(strategies)]
  rnaseq_positive <- any(strategies == "RNA-Seq")
  rnaseq_negative <- any(strategies != "RNA-Seq")
  strategy_evidence <- if (length(strategies)) paste0("library_strategy values=[", paste(strategies, collapse = " | "), "]") else character()
  rnaseq <- assess_dimension(
    rnaseq_positive,
    rnaseq_negative,
    if (rnaseq_positive) strategy_evidence else character(),
    if (rnaseq_negative && !rnaseq_positive) strategy_evidence else character(),
    "library_strategy"
  )

  coverage_text <- normalize_text(c(sample_fields$molecule, sample_fields$library_source, sample_fields$library_selection, sample_fields$protocol))
  coverage_exclusions <- c("small rna", "mirna", "microrna", "nascent rna", "gro-seq", "pro-seq", "targeted rna", "repertoire", "3['’]?[- ]?tag", "5['’]?[- ]?tag", "3['’] end", "5['’] end")
  coverage_positive <- grepl("transcriptomic", field("library_source")) &&
    grepl("cdna", field("library_selection")) &&
    has_pattern(field("molecule"), c("total rna", "mrna", "poly[a]? rna"))
  coverage_negative <- has_pattern(coverage_text, coverage_exclusions)
  coverage <- assess_dimension(
    coverage_positive,
    coverage_negative,
    if (coverage_positive) paste0("molecule=", sample_fields$molecule[1L], ", library_source=", sample_fields$library_source[1L], ", library_selection=", sample_fields$library_selection[1L]) else character(),
    if (coverage_negative) "GSM-level excluded coverage protocol" else character(),
    "conventional_coverage"
  )

  instrument <- field("instrument_model")
  short_positive <- has_pattern(instrument, c("illumina", "nextseq", "novaseq", "hiseq", "miseq", "iseq", "bgiseq", "dnbseq"))
  short_negative <- has_pattern(instrument, c("pacbio", "sequel", "revio", "oxford nanopore", "minion", "promethion", "gridion"))
  short_read <- assess_dimension(
    short_positive,
    short_negative,
    if (short_positive) paste0("instrument_model=", sample_fields$instrument_model[1L]) else character(),
    if (short_negative) paste0("instrument_model=", sample_fields$instrument_model[1L]) else character(),
    "short_read"
  )

  dimensions <- list(bulk = bulk, rnaseq = rnaseq, coverage = coverage, short_read = short_read)
  states <- vapply(dimensions, `[[`, character(1), "state")
  eligibility_state <- if (any(states == "CONFLICT")) {
    "REVIEW_REQUIRED"
  } else if (any(states == "NEGATIVE")) {
    "NOT_ELIGIBLE"
  } else if (any(states == "MISSING")) {
    "REVIEW_REQUIRED"
  } else {
    "ELIGIBLE"
  }

  eligibility_reason_code <- if (eligibility_state == "ELIGIBLE") {
    "TARGET_ASSAY_CONFIRMED"
  } else if (eligibility_state == "NOT_ELIGIBLE") {
    "OUTSIDE_SUPPORTED_ASSAY_SCOPE"
  } else if (any(states == "CONFLICT")) {
    "ELIGIBILITY_EVIDENCE_CONFLICT"
  } else {
    "ELIGIBILITY_EVIDENCE_INCOMPLETE"
  }
  affected_dimensions <- if (eligibility_state == "NOT_ELIGIBLE") {
    names(states)[states == "NEGATIVE"]
  } else {
    names(states)[states %in% c("MISSING", "CONFLICT")]
  }
  eligibility_explanation <- if (eligibility_state == "ELIGIBLE") {
    "Positive GSM-level evidence supports all four target-assay dimensions."
  } else if (eligibility_state == "NOT_ELIGIBLE") {
    paste0("Authoritative GSM evidence places the object outside scope: ", paste(affected_dimensions, collapse = ", "), ".")
  } else {
    paste0("GSM eligibility requires review because evidence is unresolved for: ", paste(affected_dimensions, collapse = ", "), ".")
  }

  evidence <- unlist(lapply(dimensions, `[[`, "evidence"), use.names = FALSE)
  missing <- unlist(lapply(dimensions, `[[`, "missing"), use.names = FALSE)
  conflicts <- unlist(lapply(dimensions, `[[`, "conflict"), use.names = FALSE)

  list(
    eligibility_state = eligibility_state,
    eligibility_reason_code = eligibility_reason_code,
    eligibility_explanation = eligibility_explanation,
    bulk_assessment = bulk$state,
    rnaseq_assessment = rnaseq$state,
    coverage_assessment = coverage$state,
    short_read_assessment = short_read$state,
    supporting_evidence = paste(evidence[nzchar(evidence)], collapse = "; "),
    missing_evidence_fields = paste(missing[nzchar(missing)], collapse = ";"),
    conflicting_evidence_fields = paste(conflicts[nzchar(conflicts)], collapse = ";"),
    series_context_used_for_eligibility = FALSE
  )
}

`%||%` <- function(x, y) if (is.null(x)) y else x
