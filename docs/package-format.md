# Package format, schema version 1

Each recipe lives in packages/<name>/ and contains a pur.toml file plus its build script and any reviewed patches. The starter is templates/package-template/.

## Complete example

~~~toml
schema_version = 1
name = "example-tool"
version = "1.2.3-1"
description = "A concise description of the application."
maintainer = "Example Maintainer <maintainer@example.org>"
homepage = "https://example.org/example-tool"
license = "MIT"
category = "utilities"
architectures = ["amd64"]
status = "testing"

[source]
url = "https://example.org/releases/example-tool-1.2.3.tar.gz"
sha256 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

[build]
script = "build.sh"
artifact = "example-tool_1.2.3-1_amd64.deb"

[dependencies]
runtime = ["libc6"]
optional = []
build = ["make", "dpkg-dev"]
pur = []
~~~

The checksum above is illustrative. Replace it with the independently verified SHA-256 digest of the exact source archive.

## Field reference

- schema_version: integer 1. Unknown schema versions are rejected.
- name: lowercase Debian-style package identifier, 1–63 characters.
- version: Debian-compatible version character set beginning with a digit. Use the upstream version and Debian revision convention consistently.
- description: one-line summary, up to 500 characters.
- maintainer: responsible maintainer identity.
- homepage: HTTP(S) project page.
- license: upstream license identifier or clear license expression. Do not guess.
- category: audio, development, editors, games, graphics, internet, multimedia, system, utilities or other.
- architectures: all, amd64, arm64, armhf, i386 or riscv64. Use all by itself for architecture-independent output.
- status: testing for new contributions, active after review, deprecated for retired packages. This field is not itself an approval.
- source.url: HTTPS archive URL. Redirects to non-HTTPS are rejected.
- source.sha256: exactly 64 hexadecimal characters.
- build.script: relative path to a regular file inside the recipe directory. Symlinks are rejected.
- build.artifact: basename of the .deb that the build script must create in PUR_OUTPUT_DIR.
- dependencies.runtime: Debian package names required at runtime.
- dependencies.optional: Debian package names needed only for optional features.
- dependencies.build: Debian package names that must already be installed on the build host.
- dependencies.pur: other PUR recipe names. These are validated for existence and cycles.

Dependency entries currently accept package names only. Versioned dependency expressions, virtual packages and architecture qualifiers are not yet part of schema version 1.

## Rules

The directory name must exactly match name. Package names must be unique. Dependency arrays cannot contain duplicates. A PUR dependency must resolve to another recipe; dependency cycles fail validation. A package recipe may not contain symbolic links.

Build metadata must declare one .deb output. The build tool does not guess artifacts or install dependencies automatically. See the building guide.

## Dependency behavior

External Debian dependencies are recorded as package names. The build tool checks that build dependencies are already installed on the host; it never installs packages or edits APT. Declared runtime dependencies are checked against the generated .deb control field before the artifact is accepted. Optional dependencies are informational metadata.

PUR-to-PUR dependencies form a directed graph. Validation rejects missing references and cycles. The build-order command prints a stable dependency-first order, and pur build constructs each dependency before the requested package. Previously built PUR artifacts are made available in PUR_DEPENDENCY_DIR to later recipe scripts. They are not installed into the host or sandbox automatically; a recipe that needs one during compilation must unpack it into an unprivileged staging directory and configure its own build environment.
