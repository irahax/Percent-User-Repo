#!/usr/bin/env python3
"""PUR tooling: validate recipes, create the approved index, and sandbox builds."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = ROOT / "packages"
APPROVALS_FILE = ROOT / "repository" / "approvals.json"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{0,62}$")
VERSION_RE = re.compile(r"^[0-9][A-Za-z0-9.+:~_-]{0,127}$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
DEPENDENCY_RE = NAME_RE
CATEGORIES = {"audio", "development", "editors", "games", "graphics", "internet",
              "multimedia", "system", "utilities", "other"}
ARCHITECTURES = {"all", "amd64", "arm64", "armhf", "i386", "riscv64"}
STATUSES = {"testing", "active", "deprecated"}
MAX_SOURCE_BYTES = 512 * 1024 * 1024
MAX_EXTRACTED_BYTES = 1024 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 100_000


class PurError(Exception):
    """Expected user-facing PUR error."""


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _safe_child(base: Path, relative: str) -> Path:
    item = PurePosixPath(relative)
    if item.is_absolute() or not item.parts or any(part in {"", ".", ".."} for part in item.parts):
        raise PurError(f"unsafe relative path: {relative!r}")
    target = (base / Path(*item.parts)).resolve()
    if not target.is_relative_to(base.resolve()):
        raise PurError(f"path escapes package directory: {relative!r}")
    return target


def load_recipe(package_dir: Path) -> dict[str, Any]:
    recipe_file = package_dir / "pur.toml"
    if not recipe_file.is_file() or recipe_file.is_symlink():
        raise PurError(f"{package_dir}: missing regular pur.toml")
    try:
        with recipe_file.open("rb") as handle:
            value = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise PurError(f"{recipe_file}: {exc}") from exc
    if not isinstance(value, dict):
        raise PurError(f"{recipe_file}: top-level TOML value must be a table")
    return value


def validate_recipe(data: dict[str, Any], package_dir: Path) -> list[str]:
    errors: list[str] = []
    top = {"schema_version", "name", "version", "description", "maintainer",
           "homepage", "license", "category", "architectures", "status",
           "source", "build", "dependencies"}
    unknown = sorted(set(data) - top)
    if unknown:
        errors.append("unknown top-level keys: " + ", ".join(unknown))
    missing = sorted(top - set(data))
    if missing:
        errors.append("missing required keys: " + ", ".join(missing))
    if data.get("schema_version") != 1:
        errors.append("schema_version must be integer 1")

    name = data.get("name")
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        errors.append("name must match [a-z0-9][a-z0-9+.-]{0,62}")
    version = data.get("version")
    if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
        errors.append("version must use the documented Debian-compatible version character set")
    for field, limit in (("description", 500), ("maintainer", 160), ("license", 120)):
        value = data.get(field)
        if not _is_text(value) or len(value) > limit:
            errors.append(f"{field} must be a non-empty string of at most {limit} characters")

    homepage = data.get("homepage")
    if _is_text(homepage):
        parsed = urllib.parse.urlparse(homepage)
        if parsed.scheme not in {"https", "http"} or not parsed.netloc or parsed.username or parsed.password:
            errors.append("homepage must be an HTTP(S) URL without embedded credentials")

    if data.get("category") not in CATEGORIES:
        errors.append("category must be one of: " + ", ".join(sorted(CATEGORIES)))
    architectures = data.get("architectures")
    if not isinstance(architectures, list) or not architectures:
        errors.append("architectures must be a non-empty array")
    elif any(not isinstance(a, str) or a not in ARCHITECTURES for a in architectures):
        errors.append("architectures contains an unsupported value")
    elif len(set(architectures)) != len(architectures):
        errors.append("architectures must not contain duplicates")
    elif "all" in architectures and len(architectures) > 1:
        errors.append("architecture 'all' cannot be combined with machine architectures")
    if data.get("status") not in STATUSES:
        errors.append("status must be testing, active, or deprecated")

    source = data.get("source")
    if not isinstance(source, dict):
        errors.append("source must be a table")
    else:
        if set(source) != {"url", "sha256"}:
            errors.append("source must contain only url and sha256")
        source_url = source.get("url")
        parsed = urllib.parse.urlparse(source_url) if isinstance(source_url, str) else None
        if not parsed or parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            errors.append("source.url must be an HTTPS URL without embedded credentials")
        digest = source.get("sha256")
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            errors.append("source.sha256 must contain exactly 64 hexadecimal characters")

    build = data.get("build")
    if not isinstance(build, dict):
        errors.append("build must be a table")
    else:
        if set(build) != {"script", "artifact"}:
            errors.append("build must contain only script and artifact")
        script = build.get("script")
        if not isinstance(script, str):
            errors.append("build.script must be a relative file path")
        else:
            if not re.fullmatch(r"[A-Za-z0-9._/-]+", script):
                errors.append("build.script may contain only letters, digits, dot, underscore, slash and hyphen")
            try:
                script_path = _safe_child(package_dir, script)
                if not script_path.is_file() or script_path.is_symlink():
                    errors.append("build.script must point to a regular file inside the package directory")
                else:
                    bash = shutil.which("bash")
                    if not bash:
                        errors.append("bash is required to validate the build recipe syntax")
                    else:
                        syntax = subprocess.run([bash, "-n", str(script_path)],
                                                capture_output=True, text=True, check=False, timeout=15)
                        if syntax.returncode:
                            detail = syntax.stderr.strip().splitlines()
                            errors.append("build.script has invalid Bash syntax" +
                                          (": " + detail[-1] if detail else ""))
            except (PurError, subprocess.TimeoutExpired) as exc:
                errors.append(str(exc) if isinstance(exc, PurError) else "build.script syntax check timed out")
        artifact = build.get("artifact")
        if (not isinstance(artifact, str) or Path(artifact).name != artifact
                or not artifact.endswith(".deb")
                or not re.fullmatch(r"[A-Za-z0-9+._-]+\.deb", artifact)):
            errors.append("build.artifact must be a simple .deb filename")

    dependencies = data.get("dependencies")
    if not isinstance(dependencies, dict):
        errors.append("dependencies must be a table")
    else:
        expected = {"runtime", "optional", "build", "pur"}
        if set(dependencies) != expected:
            errors.append("dependencies must contain runtime, optional, build, and pur arrays")
        for group in sorted(expected):
            values = dependencies.get(group)
            if not isinstance(values, list):
                errors.append(f"dependencies.{group} must be an array")
                continue
            if any(not isinstance(item, str) or not DEPENDENCY_RE.fullmatch(item) for item in values):
                errors.append(f"dependencies.{group} contains an invalid package name")
            elif len(set(values)) != len(values):
                errors.append(f"dependencies.{group} must not contain duplicates")
    return errors


def reject_symlinks(directory: Path) -> None:
    for item in directory.rglob("*"):
        if item.is_symlink():
            raise PurError(f"symbolic links are not allowed in build recipes: {item.relative_to(directory)}")


def discover_packages(root: Path = ROOT) -> dict[str, tuple[Path, dict[str, Any]]]:
    package_root = root / "packages"
    found: dict[str, tuple[Path, dict[str, Any]]] = {}
    if not package_root.exists():
        return found
    for directory in sorted(package_root.iterdir()):
        if not directory.is_dir() or directory.name.startswith("."):
            continue
        data = load_recipe(directory)
        name = data.get("name")
        key = name if isinstance(name, str) else directory.name
        if key in found:
            raise PurError(f"duplicate package name: {key}")
        found[key] = (directory, data)
    return found


def validate_repository(root: Path = ROOT) -> tuple[dict[str, tuple[Path, dict[str, Any]]], list[str]]:
    errors: list[str] = []
    package_root = root / "packages"
    found: dict[str, tuple[Path, dict[str, Any]]] = {}
    if package_root.exists():
        for directory in sorted(package_root.iterdir()):
            if not directory.is_dir() or directory.name.startswith("."):
                continue
            if directory.is_symlink():
                errors.append(f"{directory}: package directories may not be symlinks")
                continue
            try:
                data = load_recipe(directory)
            except PurError as exc:
                errors.append(str(exc))
                continue
            name = data.get("name") if isinstance(data.get("name"), str) else directory.name
            if name in found:
                errors.append(f"duplicate package name: {name}")
                continue
            found[name] = (directory, data)
            for problem in validate_recipe(data, directory):
                errors.append(f"{directory.name}: {problem}")
            if name != directory.name:
                errors.append(f"{directory.name}: directory name must equal recipe name {name!r}")
            try:
                reject_symlinks(directory)
            except PurError as exc:
                errors.append(str(exc))

    for name, (_, data) in found.items():
        deps = data.get("dependencies", {})
        if not isinstance(deps, dict):
            continue
        for dependency in deps.get("pur", []) if isinstance(deps.get("pur", []), list) else []:
            if dependency not in found:
                errors.append(f"{name}: unknown PUR dependency {dependency!r}")
            elif dependency == name:
                errors.append(f"{name}: package cannot depend on itself")

    # A cycle in PUR-to-PUR dependencies can never be built in dependency order.
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str, trail: list[str]) -> None:
        if name in visiting:
            errors.append("PUR dependency cycle: " + " -> ".join(trail + [name]))
            return
        if name in visited or name not in found:
            return
        visiting.add(name)
        deps = found[name][1].get("dependencies", {})
        refs = deps.get("pur", []) if isinstance(deps, dict) else []
        if isinstance(refs, list):
            for dependency in refs:
                if isinstance(dependency, str):
                    visit(dependency, trail + [name])
        visiting.remove(name)
        visited.add(name)

    for name in sorted(found):
        visit(name, [])

    for name, (_, data) in found.items():
        dependencies = data.get("dependencies", {})
        if isinstance(dependencies, dict):
            for group in ("runtime", "optional", "build"):
                values = dependencies.get(group, [])
                if isinstance(values, list) and name in values:
                    errors.append(f"{name}: package cannot depend on itself in dependencies.{group}")

    # Artifact names are repository-wide, because dependency builds share dist/.
    artifact_owners: dict[str, str] = {}
    for name, (_, data) in found.items():
        build = data.get("build", {})
        artifact = build.get("artifact") if isinstance(build, dict) else None
        if isinstance(artifact, str):
            previous = artifact_owners.get(artifact)
            if previous:
                errors.append(f"{name}: build artifact {artifact!r} is already declared by {previous}")
            else:
                artifact_owners[artifact] = name
    return found, errors


def load_approvals(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    path = root / "repository" / "approvals.json"
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PurError(f"cannot read approval registry {path}: {exc}") from exc
    if not isinstance(document, dict) or document.get("schema_version") != 1:
        raise PurError("approval registry must be an object with schema_version 1")
    packages = document.get("packages")
    if not isinstance(packages, dict):
        raise PurError("approval registry packages must be an object")
    for name, record in packages.items():
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise PurError(f"invalid package name in approval registry: {name!r}")
        if not isinstance(record, dict) or set(record) != {"version", "approved_by", "approved_at"}:
            raise PurError(f"{name}: approval record must contain version, approved_by, approved_at")
        if not isinstance(record["version"], str) or not VERSION_RE.fullmatch(record["version"]):
            raise PurError(f"{name}: invalid approved version")
        if not _is_text(record["approved_by"]):
            raise PurError(f"{name}: approved_by must be non-empty")
        try:
            date.fromisoformat(record["approved_at"])
        except (TypeError, ValueError):
            raise PurError(f"{name}: approved_at must be YYYY-MM-DD")
    return packages


def make_index(root: Path = ROOT) -> dict[str, Any]:
    packages, errors = validate_repository(root)
    if errors:
        raise PurError("repository validation failed:\n- " + "\n- ".join(errors))
    approvals = load_approvals(root)
    index: list[dict[str, Any]] = []
    for name, approval in sorted(approvals.items()):
        if name not in packages:
            raise PurError(f"approval for {name} has no matching package recipe")
        _, data = packages[name]
        if data.get("status") != "active":
            raise PurError(f"{name}: approved recipes must have status = active")
        if data.get("version") != approval["version"]:
            raise PurError(f"{name}: approved version {approval['version']} does not match recipe version {data.get('version')}; re-review required")
        index.append({
            "name": name,
            "version": data["version"],
            "description": data["description"],
            "maintainer": data["maintainer"],
            "homepage": data["homepage"],
            "license": data["license"],
            "category": data["category"],
            "architectures": data["architectures"],
            "status": data["status"],
            "source": data["source"],
            "dependencies": data["dependencies"],
            "recipe": f"packages/{name}/pur.toml",
            "approved_by": approval["approved_by"],
            "approved_at": approval["approved_at"],
        })
    return {
        "schema_version": 1,
        "repository": "PUR",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "package_count": len(index),
        "packages": index,
    }


def write_index(root: Path = ROOT, output: Path | None = None) -> Path:
    target = output or (root / "repository" / "index.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(make_index(root), ensure_ascii=False, indent=2) + "\n"
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(data, encoding="utf-8")
    os.replace(temporary, target)
    return target


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_source(recipe: dict[str, Any], target: Path) -> str:
    url = recipe["source"]["url"]
    request = urllib.request.Request(url, headers={"User-Agent": "PUR-builder/1"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            final = urllib.parse.urlparse(response.geturl())
            if final.scheme != "https":
                raise PurError("source download redirected away from HTTPS")
            length = response.headers.get("Content-Length")
            if length and int(length) > MAX_SOURCE_BYTES:
                raise PurError("source archive exceeds the 512 MiB download limit")
            total = 0
            with target.open("wb") as handle:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_SOURCE_BYTES:
                        raise PurError("source archive exceeds the 512 MiB download limit")
                    handle.write(chunk)
    except PurError:
        raise
    except Exception as exc:
        raise PurError(f"source download failed: {exc}") from exc
    actual = sha256_file(target)
    expected = recipe["source"]["sha256"].lower()
    if actual != expected:
        target.unlink(missing_ok=True)
        raise PurError(f"source checksum mismatch: expected {expected}, received {actual}")
    return actual


def safe_extract_tar(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    total_size = 0
    count = 0
    root = destination.resolve()
    try:
        with tarfile.open(archive, mode="r:*") as handle:
            for member in handle:
                count += 1
                if count > MAX_ARCHIVE_MEMBERS:
                    raise PurError("source archive contains too many entries")
                name = PurePosixPath(member.name)
                if name.is_absolute() or any(part == ".." for part in name.parts):
                    raise PurError(f"unsafe path in source archive: {member.name!r}")
                if member.issym() or member.islnk() or member.isdev() or member.isfifo():
                    raise PurError(f"links and special files are not allowed in source archives: {member.name!r}")
                target = (destination / Path(*[p for p in name.parts if p not in {"", "."}])).resolve()
                if not target.is_relative_to(root):
                    raise PurError(f"archive entry escapes extraction directory: {member.name!r}")
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if not member.isfile():
                    raise PurError(f"unsupported archive entry: {member.name!r}")
                total_size += member.size
                if total_size > MAX_EXTRACTED_BYTES:
                    raise PurError("source archive expands beyond the 1 GiB extraction limit")
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    raise PurError(f"duplicate archive path: {member.name!r}")
                source = handle.extractfile(member)
                if source is None:
                    raise PurError(f"cannot read archive member: {member.name!r}")
                with source, target.open("xb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
                target.chmod(member.mode & 0o755)
                os.utime(target, (0, 0))
            directories = [item for item in destination.rglob("*") if item.is_dir()]
            for directory in sorted(directories, key=lambda item: len(item.parts), reverse=True):
                os.utime(directory, (0, 0))
            os.utime(destination, (0, 0))
    except PurError:
        raise
    except (OSError, tarfile.TarError) as exc:
        raise PurError(f"cannot extract source archive: {exc}") from exc


def _sandbox_command(work: Path, recipe: dict[str, Any], architecture: str) -> list[str]:
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise PurError("bubblewrap is required; install the bwrap package. No unsandboxed fallback is available.")
    command = [bwrap, "--die-with-parent", "--unshare-all", "--new-session",
               "--cap-drop", "ALL", "--ro-bind", "/usr", "/usr"]
    for system_path in ("/bin", "/lib", "/lib64"):
        if os.path.islink(system_path):
            command += ["--symlink", os.readlink(system_path), system_path]
        elif os.path.isdir(system_path):
            command += ["--ro-bind", system_path, system_path]
    command += ["--dir", "/etc"]
    for host_file in ("/etc/passwd", "/etc/group", "/etc/nsswitch.conf", "/etc/ld.so.cache"):
        if os.path.isfile(host_file):
            command += ["--ro-bind", host_file, host_file]
    if os.path.isdir("/etc/ssl/certs"):
        command += ["--dir", "/etc/ssl"]
        command += ["--ro-bind", "/etc/ssl/certs", "/etc/ssl/certs"]
    command += [
        "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
        "--dir", "/work", "--bind", str(work), "/work",
        "--chdir", "/work/recipe", "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "HOME", "/work/home",
        "--setenv", "TMPDIR", "/tmp",
        "--setenv", "LC_ALL", "C.UTF-8",
        "--setenv", "SOURCE_DATE_EPOCH", "0",
        "--setenv", "PUR_NAME", recipe["name"],
        "--setenv", "PUR_VERSION", recipe["version"],
        "--setenv", "PUR_ARCHITECTURE", architecture,
        "--setenv", "PUR_SOURCE_DIR", "/work/source",
        "--setenv", "PUR_OUTPUT_DIR", "/work/output",
        "--setenv", "PUR_DEPENDENCY_DIR", "/work/pur-dependencies",
        "--setenv", "PUR_RUNTIME_DEPENDENCIES", " ".join(recipe["dependencies"]["runtime"]),
        "--setenv", "PUR_OPTIONAL_DEPENDENCIES", " ".join(recipe["dependencies"]["optional"]),
        "--setenv", "PUR_BUILD_DEPENDENCIES", " ".join(recipe["dependencies"]["build"]),
        "--setenv", "PUR_ARTIFACT", "/work/output/" + recipe["build"]["artifact"],
        "/usr/bin/bash", "/work/recipe/" + recipe["build"]["script"],
    ]
    return command


def _build_once(package_dir: Path, recipe: dict[str, Any], archive: Path,
                parent: Path, architecture: str,
                dependency_artifacts: dict[str, Path] | None = None) -> tuple[Path, str]:
    work = parent / "work"
    work.mkdir(parents=True, exist_ok=False)
    recipe_copy = work / "recipe"
    shutil.copytree(package_dir, recipe_copy)
    source_dir = work / "source"
    safe_extract_tar(archive, source_dir)
    output = work / "output"
    output.mkdir()
    (work / "home").mkdir()
    dependency_dir = work / "pur-dependencies"
    dependency_dir.mkdir()
    for dependency_name, dependency_path in (dependency_artifacts or {}).items():
        shutil.copy2(dependency_path, dependency_dir / (dependency_name + ".deb"))
    command = _sandbox_command(work, recipe, architecture)
    result = subprocess.run(command, cwd=parent, stdin=subprocess.DEVNULL, check=False)
    if result.returncode:
        raise PurError(f"sandboxed build failed with exit status {result.returncode}")
    artifact = output / recipe["build"]["artifact"]
    if artifact.is_symlink() or not artifact.is_file() or artifact.stat().st_size == 0:
        raise PurError(f"build did not create a non-empty artifact at {artifact.name}")
    return artifact, sha256_file(artifact)


def verify_deb_metadata(artifact: Path, recipe: dict[str, Any], architecture: str) -> None:
    tool = shutil.which("dpkg-deb")
    if not tool:
        raise PurError("dpkg-deb is required to inspect the built package")
    fields: dict[str, str] = {}
    for field in ("Package", "Version", "Architecture", "Depends"):
        result = subprocess.run([tool, "-f", str(artifact), field],
                                capture_output=True, text=True, check=False)
        if result.returncode == 0:
            fields[field] = result.stdout.strip()
        elif field != "Depends":
            raise PurError(f"built .deb is missing its required {field} control field")
    expected = {"Package": recipe["name"], "Version": recipe["version"],
                "Architecture": architecture}
    for field, value in expected.items():
        if fields.get(field) != value:
            raise PurError(f"built .deb {field} mismatch: expected {value!r}, received {fields.get(field)!r}")
    declared = set(recipe["dependencies"]["runtime"])
    actual: set[str] = set()
    for expression in fields.get("Depends", "").split(","):
        for alternative in expression.split("|"):
            match = re.match(r"\s*([a-z0-9][a-z0-9+.-]{0,62})", alternative)
            if match:
                actual.add(match.group(1))
    missing = sorted(declared - actual)
    if missing:
        raise PurError("built .deb Depends field is missing declared runtime dependencies: " + ", ".join(missing))


def check_build_dependencies(recipe: dict[str, Any]) -> None:
    dependencies = recipe["dependencies"]["build"]
    if not dependencies:
        return
    if not shutil.which("dpkg-query"):
        raise PurError("dpkg-query is required to check declared build dependencies")
    missing = []
    for name in dependencies:
        result = subprocess.run(
            ["dpkg-query", "-W", "-f=${db:Status-Abbrev}", name],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False
        )
        if result.returncode != 0 or not result.stdout.startswith("ii"):
            missing.append(name)
    if missing:
        raise PurError("missing build dependencies (install them with the host package manager first): " + ", ".join(missing))


def dependency_order(packages: dict[str, tuple[Path, dict[str, Any]]], name: str) -> list[str]:
    """Return a stable dependency-first build order for one recipe."""
    order: list[str] = []
    visited: set[str] = set()

    def visit(current: str) -> None:
        if current in visited:
            return
        visited.add(current)
        dependencies = packages[current][1]["dependencies"]["pur"]
        for dependency in sorted(dependencies):
            visit(dependency)
        order.append(current)

    visit(name)
    return order


def build_architecture(recipe: dict[str, Any], host_arch: str) -> str:
    if "all" in recipe["architectures"]:
        return "all"
    if host_arch not in recipe["architectures"]:
        raise PurError(f"package {recipe['name']} does not support host architecture {host_arch}")
    return host_arch


def build_package(name: str, root: Path = ROOT, repeat: bool = False) -> Path:
    packages, errors = validate_repository(root)
    if errors:
        raise PurError("repository validation failed:\n- " + "\n- ".join(errors))
    if name not in packages:
        raise PurError(f"unknown package: {name}")
    if os.geteuid() == 0:
        raise PurError("refusing to build as UID 0; run PUR as an unprivileged user")
    host_arch = subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True).stdout.strip() if shutil.which("dpkg") else platform.machine()
    order = dependency_order(packages, name)
    destination = Path.cwd() / "dist"
    destination.mkdir(exist_ok=True)
    built: dict[str, Path] = {}
    final_artifact: Path | None = None

    with tempfile.TemporaryDirectory(prefix="pur-build-") as temp:
        parent = Path(temp)
        for current in order:
            package_dir, recipe = packages[current]
            if recipe["status"] == "deprecated":
                raise PurError(f"deprecated PUR dependency cannot be built: {current}")
            check_build_dependencies(recipe)
            architecture = build_architecture(recipe, host_arch)
            archive = parent / (current + "-source.tar")
            source_digest = download_source(recipe, archive)
            first_dir = parent / (current + "-first")
            first_dir.mkdir()
            first_artifact, first_digest = _build_once(
                package_dir, recipe, archive, first_dir, architecture, built
            )
            verify_deb_metadata(first_artifact, recipe, architecture)
            package_output = destination / recipe["build"]["artifact"]
            shutil.copy2(first_artifact, package_output)
            built[current] = package_output

            info = {
                "schema_version": 1,
                "name": current,
                "version": recipe["version"],
                "architecture": architecture,
                "source_sha256": source_digest,
                "artifact_sha256": first_digest,
                "pur_dependencies": sorted(recipe["dependencies"]["pur"]),
                "reproducibility_check": "not-requested",
            }
            if current == name and repeat:
                second_dir = parent / (current + "-second")
                second_dir.mkdir()
                second_artifact, second_digest = _build_once(
                    package_dir, recipe, archive, second_dir, architecture, built
                )
                verify_deb_metadata(second_artifact, recipe, architecture)
                info["reproducibility_check"] = "passed" if first_digest == second_digest else "failed"
                info["second_artifact_sha256"] = second_digest
                if first_digest != second_digest:
                    package_output.unlink(missing_ok=True)
                    raise PurError(f"reproducibility check failed: first {first_digest}, second {second_digest}")
            (destination / (recipe["build"]["artifact"] + ".build-info.json")).write_text(
                json.dumps(info, indent=2) + "\n", encoding="utf-8"
            )
            if current == name:
                final_artifact = package_output

    if final_artifact is None:
        raise PurError(f"build did not produce requested package: {name}")
    return final_artifact


def command_validate(args: argparse.Namespace) -> int:
    packages, errors = validate_repository(ROOT)
    if args.names:
        unknown = sorted(set(args.names) - set(packages))
        errors.extend(f"unknown package: {name}" for name in unknown)
        packages = {name: packages[name] for name in args.names if name in packages}
    if errors:
        print("PUR validation failed:", file=sys.stderr)
        for error in errors:
            print("  - " + error, file=sys.stderr)
        return 1
    print(f"Validated {len(packages)} package recipe(s). Build scripts were not executed.")
    return 0


def command_list(_: argparse.Namespace) -> int:
    packages, errors = validate_repository(ROOT)
    if errors:
        raise PurError("repository validation failed: " + "; ".join(errors))
    approvals = load_approvals(ROOT)
    if not packages:
        print("No package recipes have been submitted.")
        return 0
    for name, (_, data) in sorted(packages.items()):
        approved = approvals.get(name, {}).get("version") == data.get("version")
        print(f"{name:24} {data.get('version', '?'):16} {data.get('status', '?'):12} {'published' if approved else 'not approved'}")
    return 0


def command_show(args: argparse.Namespace) -> int:
    packages, errors = validate_repository(ROOT)
    if errors:
        raise PurError("repository validation failed: " + "; ".join(errors))
    if args.name not in packages:
        raise PurError(f"unknown package: {args.name}")
    print(json.dumps(packages[args.name][1], indent=2, ensure_ascii=False))
    return 0


def command_source_verify(args: argparse.Namespace) -> int:
    packages, errors = validate_repository(ROOT)
    if errors:
        raise PurError("repository validation failed: " + "; ".join(errors))
    if args.name not in packages:
        raise PurError(f"unknown package: {args.name}")
    with tempfile.TemporaryDirectory(prefix="pur-source-") as temp:
        archive = Path(temp) / "source.tar"
        digest = download_source(packages[args.name][1], archive)
        print(f"Verified SHA-256: {digest}")
    return 0


def command_build_order(args: argparse.Namespace) -> int:
    packages, errors = validate_repository(ROOT)
    if errors:
        raise PurError("repository validation failed: " + "; ".join(errors))
    if args.name not in packages:
        raise PurError(f"unknown package: {args.name}")
    print(" -> ".join(dependency_order(packages, args.name)))
    return 0


def command_site_build(_: argparse.Namespace) -> int:
    repository_index = write_index(ROOT)
    site_index = write_index(ROOT, ROOT / "site" / "data" / "index.json")
    print(f"Wrote {repository_index}")
    print(f"Wrote {site_index}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pur", description="Percent User Repository tooling")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate package recipes without executing them")
    validate.add_argument("names", nargs="*", help="optional package names")
    validate.set_defaults(handler=command_validate)
    listing = commands.add_parser("list", help="list submitted recipes and approval state")
    listing.set_defaults(handler=command_list)
    show = commands.add_parser("show", help="print a recipe's metadata")
    show.add_argument("name")
    show.set_defaults(handler=command_show)
    index = commands.add_parser("index", help="generate the approved package discovery index")
    index.add_argument("--output", type=Path, default=ROOT / "repository" / "index.json")
    index.set_defaults(handler=lambda args: (print(f"Wrote {write_index(ROOT, args.output)}"), 0)[1])
    site = commands.add_parser("site-build", help="generate repository and website package indexes")
    site.set_defaults(handler=command_site_build)
    verify = commands.add_parser("source-verify", help="download and verify the declared source archive")
    verify.add_argument("name")
    verify.set_defaults(handler=command_source_verify)
    order = commands.add_parser("build-order", help="show the dependency-first PUR build order")
    order.add_argument("name")
    order.set_defaults(handler=command_build_order)
    build = commands.add_parser("build", help="build a .deb and PUR dependencies in an isolated bubblewrap sandbox")
    build.add_argument("name")
    build.add_argument("--repeat", action="store_true", help="build the requested package twice and compare artifact hashes")
    build.set_defaults(handler=lambda args: (print(f"Built {build_package(args.name, ROOT, args.repeat)}"), 0)[1])
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except PurError as exc:
        print(f"pur: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
