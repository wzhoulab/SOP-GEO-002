#!/usr/bin/env python3
"""Portable-bundle lifecycle tests for the current candidate.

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
sys.path.insert(0, str(ROOT / "lifecycle"))

import lifecycle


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
        self.assertEqual(self.bundle.name, f"SOP-GEO-002-v{lifecycle.VERSION}.tar.gz")
        self.assertFalse(list(self.dist.glob("*-linux-*.tar.gz")))
        self.assertFalse(list(self.dist.glob("*-darwin-*.tar.gz")))
        with tarfile.open(self.bundle, "r:gz") as archive:
            names = [member.name for member in archive.getmembers()]
        self.assertTrue(names)
        self.assertFalse(any("toolchain" in name or "task-runtime" in name or "conda_explicit" in name for name in names))
        self.assertTrue(any(name.endswith("vendor/fetchngs-1.13.0/LICENSE") for name in names))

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
        self.assertEqual(f"SOP-GEO-002 {lifecycle.VERSION}", result.stdout.strip())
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
            ("--upgrade", "run from your home directory"),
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
        self.assertEqual(json.loads(lifecycle._manifest_path(home).read_text())["version"], lifecycle.VERSION)

    def test_identical_upgrade_is_noop(self):
        home = self.home("rollback")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        changed_root = self._bundle_root()
        before = json.loads(lifecycle._manifest_path(home).read_text())
        self.assertEqual(lifecycle.install_bundle(changed_root, home, upgrade=True), "NOOP")
        after = json.loads(lifecycle._manifest_path(home).read_text())
        self.assertEqual(after, before)
        self.assertTrue((home / ".local/share/SOP-GEO-002/releases" / lifecycle.VERSION).is_dir())
        self.assertFalse(list((home / ".local/share/SOP-GEO-002/releases").glob("*.rollback-*")))

    def test_legacy_transition_probe_does_not_leak_into_current_release(self):
        home = self.home("legacy-transition-probe")
        self._install_command(home)
        product = home / ".local/share/SOP-GEO-002"
        launcher = home / ".local/bin/SOP-GEO-002"

        # The bounded verbose probe belongs to the historical v1.5.1 upgrade
        # transaction. The current release must always report the routine
        # one-line version, including while old transactional state is present.
        (product / "releases/1.5.1").mkdir()
        (product / "transactions/.tx-legacy-probe").mkdir()
        (home / ".local/bin/SOP-GEO-002.rollback-legacy-probe").write_text("old launcher\n")
        (product / "lifecycle.py.rollback-legacy-probe").write_text("old lifecycle\n")
        environment = {**os.environ, "HOME": str(home)}
        transition = subprocess.run([str(launcher), "--version"], cwd=home, env=environment,
                                    text=True, capture_output=True)
        self.assertEqual(transition.returncode, 0, transition.stdout + transition.stderr)
        self.assertEqual(transition.stdout.strip(), f"SOP-GEO-002 {lifecycle.VERSION}")

        shutil.rmtree(product / "transactions/.tx-legacy-probe")
        (home / ".local/bin/SOP-GEO-002.rollback-legacy-probe").unlink()
        (product / "lifecycle.py.rollback-legacy-probe").unlink()
        (product / "releases/1.5.1").rmdir()
        routine = subprocess.run([str(launcher), "--version"], cwd=home, env=environment,
                                 text=True, capture_output=True)
        self.assertEqual(routine.returncode, 0, routine.stdout + routine.stderr)
        self.assertEqual(routine.stdout.strip(), f"SOP-GEO-002 {lifecycle.VERSION}")

    def test_same_version_different_identity_is_rejected(self):
        home = self.home("same-version-conflict")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        before = lifecycle._manifest_path(home).read_bytes()
        altered = self.temp / "altered-source"
        shutil.copytree(ROOT, altered, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        (altered / "README.md").write_text((altered / "README.md").read_text() + "\nidentity change\n")
        archive = lifecycle.build_bundle(altered, self.temp / "altered-dist")
        extracted, bundle = lifecycle.extract_archive(archive)
        self.addCleanup(lambda: shutil.rmtree(extracted, ignore_errors=True))
        with self.assertRaisesRegex(lifecycle.LifecycleError, "SAME_VERSION_IDENTITY_CONFLICT"):
            lifecycle.install_bundle(bundle, home, upgrade=True)
        self.assertEqual(lifecycle._manifest_path(home).read_bytes(), before)

    def test_upgrade_preserves_foreign_empty_directory(self):
        home = self.home("upgrade-foreign-directory")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        foreign = home / ".local/share/SOP-GEO-002/releases" / lifecycle.VERSION / "user-empty-dir"
        foreign.mkdir()
        with self.assertRaisesRegex(lifecycle.LifecycleError, "FOREIGN_INSTALLED_CONTENT"):
            lifecycle.install_bundle(self._bundle_root(), home, upgrade=True)
        self.assertTrue(foreign.is_dir())
        self.assertTrue(lifecycle._manifest_path(home).is_file())

    def test_confirmed_uninstall_allows_missing_payload_and_keeps_unlisted_file(self):
        home = self.home("uninstall-owned")
        self._install_command(home)
        release = home / ".local/share/SOP-GEO-002/releases" / lifecycle.VERSION
        (release / "README.md").unlink()
        (release / "python/runtime_preflight.py").unlink()
        foreign = release / "user-note.txt"
        foreign.write_text("preserve\n")
        foreign_empty_dir = release / "user-empty-dir"
        foreign_empty_dir.mkdir()
        data = home / "Lab_Project/keep.txt"
        data.parent.mkdir()
        data.write_text("user data\n")
        launcher = home / ".local/bin/SOP-GEO-002"
        env = {**os.environ, "HOME": str(home)}
        for answer in ("\n", "N\n", ""):
            cancelled = subprocess.run([str(launcher), "--uninstall"], cwd=home, env=env,
                                       input=answer, text=True, capture_output=True)
            self.assertEqual(cancelled.returncode, 0, cancelled.stdout + cancelled.stderr)
            self.assertIn("Continue uninstall? [Y/N]", cancelled.stdout)
            self.assertIn("UNINSTALL_CANCELLED", cancelled.stdout)
            self.assertTrue(lifecycle._manifest_path(home).is_file())
        removed = subprocess.run([str(launcher), "--uninstall"], cwd=home, env=env,
                                 input="yEs\n", text=True, capture_output=True)
        self.assertEqual(removed.returncode, 0, removed.stdout + removed.stderr)
        self.assertIn("UNINSTALLED", removed.stdout)
        self.assertIn("retained unlisted content", removed.stdout)
        self.assertTrue(foreign.is_file())
        self.assertTrue(foreign_empty_dir.is_dir())
        self.assertIn(str(foreign_empty_dir), removed.stdout)
        self.assertFalse(launcher.exists())
        self.assertEqual(data.read_text(), "user data\n")

    def test_installed_uninstall_restores_controls_and_retries_after_deletion_fault(self):
        # The fault runs in the real installed command's interpreter. The retry
        # is a new, unmodified entry, so a preloaded payload cannot mask R1.
        for victim, error in ((f"releases/{lifecycle.VERSION}/python/runtime_preflight.py", "OSError"),
                              ("lifecycle.py", "KeyboardInterrupt")):
            with self.subTest(victim=victim):
                home = self.home("interrupted-" + error)
                self._install_command(home)
                product = home / ".local/share/SOP-GEO-002"
                launcher = home / ".local/bin/SOP-GEO-002"
                controls = [launcher, product / "lifecycle.py", lifecycle._manifest_path(home),
                            product / f"releases/{lifecycle.VERSION}/RELEASE_MANIFEST.json"]
                before = {path: (path.read_bytes(), path.stat().st_mode) for path in controls}
                data = home / "Lab_Project/keep.txt"
                data.parent.mkdir()
                data.write_text("preserve after interruption\n")
                foreign = product / "user-note.txt"
                foreign.write_text("unlisted\n")
                fault = self.temp / ("fault-" + error)
                fault.mkdir()
                (fault / "sitecustomize.py").write_text(
                    "import pathlib\n"
                    "original_unlink = pathlib.Path.unlink\n"
                    f"controlled_target = pathlib.Path({str(product / victim)!r}).resolve()\n"
                    "def controlled_unlink(path, *args, **kwargs):\n"
                    "    result = original_unlink(path, *args, **kwargs)\n"
                    "    if path.resolve() == controlled_target:\n"
                    f"        raise {error}('controlled deletion fault after removal')\n"
                    "    return result\n"
                    "pathlib.Path.unlink = controlled_unlink\n")
                clean_env = {key: value for key, value in os.environ.items()
                             if key not in {"PYTHONPATH", "PYTHONHOME"}}
                clean_env["HOME"] = str(home)
                stopped = subprocess.run([str(launcher), "--uninstall"], cwd=home,
                                         env={**clean_env, "PYTHONPATH": str(fault)},
                                         input="Y\n", text=True, capture_output=True)
                self.assertEqual(stopped.returncode, 2, stopped.stdout + stopped.stderr)
                self.assertIn("UNINSTALL_INCOMPLETE", stopped.stderr)
                self.assertFalse((product / f"releases/{lifecycle.VERSION}/python/runtime_preflight.py").exists())
                for path, expected in before.items():
                    self.assertEqual((path.read_bytes(), path.stat().st_mode), expected)
                retried = subprocess.run([str(launcher), "--uninstall"], cwd=home,
                                         env=clean_env, input="Y\n", text=True, capture_output=True)
                self.assertEqual(retried.returncode, 0, retried.stdout + retried.stderr)
                self.assertIn("UNINSTALLED", retried.stdout)
                self.assertFalse(launcher.exists())
                self.assertFalse(lifecycle._manifest_path(home).exists())
                self.assertEqual(data.read_text(), "preserve after interruption\n")
                self.assertEqual(foreign.read_text(), "unlisted\n")

    def test_installed_uninstall_rejects_changed_or_symlink_payload(self):
        for changed in ("bytes", "symlink"):
            with self.subTest(changed=changed):
                home = self.home("changed-" + changed)
                self._install_command(home)
                payload = home / ".local/share/SOP-GEO-002/releases" / lifecycle.VERSION / "python/runtime_preflight.py"
                outside = home / "user-file.txt"
                outside.write_text("preserve\n")
                if changed == "bytes":
                    payload.write_text("raise RuntimeError('must not import changed payload')\n")
                else:
                    payload.unlink()
                    payload.symlink_to(outside)
                result = subprocess.run([str(home / ".local/bin/SOP-GEO-002"), "--uninstall"],
                                        cwd=home, env={**os.environ, "HOME": str(home)},
                                        input="Y\n", text=True, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("MANAGED_FILE_CHANGED", result.stderr)
                self.assertNotIn("Continue uninstall?", result.stdout)
                self.assertTrue(lifecycle._manifest_path(home).is_file())
                self.assertEqual(outside.read_text(), "preserve\n")

    def test_missing_lifecycle_cannot_claim_uninstalled(self):
        home = self.home("missing-lifecycle")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        (home / ".local/share/SOP-GEO-002/lifecycle.py").unlink()
        result = subprocess.run([str(home / ".local/bin/SOP-GEO-002"), "--uninstall"],
                                cwd=home, env={**os.environ, "HOME": str(home)},
                                input="Y\n", text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("lifecycle is missing", result.stderr)
        self.assertTrue(lifecycle._manifest_path(home).is_file())

    def test_uninstall_rejects_redirected_release_directory(self):
        home = self.home("redirected-release")
        self.assertEqual(lifecycle.install_bundle(self._bundle_root(), home), "INSTALLED")
        release = home / ".local/share/SOP-GEO-002/releases" / lifecycle.VERSION
        redirected = home / "redirected-user-data"
        shutil.copytree(release, redirected)
        shutil.rmtree(release)
        release.symlink_to(redirected, target_is_directory=True)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "INSTALL_PARENT_SYMLINK"):
            lifecycle.uninstall(home)
        self.assertTrue((redirected / "README.md").is_file())
        self.assertTrue(lifecycle._manifest_path(home).is_file())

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

    def _install_command(self, home):
        bundle = self._bundle_root()
        result = subprocess.run([str(bundle / "SOP-GEO-002"), "--install"], cwd=bundle,
                                env={**os.environ, "HOME": str(home)},
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("INSTALLED", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
