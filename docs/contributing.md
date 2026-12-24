# Contributor workflow

1. Fork the repository and create a focused branch.
2. Copy the package template into packages/<name>/.
3. Replace placeholders, metadata, source URL, digest, dependencies and build script.
4. Validate metadata locally. Validation never runs the build script.
5. Verify the source archive checksum.
6. Build in a disposable unprivileged environment with bubblewrap.
7. Submit the pull request with upstream provenance, license, test output and any risks.
8. Respond to maintainer review and update only the relevant recipe.
9. Wait for maintainers to perform the approval registry change after acceptance.

Do not edit the approval registry in a package contribution. Do not submit generated .deb files, build directories, personal credentials or secrets.
