# Troubleshooting

## Python reports that tomllib is unavailable

Use Python 3.11 or newer. The validator intentionally does not install third-party parser packages.

## Recipe metadata fails validation

Run python3 tools/pur.py validate <name>. Check the exact field names and types in docs/package-format.md. The package directory must match the name field, and all dependency groups must be present.

## The package is missing from the website

Only approved exact versions appear. Check that the recipe status is active and the matching name/version record exists in repository/approvals.json. A stale approval blocks index generation. Rebuild the index and website with python3 tools/pur.py site-build.

## Source checksum mismatch

The source archive bytes differ from the digest in pur.toml. Re-download from the upstream release page and independently verify the SHA-256. Do not blindly replace the digest to make the error disappear.

## Build refuses to run as root

Run as a normal user. PUR explicitly refuses UID 0. Do not remove this guard.

## Bubblewrap or user namespaces are unavailable

Install bubblewrap and ensure unprivileged user namespaces are permitted by the host. PUR has no direct-execution fallback. Use a disposable VM if the host cannot provide the required isolation.

## Missing build dependencies

Install the declared Debian build packages using the host's trusted package manager, then rerun the build. PUR does not resolve or install dependencies automatically.

## Build did not produce the artifact

The recipe must write the exact filename declared under build.artifact directly into PUR_OUTPUT_DIR. Check the build script's output and exit status. The sandbox is offline; download all required sources through declared, checksum-pinned inputs before building.
