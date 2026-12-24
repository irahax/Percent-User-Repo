import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import pur


def fixture_package(root: Path, name: str = "sample") -> Path:
    directory = root / "packages" / name
    directory.mkdir(parents=True)
    (directory / "build.sh").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    recipe = f"""schema_version = 1
name = "{name}"
version = "1.2.3"
description = "A test recipe"
maintainer = "Test Maintainer"
homepage = "https://example.org/project"
license = "MIT"
category = "utilities"
architectures = ["all"]
status = "active"

[source]
url = "https://example.org/source.tar.gz"
sha256 = "{'a' * 64}"

[build]
script = "build.sh"
artifact = "{name}_1.2.3_all.deb"

[dependencies]
runtime = []
optional = []
build = []
pur = []
"""
    (directory / "pur.toml").write_text(recipe, encoding="utf-8")
    return directory


class RecipeValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "packages").mkdir()
        (self.root / "repository").mkdir()
        (self.root / "repository" / "approvals.json").write_text(
            json.dumps({"schema_version": 1, "packages": {}}), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_empty_repository_is_valid(self) -> None:
        packages, errors = pur.validate_repository(self.root)
        self.assertEqual(packages, {})
        self.assertEqual(errors, [])

    def test_valid_recipe_passes(self) -> None:
        package = fixture_package(self.root)
        data = pur.load_recipe(package)
        self.assertEqual(pur.validate_recipe(data, package), [])
        _, errors = pur.validate_repository(self.root)
        self.assertEqual(errors, [])

    def test_invalid_checksum_is_rejected(self) -> None:
        package = fixture_package(self.root)
        data = pur.load_recipe(package)
        data["source"]["sha256"] = "not-a-checksum"
        self.assertTrue(any("source.sha256" in item for item in pur.validate_recipe(data, package)))

    def test_directory_must_match_recipe_name(self) -> None:
        package = fixture_package(self.root, "different")
        text = (package / "pur.toml").read_text().replace('name = "different"', 'name = "other"')
        (package / "pur.toml").write_text(text)
        _, errors = pur.validate_repository(self.root)
        self.assertTrue(any("directory name must equal" in item for item in errors))

    def test_unapproved_recipe_does_not_enter_index(self) -> None:
        fixture_package(self.root)
        index = pur.make_index(self.root)
        self.assertEqual(index["package_count"], 0)
        self.assertEqual(index["packages"], [])

    def test_only_exact_approved_version_enters_index(self) -> None:
        fixture_package(self.root)
        approvals = {
            "schema_version": 1,
            "packages": {
                "sample": {
                    "version": "1.2.3",
                    "approved_by": "@maintainer",
                    "approved_at": "2026-12-24"
                }
            }
        }
        (self.root / "repository" / "approvals.json").write_text(json.dumps(approvals))
        index = pur.make_index(self.root)
        self.assertEqual(index["package_count"], 1)
        self.assertEqual(index["packages"][0]["name"], "sample")

    def test_stale_approval_blocks_index(self) -> None:
        fixture_package(self.root)
        approvals = {
            "schema_version": 1,
            "packages": {
                "sample": {
                    "version": "1.0.0",
                    "approved_by": "@maintainer",
                    "approved_at": "2026-12-24"
                }
            }
        }
        (self.root / "repository" / "approvals.json").write_text(json.dumps(approvals))
        with self.assertRaises(pur.PurError):
            pur.make_index(self.root)

    def test_pur_dependency_cycle_is_rejected(self) -> None:
        first = fixture_package(self.root, "first")
        second = fixture_package(self.root, "second")
        for directory, dep in ((first, "second"), (second, "first")):
            text = (directory / "pur.toml").read_text().replace("pur = []", f'pur = ["{dep}"]')
            (directory / "pur.toml").write_text(text)
        _, errors = pur.validate_repository(self.root)
        self.assertTrue(any("dependency cycle" in item for item in errors))

    def test_dependency_build_order_is_dependency_first(self) -> None:
        first = fixture_package(self.root, "first")
        fixture_package(self.root, "second")
        text = (first / "pur.toml").read_text().replace("pur = []", 'pur = ["second"]')
        (first / "pur.toml").write_text(text)
        packages, errors = pur.validate_repository(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(pur.dependency_order(packages, "first"), ["second", "first"])

    def test_duplicate_artifact_names_are_rejected(self) -> None:
        first = fixture_package(self.root, "first")
        second = fixture_package(self.root, "second")
        first_text = (first / "pur.toml").read_text()
        second_text = (second / "pur.toml").read_text()
        second_text = second_text.replace("second_1.2.3_all.deb", "first_1.2.3_all.deb")
        (second / "pur.toml").write_text(second_text)
        _, errors = pur.validate_repository(self.root)
        self.assertTrue(any("already declared by first" in item for item in errors))

    def test_self_dependency_is_rejected(self) -> None:
        package = fixture_package(self.root)
        text = (package / "pur.toml").read_text().replace("runtime = []", 'runtime = ["sample"]')
        (package / "pur.toml").write_text(text)
        _, errors = pur.validate_repository(self.root)
        self.assertTrue(any("cannot depend on itself" in item for item in errors))

    def test_build_script_path_with_spaces_is_rejected(self) -> None:
        package = fixture_package(self.root)
        (package / "build.sh").rename(package / "build script.sh")
        text = (package / "pur.toml").read_text().replace('script = "build.sh"', 'script = "build script.sh"')
        (package / "pur.toml").write_text(text)
        data = pur.load_recipe(package)
        self.assertTrue(any("build.script may contain only" in item for item in pur.validate_recipe(data, package)))

    def test_build_script_bash_syntax_is_checked_without_execution(self) -> None:
        package = fixture_package(self.root)
        (package / "build.sh").write_text("#!/usr/bin/env bash\nif then\n")
        data = pur.load_recipe(package)
        self.assertTrue(any("invalid Bash syntax" in item for item in pur.validate_recipe(data, package)))

    def test_tar_path_traversal_is_rejected(self) -> None:
        archive = self.root / "unsafe.tar"
        with tarfile.open(archive, "w") as handle:
            member = tarfile.TarInfo("../outside.txt")
            member.size = 0
            handle.addfile(member, io.BytesIO())
        destination = self.root / "extract"
        with self.assertRaises(pur.PurError):
            pur.safe_extract_tar(archive, destination)
        self.assertFalse((self.root / "outside.txt").exists())

    def test_index_writer_creates_valid_repository_and_site_indexes(self) -> None:
        repository_index = pur.write_index(self.root)
        site_index = self.root / "site" / "data" / "index.json"
        pur.write_index(self.root, site_index)
        self.assertTrue(repository_index.is_file())
        self.assertTrue(site_index.is_file())
        generated = json.loads(repository_index.read_text())
        self.assertEqual(generated["schema_version"], 1)
        self.assertEqual(generated["package_count"], 0)


if __name__ == "__main__":
    unittest.main()
