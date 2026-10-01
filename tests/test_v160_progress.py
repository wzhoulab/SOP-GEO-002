#!/usr/bin/env python3
"""Focused v1.6.0 real FASTQ byte-progress display tests."""

from __future__ import annotations

import io
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import deliver
from deliver import (_FastqProgress, _format_eta, _fastq_progress_targets,
                     _run_acquisition_with_progress)


class FakeStream(io.StringIO):
    def __init__(self, tty=False):
        super().__init__()
        self._tty = tty

    def isatty(self):
        return self._tty


def write(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def test_numerator_percent_and_cap():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        published = root / "full-out" / "fastq"
        write(published / "A.fastq.gz", 400)
        progress = _FastqProgress({"A.fastq.gz": 1000, "B.fastq.gz": 2000}, published_roots=[published])
        observed = progress.observed()
        numerator, completed = progress.snapshot(observed)
        assert numerator == 400 and completed == 0
        line = progress.line(numerator, completed)
        assert line == "FASTQ: 0.00 GB / 0.00 GB (13%) | 0.0 MB/s | ETA unknown | Downloaded: 0/2 files", line
        # An oversized copy is capped at the frozen expectation.
        write(published / "A.fastq.gz", 1500)
        numerator, completed = progress.snapshot(progress.observed())
        assert numerator == 1000 and completed == 1


def test_duplicate_retry_paths_never_double_count():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        runtime = root / "runtime"
        published_current = root / "full-out" / "fastq"
        published_retry = root / "attempt-2" / "full-out" / "fastq"
        work_a = runtime / "nextflow-work" / "ab" / "hash1" / "A.fastq.gz"
        work_a_retry = runtime / "nextflow-work" / "cd" / "hash2" / "A.fastq.gz"
        write(published_current / "A.fastq.gz", 1000)
        write(published_retry / "A.fastq.gz", 1000)
        write(work_a, 1000)
        write(work_a_retry, 900)
        runner = type("Runner", (), {"occurrence_root": runtime})()
        published, nextflow_work = _fastq_progress_targets(runner, published_current)
        progress = _FastqProgress({"A.fastq.gz": 1000, "B.fastq.gz": 2000}, published, nextflow_work)
        numerator, completed = progress.snapshot(progress.observed())
        assert numerator == 1000 and completed == 1
        # The live partial copy is observable before publication.
        work_a.unlink()
        write(work_a_retry, 750)
        progress = _FastqProgress({"A.fastq.gz": 1000, "B.fastq.gz": 2000},
                                  [published_current / "nonexistent"], nextflow_work)
        numerator, completed = progress.snapshot(progress.observed())
        assert numerator == 750 and completed == 0


def test_eta_formatting_and_zero_speed():
    assert _format_eta(0) == "ETA 0s"
    assert _format_eta(45) == "ETA 45s"
    assert _format_eta(85) == "ETA 1m25s"
    assert _format_eta(3725) == "ETA 1h02m"
    assert _format_eta(None) == "ETA unknown"
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        published = root / "full-out" / "fastq"
        progress = _FastqProgress({"A.fastq.gz": 1000}, [published])
        line = progress.line(0, 0, speed=0.0)
        assert "0.0 MB/s" in line and "ETA unknown" in line


def test_runner_line_refresh_and_newline_behavior():
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        runtime = root / "runtime"
        published = root / "full-out" / "fastq"
        expected = {"A.fastq.gz": 1000, "B.fastq.gz": 2000}

        class Runner:
            def __init__(self):
                self.occurrence_root = runtime

            def run_full(self, execution_input, attempt_full, attempt_root):
                write(published / "A.fastq.gz", 1000)
                write(runtime / "nextflow-work" / "ab" / "h" / "B.fastq.gz", 500)
                return {"exit_code": 0}

        def run_with_stream(stream):
            original = deliver.sys.stderr
            deliver.sys.stderr = stream
            try:
                return _run_acquisition_with_progress(Runner(), None, root / "full-out", root, expected,
                                                      interval=0.05)
            finally:
                deliver.sys.stderr = original

        tty = FakeStream(tty=True)
        result = run_with_stream(tty)
        assert result["exit_code"] == 0
        # The TTY stream is refreshed in place and ends with a clean newline.
        assert "\r" in tty.getvalue()
        assert tty.getvalue().endswith("\n")
        assert "Downloaded: 1/2 files" in tty.getvalue()
        assert "FASTQ: " in tty.getvalue()

        # Non-TTY output is newline terminated and free of terminal control.
        log = FakeStream(tty=False)
        run_with_stream(log)
        assert "\r" not in log.getvalue()
        assert log.getvalue().endswith("\n")
        assert "FASTQ: " in log.getvalue()


test_numerator_percent_and_cap()
test_duplicate_retry_paths_never_double_count()
test_eta_formatting_and_zero_speed()
test_runner_line_refresh_and_newline_behavior()
print("PASS: v1.6.0 FASTQ byte progress display")
