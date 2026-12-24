# Security and trust model

## Treat every recipe as executable code

A recipe's build script can run arbitrary commands inside its sandbox and can place arbitrary files in its output package. Review it like source code from an unknown contributor. A successful CI run is a structural check, not a security certification.

## Isolation layers

The build command:
- refuses UID 0;
- downloads only an HTTPS source and verifies its SHA-256;
- rejects path traversal, links and special files in tar archives;
- refuses recipe-tree symlinks;
- requires bubblewrap instead of silently falling back;
- creates user, process, IPC, UTS and network namespaces;
- drops capabilities and clears inherited environment variables;
- makes the system toolchain read-only and exposes a temporary workspace as writable;
- keeps build-time dependency installation under operator control.

These controls reduce accidental host exposure. They do not eliminate kernel attack surface or guarantee a secure build. For packages with elevated risk, use a disposable virtual machine or a dedicated isolated builder.

## CI threat model

Pull Request CI runs only the repository validator, tests and site build. It does not run contributor-controlled package scripts, download arbitrary package sources, or receive deployment credentials. The manual build workflow runs from the default branch and has read-only repository permissions.

Do not change this boundary to make builds run automatically for arbitrary pull requests.

## Package installation is a separate boundary

PUR does not install .deb files. Native dpkg/APT installation can run maintainer scripts with elevated privileges. Review package file lists, control metadata and maintainer scripts before installing a community artifact. Official Percent packages must continue to be distributed through the official signing and release process, not through PUR's approval list.

## Integrity limits

SHA-256 verifies that the downloaded source matches the digest recorded in Git. It does not prove that the upstream source is safe, that the maintainer selected the right source, or that the build output is trustworthy. The approval registry is an explicit maintainer decision but is not a cryptographic signature.

A future binary repository would require signed metadata, key rotation/revocation, publishing isolation and independent verification. None of those are implemented by this recipe repository.
