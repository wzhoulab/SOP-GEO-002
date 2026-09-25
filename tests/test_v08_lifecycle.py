#!/usr/bin/env python3
"""v1.2 portable-bundle lifecycle tests.

The filename is retained only to keep the existing offline test entry point;
the v1.0 platform-toolchain contract is no longer tested.
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import product_lifecycle as lifecycle


class PortableLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = pathlib.Path(tempfile.mkdtemp(prefix="sop-geo-002-v11-lifecycle-"))
        self.dist = self.temp / "dist"
        self.bundle = lifecycle.build_bundle(ROOT, self.dist)

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def home(self, name):
        home = self.temp / name
        home.mkdir()
        return home

    def test_archive_is_one_deterministic_portable_product(self):
        second_dist = self.temp / "dist-second"
        second = lifecycle.build_bundle(ROOT, second_dist)
        self.assertEqual(lifecycle.sha256_file(self.bundle), lifecycle.sha256_file(second))
        self.assertEqual(self.bundle.name, "SOP-GEO-002-v1.2.0.tar.gz")
        self.assertFalse(list(self.dist.glob("*-linux-*.tar.gz")))
        self.assertFalse(list(self.dist.glob("*-darwin-*.tar.gz")))
        with tarfile.open(self.bundle, "r:gz") as archive:
            names = [member.name for member in archive.getmembers()]
        self.assertTrue(names)
        self.assertFalse(any("toolchain" in name or "task-runtime" in name or "conda_explicit" in name for name in names))
        self.assertTrue(any(name.endswith("vendor/fetchngs-1.12.0/LICENSE") for name in names))

    def test_install_uninstall_preserves_host_and_user_data(self):
        home = self.home("install")
        shared = home / "shared-r-library" / "GEOquery"
        shared.mkdir(parents=True)
        data = home / "Lab_Project" / "Public_GEO_RNAseq_FASTQ" / "GSE999"
        data.mkdir(parents=True)
        (shared / "sentinel").write_text("host package\n")
        (data / "sentinel").write_text("formal data\n")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        manifest = json.loads(lifecycle._manifest_path(home).read_text())
        self.assertEqual(manifest["schema_version"], lifecycle.INSTALL_SCHEMA)
        result = subprocess.run(
            [str(home / ".local/bin/SOP-GEO-002"), "--version"],
            env={**os.environ, "HOME": str(home)}, cwd=str(home), text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("SOP-GEO-002 1.2.0", result.stdout)
        self.assertEqual(lifecycle.uninstall(home), "UNINSTALLED")
        self.assertTrue((shared / "sentinel").is_file())
        self.assertTrue((data / "sentinel").is_file())
        self.assertFalse((home / ".local/share/SOP-GEO-002").exists())

    def test_documented_bundle_root_installer(self):
        home = self.home("documented-installer")
        temporary, bundle = lifecycle.extract_archive(self.bundle)
        self.addCleanup(lambda: shutil.rmtree(temporary, ignore_errors=True))
        environment = dict(os.environ)
        for key in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "PYTHONHOME"):
            environment.pop(key, None)
        environment["HOME"] = str(home)
        result = subprocess.run(
            [str(bundle / "SOP-GEO-002"), "--install"], cwd=bundle,
            env=environment,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("INSTALLED", result.stdout)
        self.assertTrue((home / ".local/share/SOP-GEO-002/INSTALL_MANIFEST.json").is_file())
        self.assertFalse(list(bundle.rglob("*.pyc")))
        self.assertFalse(list(bundle.rglob("__pycache__")))

    def test_bundle_root_lifecycle_routes_to_installed_command(self):
        home = self.home("bundle-root-routes")
        temporary, bundle = lifecycle.extract_archive(self.bundle)
        self.addCleanup(lambda: shutil.rmtree(temporary, ignore_errors=True))
        environment = dict(os.environ)
        for key in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "PYTHONHOME"):
            environment.pop(key, None)
        environment["HOME"] = str(home)
        for command, detail in (
            ("--maintain", "installed command at $HOME/.local/bin/SOP-GEO-002 --maintain"),
            ("--upgrade", "installed command at $HOME/.local/bin/SOP-GEO-002 --upgrade"),
        ):
            result = subprocess.run(
                [str(bundle / "SOP-GEO-002"), command], cwd=bundle, env=environment,
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
            )
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn(detail, result.stdout)

    def test_legacy_v10_install_migrates_and_cleans_only_owned_paths(self):
        home = self.home("migration")
        product = home / ".local/share/SOP-GEO-002"
        old_release = product / "releases/1.0.0"
        old_toolchain = product / "toolchains/linux-x86_64"
        old_release.mkdir(parents=True)
        old_toolchain.mkdir(parents=True)
        old_launcher = home / ".local/bin/SOP-GEO-002"
        old_launcher.parent.mkdir(parents=True)
        old_launcher.write_text("#!/bin/sh\nexit 0\n")
        (old_release / "old-release-file").write_text("owned\n")
        (old_toolchain / "old-toolchain-file").write_text("owned\n")
        (home / "Lab_Project").mkdir()
        (home / "Lab_Project/user-data").write_text("preserve\n")

        def record(path):
            return {"path": path.relative_to(home).as_posix(), "type": "file",
                    "mode": format(path.stat().st_mode & 0o777, "04o"),
                    "sha256": lifecycle.sha256_file(path)}

        files = [record(old_release / "old-release-file"), record(old_toolchain / "old-toolchain-file"), record(old_launcher)]
        legacy = {
            "schema_version": lifecycle.LEGACY_INSTALL_SCHEMA, "product": lifecycle.PRODUCT,
            "version": "1.0.0", "platform": "linux-x86_64", "release_identity": "legacy",
            "active_release": "1.0.0", "active_release_path": ".local/share/SOP-GEO-002/releases/1.0.0",
            "toolchain_path": ".local/share/SOP-GEO-002/toolchains/linux-x86_64", "files": files,
        }
        product.mkdir(exist_ok=True)
        lifecycle._manifest_path(home).write_text(json.dumps(legacy))
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "UPGRADED")
        self.assertFalse(old_release.exists())
        self.assertFalse(old_toolchain.exists())
        self.assertTrue((home / "Lab_Project/user-data").is_file())
        self.assertEqual(json.loads(lifecycle._manifest_path(home).read_text())["version"], "1.2.0")

    def test_failed_upgrade_restores_current_release(self):
        home = self.home("rollback")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        changed_source = self.temp / "changed-source"
        shutil.copytree(ROOT, changed_source, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        (changed_source / "README.md").write_text((changed_source / "README.md").read_text() + "\nrollback fixture\n")
        changed_bundle = lifecycle.build_bundle(changed_source, self.temp / "changed-dist")
        changed_temporary, changed_root = lifecycle.extract_archive(changed_bundle)
        before = json.loads(lifecycle._manifest_path(home).read_text())
        original = lifecycle._post_activation_probe
        try:
            lifecycle._post_activation_probe = lambda *_args: (_ for _ in ()).throw(lifecycle.LifecycleError("SMOKE_FAILURE"))
            with self.assertRaises(lifecycle.LifecycleError):
                lifecycle.install_bundle(changed_root, home, upgrade=True, allow_same_version_identity_change=True)
        finally:
            lifecycle._post_activation_probe = original
            shutil.rmtree(changed_temporary, ignore_errors=True)
        after = json.loads(lifecycle._manifest_path(home).read_text())
        self.assertEqual(after, before)
        self.assertTrue((home / ".local/share/SOP-GEO-002/releases/1.2.0").is_dir())
        self.assertFalse(list((home / ".local/share/SOP-GEO-002/releases").glob("*.rollback-*")))

    def test_fresh_install_rejects_foreign_product_content(self):
        home = self.home("collision")
        foreign = home / ".local/share/SOP-GEO-002/foreign.txt"
        foreign.parent.mkdir(parents=True)
        foreign.write_text("do not clobber\n")
        with self.assertRaisesRegex(lifecycle.LifecycleError, "FOREIGN_INSTALLED_CONTENT"):
            lifecycle.install_bundle(self._bundle_root(), home)
        self.assertTrue(foreign.is_file())

    def _bundle_root(self):
        temporary, bundle = lifecycle.extract_archive(self.bundle)
        self.addCleanup(lambda: shutil.rmtree(temporary, ignore_errors=True))
        return bundle


if __name__ == "__main__":
    unittest.main(verbosity=2)
