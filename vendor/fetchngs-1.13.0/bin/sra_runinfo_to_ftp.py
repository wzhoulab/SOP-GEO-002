#!/usr/bin/env python


import argparse
import csv
import logging
import re
import sys
from itertools import chain
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


logger = logging.getLogger()

# GEO-002 local security patch: ENA file locations are external metadata and
# must never be passed to the task shell as arbitrary text.  Accept only the
# public ENA FASTQ host/path grammar used by the controlled direct-FTP route.
ENA_FASTQ_HOST = "ftp.sra.ebi.ac.uk"
ENA_FASTQ_PATH_RE = re.compile(r"^/vol1/[A-Za-z0-9._~%+@,/-]+\.fastq\.gz$")
ENA_RUN_RE = re.compile(r"^[SED]RR[0-9]+$")
ENA_EXPERIMENT_RE = re.compile(r"^[SED]RX[0-9]+$")
MD5_RE = re.compile(r"^[0-9a-fA-F]{32}$")


def validate_ena_fastq_url(value, mate=None):
    """Validate and normalize a direct ENA FASTQ location.

    The vendor task receives this value from full-execution metadata, so the
    check belongs here as well as at the shell boundary.  Returning the
    normalized HTTPS spelling preserves the existing transport behavior.
    """
    raw = str(value)
    if (not raw or raw != raw.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in raw)):
        raise RuntimeError("ENA FASTQ URL contains unsafe characters")
    if "://" in raw:
        parsed = urlsplit(raw)
    else:
        if not raw.startswith(ENA_FASTQ_HOST + "/"):
            raise RuntimeError("ENA FASTQ URL is not on the approved host")
        parsed = urlsplit("https://" + raw)
    try:
        port = parsed.port
    except ValueError as error:
        raise RuntimeError("ENA FASTQ URL has an invalid port") from error
    if (parsed.scheme != "https" or parsed.hostname != ENA_FASTQ_HOST
            or parsed.netloc != ENA_FASTQ_HOST or port is not None
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment):
        raise RuntimeError("ENA FASTQ URL is not an approved direct HTTPS location")
    path = parsed.path
    if not ENA_FASTQ_PATH_RE.fullmatch(path) or "//" in path:
        raise RuntimeError("ENA FASTQ URL path is outside the approved direct-FASTQ grammar")
    parts = PurePosixPath(path).parts
    if any(part in {"", ".", ".."} for part in parts[1:]):
        raise RuntimeError("ENA FASTQ URL contains an unsafe path component")
    basename = PurePosixPath(path).name
    if mate == 1 and not basename.endswith("_1.fastq.gz"):
        raise RuntimeError("ENA FASTQ URL has inconsistent paired mate naming")
    if mate == 2 and not basename.endswith("_2.fastq.gz"):
        raise RuntimeError("ENA FASTQ URL has inconsistent paired mate naming")
    return "https://" + ENA_FASTQ_HOST + path


def validate_md5(value):
    md5 = str(value).strip()
    if not MD5_RE.fullmatch(md5):
        raise RuntimeError("ENA FASTQ MD5 is not a 32-character hexadecimal value")
    return md5.lower()


def parse_args(args=None):
    Description = "Create samplesheet with FTP download links and md5ums from sample information obtained via 'sra_ids_to_runinfo.py' script."
    Epilog = "Example usage: python sra_runinfo_to_ftp.py <FILES_IN> <FILE_OUT>"

    parser = argparse.ArgumentParser(description=Description, epilog=Epilog)
    parser.add_argument(
        "files_in",
        metavar="FILES_IN",
        help="Comma-separated list of metadata file created from 'sra_ids_to_runinfo.py' script.",
    )
    parser.add_argument(
        "file_out",
        metavar="FILE_OUT",
        type=Path,
        help="Output file containing paths to download FastQ files along with their associated md5sums.",
    )
    parser.add_argument(
        "-l",
        "--log-level",
        help="The desired log level (default WARNING).",
        choices=("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"),
        default="WARNING",
    )
    return parser.parse_args(args)


def valid_fastq_extension(fastq):
    return fastq.endswith("fastq.gz")


def parse_sra_runinfo(file_in):
    runinfo = {}
    columns = [
        "run_accession",
        "experiment_accession",
        "library_layout",
        "fastq_ftp",
        "fastq_md5",
    ]
    extensions = [
        "fastq_1",
        "fastq_2",
        "md5_1",
        "md5_2",
        "single_end",
    ]
    with open(file_in, "r", newline="") as fin:
        reader = csv.DictReader(fin, delimiter="\t", skipinitialspace=True)
        header = list(reader.fieldnames)
        if missing := frozenset(columns).difference(frozenset(header)):
            logger.critical(f"The following expected columns are missing from {file_in}: " f"{', '.join(missing)}.")
            sys.exit(1)
        for row in reader:
            db_id = row["experiment_accession"].strip()
            run_accession = row["run_accession"].strip()
            if not ENA_EXPERIMENT_RE.fullmatch(db_id) or not ENA_RUN_RE.fullmatch(run_accession):
                raise RuntimeError("ENA response contains invalid run or experiment accession")
            layout = row["library_layout"].strip().upper()
            fq_files = []
            fq_md5 = []
            single_end = None
            if row["fastq_ftp"]:
                # ENA supplies scheme-less file locations. Parse the complete
                # source lists before cardinality checks; never discard extra
                # entries, because that could manufacture a false agreement
                # between preflight and full-execution metadata.
                raw_urls = row["fastq_ftp"].split(";")
                raw_md5 = row["fastq_md5"].split(";")
                if len(raw_urls) not in {1, 2}:
                    raise RuntimeError(f"Unsupported number of FastQ files: {len(raw_urls)}.")
                if len(raw_urls) != len(raw_md5):
                    raise RuntimeError("ENA FastQ URL and MD5 counts disagree")
                if any(not value for value in raw_urls + raw_md5):
                    raise RuntimeError("ENA FastQ URL or MD5 contains an empty field")
                mate_numbers = [1, 2] if len(raw_urls) == 2 else [None]
                fq_files = [validate_ena_fastq_url(url, mate)
                            for url, mate in zip(raw_urls, mate_numbers)]
                fq_md5 = [validate_md5(value) for value in raw_md5]
                if len(fq_files) == 1:
                    if layout != "SINGLE":
                        raise RuntimeError("ENA FastQ file count is inconsistent with library layout")
                    single_end = "true"
                elif len(fq_files) == 2:
                    if layout != "PAIRED":
                        raise RuntimeError("ENA FastQ file count is inconsistent with library layout")
                    single_end = "false"
                else:
                    raise RuntimeError(f"Unexpected number of FastQ files: {len(fq_files)}.")
            else:
                # In some instances, FTP links don't exist for FastQ files.
                # These have to be downloaded with the run accession using sra-tools.
                if layout == "SINGLE":
                    single_end = "true"
                elif layout == "PAIRED":
                    single_end = "false"

            sample = dict.fromkeys(extensions, None)
            sample.update(row)
            # Metadata columns must not override the validated transport facts.
            sample["fastq_1"] = fq_files[0] if fq_files else None
            sample["fastq_2"] = fq_files[1] if len(fq_files) == 2 else None
            sample["md5_1"] = fq_md5[0] if fq_md5 else None
            sample["md5_2"] = fq_md5[1] if len(fq_md5) == 2 else None
            sample["single_end"] = single_end
            sample["run_accession"] = run_accession
            sample["experiment_accession"] = db_id
            if db_id not in runinfo:
                runinfo[db_id] = [sample]
            else:
                if sample in runinfo[db_id]:
                    logger.error(
                        f"Input run info file contains duplicate rows!\n" f"{', '.join([row[col] for col in header])}"
                    )
                else:
                    runinfo[db_id].append(sample)

    return runinfo, header + extensions


def sra_runinfo_to_ftp(files_in, file_out):
    samplesheet = {}
    header = []
    for file_in in files_in:
        runinfo, sample_header = parse_sra_runinfo(file_in)
        header.append(sample_header)
        for db_id, rows in runinfo.items():
            if db_id not in samplesheet:
                samplesheet[db_id] = rows
            else:
                logger.warning(f"Duplicate sample identifier found!\nID: '{db_id}'")

    # Create a combined header from all input files.
    combined_header = header[0] + list(set().union(chain.from_iterable(header)).difference(header[0]))
    combined_header.insert(0, "id")

    # Write samplesheet with paths to FastQ files and md5 sums.
    if samplesheet:
        with file_out.open("w", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=combined_header, delimiter="\t")
            writer.writeheader()
            for db_id in sorted(samplesheet):
                for idx, row in enumerate(samplesheet[db_id], start=1):
                    row["id"] = f"{db_id}"
                    if "run_accession" in row:
                        row["id"] = f"{db_id}_{row['run_accession']}"
                    writer.writerow(row)


def main(args=None):
    args = parse_args(args)
    logging.basicConfig(level=args.log_level, format="[%(levelname)s] %(message)s")
    files = [Path(x.strip()) for x in args.files_in.split(",")]
    for path in files:
        if not path.is_file():
            logger.critical(f"The given input file {path} was not found!")
            sys.exit(1)
    args.file_out.parent.mkdir(parents=True, exist_ok=True)
    sra_runinfo_to_ftp(files, args.file_out)


if __name__ == "__main__":
    sys.exit(main())
