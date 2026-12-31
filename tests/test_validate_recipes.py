import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate-recipes.py"
SPEC = importlib.util.spec_from_file_location("pur_validator", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validator)


class ValidateRecipeTests(unittest.TestCase):
    def validate(self, changes=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "packages" / "demo"
            package.mkdir(parents=True)
            (package / "build.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            recipe = {
                "schema_version": 1,
                "name": "demo",
                "version": "1.0",
                "description": "Demo package",
                "license": "MIT",
                "homepage": "https://example.com",
                "source": {
                    "url": "https://example.com/demo.tar.gz",
                    "sha256": "0" * 64,
                },
                "build": {"script": "build.sh"},
                "dependencies": {"runtime": [], "build": []},
                "architectures": ["amd64"],
            }
            if changes:
                recipe.update(changes)
            path = package / "recipe.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            validator.ROOT = root
            with contextlib.redirect_stderr(io.StringIO()):
                return validator.validate_recipe(path, set())

    def test_accepts_valid_recipe(self):
        self.assertTrue(self.validate())

    def test_rejects_boolean_schema_version(self):
        self.assertFalse(self.validate({"schema_version": True}))

    def test_rejects_float_schema_version(self):
        self.assertFalse(self.validate({"schema_version": 1.0}))

    def test_rejects_non_string_architecture_without_crashing(self):
        self.assertFalse(self.validate({"architectures": [{"unexpected": "object"}]}))
        self.assertFalse(self.validate({"architectures": [["nested", "list"]]}))

    def test_rejects_duplicate_architectures(self):
        self.assertFalse(self.validate({"architectures": ["amd64", "amd64"]}))


if __name__ == "__main__":
    unittest.main()
