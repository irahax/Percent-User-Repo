# Security policy

## Reporting a vulnerability

Do not publish an exploit, malicious recipe, credential, or private disclosure in a public issue. Until a private security contact is configured for this repository, use GitHub's private vulnerability reporting feature when it is available. If it is unavailable, contact the repository owner through a trusted channel and include only the minimum information needed to reproduce the issue.

## Trust boundaries

PUR recipes are community-submitted executable code. A review or CI pass does not make a recipe inherently safe. Maintainers must inspect upstream provenance, license, source checksum, patches, build script, dependencies, generated package contents and update history.

PUR is separate from the official Percent binary repositories. No PUR recipe receives official repository signing trust merely by being indexed.

## Build isolation

pur build refuses to run as UID 0 and requires bubblewrap. It uses user, PID, IPC, UTS and network namespace isolation, drops capabilities, clears the environment, mounts the system toolchain read-only, and exposes only a temporary build workspace as writable. Source archives are downloaded over HTTPS and checked against the declared SHA-256 before extraction. Archive traversal, links and special files are rejected.

This reduces exposure; it is not a hardened virtual machine. Kernel vulnerabilities, sandbox bugs, unsafe host toolchains and malicious output packages remain possible. Build packages in disposable environments. Never provide secrets to a build worker.

## Package installation

PUR does not install packages or run maintainer scripts. Review generated .deb files before installing them with the host's native package tools. A package's maintainer scripts execute with the privileges granted by the package manager at installation time.

## Supply-chain controls

- Pin source archives with SHA-256 and prefer immutable upstream release URLs.
- Never set APT trusted=yes, disable signature checks, or request privileged build execution.
- Keep CI permissions read-only for pull requests.
- Do not execute pull request build scripts in the validation workflow.
- Publish only maintainer-approved package versions.
- Rotate or revoke compromised sources and approval records promptly.

See the detailed security model in docs/security.md.
