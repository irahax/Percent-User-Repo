#!/usr/bin/env python3
"""Validate PUR recipe metadata without executing community build scripts."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "packages"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{0,127}$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
ALLOWED_ARCHES = {"amd64", "arm64", "armhf", "i386", "riscv64", "all"}


def fail(path: Path, message: str) -> None:
    print(f"[FAIL] {path.relative_to(ROOT)}: {message}", file=sys.stderr)


def valid_https(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def validate_recipe(path: Path, seen: set[str]) -> bool:
    ok = True

    def error(message: str) -> None:
        nonlocal ok
        ok = False
        fail(path, message)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        error(f"cannot read valid UTF-8 JSON ({exc})")
        return False

    if not isinstance(data, dict):
        error("recipe root must be a JSON object")
        return False

    required = {"schema_version", "name", "version", "description", "license", "homepage", "source", "build", "dependencies"}
    missing = sorted(required - data.keys())
    if missing:
        error("missing fields: " + ", ".join(missing))

    # bool is a subclass of int in Python, so use an exact type check here.
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        error("schema_version must be integer 1")

    name = data.get("name")
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        error("name must be a lowercase package identifier")
    else:
        if path.parent.name != name:
            error(f"directory name must match package name {name!r}")
        if name in seen:
            error(f"duplicate package name {name!r}")
        seen.add(name)

    for key, limit in (("version", 128), ("description", 240), ("license", 128)):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            error(f"{key} must be a non-empty string of at most {limit} characters")

    if not valid_https(data.get("homepage")):
        error("homepage must be an HTTPS URL")

    source = data.get("source")
    if not isinstance(source, dict):
        error("source must be an object")
    else:
        if not valid_https(source.get("url")):
            error("source.url must be an HTTPS URL")
        checksum = source.get("sha256")
        if not isinstance(checksum, str) or not SHA256_RE.fullmatch(checksum):
            error("source.sha256 must contain exactly 64 hexadecimal characters")

    build = data.get("build")
    if not isinstance(build, dict):
        error("build must be an object")
    else:
        script = build.get("script")
        if not isinstance(script, str) or not script or script.startswith("/"):
            error("build.script must be a relative path")
        else:
            candidate = (path.parent / script).resolve()
            package_root = path.parent.resolve()
            if not candidate.is_relative_to(package_root):
                error("build.script must not escape its package directory")
            elif not candidate.is_file():
                error(f"build script does not exist: {script}")

    dependencies = data.get("dependencies")
    if not isinstance(dependencies, dict):
        error("dependencies must be an object")
    else:
        for group in ("runtime", "build"):
            values = dependencies.get(group)
            if not isinstance(values, list) or any(
                not isinstance(item, str) or not NAME_RE.fullmatch(item) for item in values
            ):
                error(f"dependencies.{group} must be an array of package identifiers")
            elif len(values) != len(set(values)):
                error(f"dependencies.{group} contains duplicates")

    arches = data.get("architectures", [])
    if not isinstance(arches, list):
        error("architectures must be an array of supported architecture names")
    elif any(not isinstance(item, str) or item not in ALLOWED_ARCHES for item in arches):
        error("architectures contains an unsupported architecture")
    elif len(arches) != len(set(arches)):
        error("architectures contains duplicate entries")

    return ok


def main() -> int:
    if not PACKAGES.exists():
        print("No PUR packages directory yet; recipe metadata checks passed.")
        return 0

    recipes = sorted(PACKAGES.glob("*/recipe.json"))
    seen: set[str] = set()
    failed = 0
    for recipe in recipes:
        if not validate_recipe(recipe, seen):
            failed += 1

    if failed:
        print(f"PUR validation failed: {failed} invalid recipe(s).", file=sys.stderr)
        return 1

    print(f"PUR validation passed: {len(recipes)} recipe(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
