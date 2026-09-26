# Dynamic R package compatibility for the active SOP-GEO-002 release.
# The active R installation and its library paths are host-owned.

sop_geo_002_declared_packages <- function(project_root = getwd()) {
  path <- file.path(project_root, "config", "r_dependencies.tsv")
  if (!file.exists(path)) stop("R dependency declaration is missing", call. = FALSE)
  data <- tryCatch(utils::read.delim(path, sep = "\t", quote = "", check.names = FALSE,
                                      stringsAsFactors = FALSE), error = function(error) NULL)
  if (is.null(data) || !all(c("schema_version", "package", "repository", "install_authority") %in% names(data)) ||
      !nrow(data) || anyDuplicated(data$package)) {
    stop("R dependency declaration is invalid", call. = FALSE)
  }
  as.character(data$package)
}

sop_geo_002_package_status <- function(project_root = getwd()) {
  packages <- sop_geo_002_declared_packages(project_root)
  rows <- lapply(packages, function(package) {
    loaded <- requireNamespace(package, quietly = TRUE)
    version <- if (loaded) as.character(utils::packageVersion(package)) else "MISSING"
    library_path <- if (loaded) normalizePath(find.package(package), winslash = "/", mustWork = FALSE) else ""
    api_ok <- loaded && switch(package,
      GEOquery = all(vapply(c("getGEO", "GSMList"), function(name) exists(name, asNamespace(package), inherits = FALSE), logical(1))),
      Biobase = exists("MIAME", asNamespace(package), inherits = FALSE),
      FALSE
    )
    data.frame(
      schema_version = "1.1.0", package = package,
      status = if (!loaded) "MISSING" else if (!api_ok) "INCOMPATIBLE" else "LOADABLE",
      version = version, repository = "Bioconductor", library_path = library_path,
      api_probe = if (api_ok) "PASS" else "FAIL", stringsAsFactors = FALSE
    )
  })
  do.call(rbind, rows)
}

sop_geo_002_write_package_status <- function(status, path) {
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  utils::write.table(status, path, sep = "\t", quote = FALSE, row.names = FALSE,
                     col.names = TRUE, na = "", eol = "\n")
  invisible(path)
}

sop_geo_002_ensure_packages <- function(project_root = getwd(), maintenance = FALSE, report_path = NULL) {
  packages <- sop_geo_002_declared_packages(project_root)
  status <- sop_geo_002_package_status(project_root)
  missing <- status$package[status$status == "MISSING"]
  # Maintenance is allowed to update declared packages, but an ordinary
  # health run must not mutate an already compatible host library. An
  # explicit environment flag is the maintenance operator's update request;
  # missing packages are still installed in both formal and maintenance
  # modes.
  upgrade_requested <- isTRUE(maintenance) && identical(Sys.getenv("SOP_GEO_002_MAINTAIN_UPGRADE", unset = "0"), "1")
  install_set <- if (upgrade_requested) packages else missing
  if (length(install_set)) {
    if (!requireNamespace("BiocManager", quietly = TRUE)) {
      stop("BiocManager is required to install declared R packages; install it in the active host R library", call. = FALSE)
    }
    BiocManager::install(install_set, ask = FALSE, update = upgrade_requested, quiet = TRUE)
    status <- sop_geo_002_package_status(project_root)
  }
  if (!is.null(report_path)) sop_geo_002_write_package_status(status, report_path)
  bad <- status$package[status$status != "LOADABLE"]
  if (length(bad)) {
    action <- if (any(status$status[match(bad, status$package)] == "INCOMPATIBLE")) "; run SOP-GEO-002 --maintain" else ""
    stop(paste0("R package compatibility check failed: ", paste(bad, collapse = ", "), action), call. = FALSE)
  }
  status
}
