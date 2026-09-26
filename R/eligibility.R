# One locally owned scientific implementation serves discovery and linked
# archive re-evaluation. R transports retained member fields in one batch.
.geo_eligibility_script <- local({
  source_files <- vapply(sys.frames(), function(frame) if (is.null(frame$ofile)) "" else as.character(frame$ofile), character(1))
  source_file <- tail(source_files[nzchar(source_files)], 1L)
  normalizePath(file.path(dirname(source_file), "..", "python", "geo_eligibility.py"), mustWork = TRUE)
})

assess_eligibility_many <- function(samples) {
  python <- Sys.which("python3")
  if (!nzchar(python)) stop("Missing required runtime: python3", call. = FALSE)
  if (!length(samples)) return(list())
  input <- tempfile("geo002-scientific-input-", fileext = ".tsv")
  output <- tempfile("geo002-scientific-output-", fileext = ".tsv")
  on.exit(unlink(c(input, output)), add = TRUE)
  rows <- list()
  for (object_id in names(samples)) {
    fields <- samples[[object_id]]
    # Empty members remain represented and require positive evidence.
    rows[[length(rows) + 1L]] <- data.frame(object_id = object_id, field_name = "geo_accession", value = object_id)
    for (name in names(fields)) {
      values <- as.character(fields[[name]])
      for (value in values[!is.na(values) & nzchar(values)]) {
        rows[[length(rows) + 1L]] <- data.frame(object_id = object_id, field_name = name, value = value)
      }
    }
  }
  utils::write.table(do.call(rbind, rows), input, sep = "\t", quote = TRUE, qmethod = "double", row.names = FALSE, fileEncoding = "UTF-8")
  status <- system2(python, c(shQuote(.geo_eligibility_script), "--input", shQuote(input), "--output", shQuote(output)), env = "PYTHONDONTWRITEBYTECODE=1")
  if (!identical(as.integer(status), 0L)) stop("Member scientific evaluation failed", call. = FALSE)
  assessments <- utils::read.delim(output, quote = '"', check.names = FALSE, stringsAsFactors = FALSE, colClasses = "character", fileEncoding = "UTF-8")
  if (!identical(assessments$object_id, names(samples))) stop("Scientific result identity does not match input members", call. = FALSE)
  result <- lapply(seq_len(nrow(assessments)), function(i) as.list(assessments[i, setdiff(names(assessments), "object_id"), drop = FALSE]))
  names(result) <- names(samples)
  result
}

assess_eligibility <- function(sample_fields, series_context = "") {
  # An unassigned Series summary is context, not current-library evidence.
  result <- assess_eligibility_many(list(GSM_DIAGNOSTIC = sample_fields))[[1L]]
  result$series_context_used_for_eligibility <- FALSE
  result
}

`%||%` <- function(x, y) if (is.null(x)) y else x
