#!/usr/bin/env python3
"""Focused v1.6.0 promoted work-root cleanup boundary tests."""

from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

from deliver import SUCCESS, DeliveryController


def context(work, formal, gse="GSE1", checkpoint="ACCEPTED_FORMAL_CLOSE", publication=SUCCESS, identity=None):
    return SimpleNamespace(work=pathlib.Path(work), formal=pathlib.Path(formal), gse=gse,
                           checkpoint_stage=checkpoint, stages={"publication_state": publication},
                           work_identity=identity)


def accepted_case(root):
    formal = root / "GSE1"
    formal.mkdir()
    work = root / ".GSE1.work.inv-1"
    work.mkdir()
    (work / "full-out").mkdir()
    (work / "full-out" / "payload").write_text("transient\n")
    return formal, work


def test_accepted_success_removes_exact_owned_root():
    controller = DeliveryController()
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        formal, work = accepted_case(root)
        info = work.stat()
        controller._cleanup_promoted_work_root(
            context(work, formal, identity=(info.st_dev, info.st_ino)))
        assert not work.exists() and not work.is_symlink()
        assert formal.is_dir()
        assert (formal).exists()


def test_retention_when_not_accepted_or_not_published():
    controller = DeliveryController()
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        formal, work = accepted_case(root)
        controller._cleanup_promoted_work_root(context(work, formal, checkpoint="PUBLICATION_READY"))
        assert work.is_dir(), "unaccepted checkpoint must retain the work root"
        controller._cleanup_promoted_work_root(context(work, formal, publication="FAILURE"))
        assert work.is_dir(), "failed publication must retain the work root"


def test_refuses_unsafe_or_mismatched_paths():
    controller = DeliveryController()
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        formal = root / "GSE1"
        formal.mkdir()
        # Not a sibling (a child of the formal delivery).
        child = formal / ".GSE1.work.inv"
        child.mkdir()
        controller._cleanup_promoted_work_root(context(child, formal))
        assert child.is_dir()
        # Unexpected name.
        odd = root / ".GSE1.workx.inv"
        odd.mkdir()
        controller._cleanup_promoted_work_root(context(odd, formal))
        assert odd.is_dir()
        # A candidate-named root is never a work root.
        candidate = root / ".GSE1.candidate.inv"
        candidate.mkdir()
        controller._cleanup_promoted_work_root(context(candidate, formal))
        assert candidate.is_dir()
        # Identity mismatch (path swapped after promotion).
        work = root / ".GSE1.work.inv"
        work.mkdir()
        controller._cleanup_promoted_work_root(context(work, formal, identity=(1, 2)))
        assert work.is_dir()
        # Symlinked work root.
        real = root / "real"
        real.mkdir()
        link = root / ".GSE1.work.link"
        link.symlink_to(real)
        controller._cleanup_promoted_work_root(context(link, formal))
        assert link.is_symlink() and real.is_dir()


def test_other_invocations_and_recovery_roots_are_untouched():
    controller = DeliveryController()
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        formal, work = accepted_case(root)
        other = root / ".GSE1.work.inv-2"
        other.mkdir()
        (other / "full-out").mkdir()
        recovery = root / ".GSE1.recovery.20260101T000000Z"
        recovery.mkdir()
        controller._cleanup_promoted_work_root(context(work, formal))
        assert not work.exists()
        assert other.is_dir() and recovery.is_dir()


def test_nested_payload_removal_completes():
    controller = DeliveryController()
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        formal, work = accepted_case(root)
        (work / "nested").mkdir()
        (work / "nested" / "copy").write_text("block\n")
        controller._cleanup_promoted_work_root(context(work, formal))
        assert not work.exists()


test_accepted_success_removes_exact_owned_root()
test_retention_when_not_accepted_or_not_published()
test_refuses_unsafe_or_mismatched_paths()
test_other_invocations_and_recovery_roots_are_untouched()
test_nested_payload_removal_completes()
print("PASS: v1.6.0 promoted work-root cleanup boundary")
