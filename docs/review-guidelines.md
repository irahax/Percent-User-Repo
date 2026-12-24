# Maintainer review guidelines

A checklist for maintainers. It is not an automatic approval policy.

## Provenance and license

- Verify the source URL belongs to the upstream project or a trusted release host.
- Download the exact archive and independently confirm its SHA-256.
- Check that the selected version/tag is authentic and immutable.
- Confirm the upstream license and redistribution obligations.
- Review patches for origin, necessity and maintainability.

## Recipe and build

- Read every line of build.sh and every helper/patch.
- Check for shell injection, unsafe extraction, remote execution, privilege escalation and hidden network access.
- Ensure build steps are non-interactive and honor SOURCE_DATE_EPOCH where possible.
- Check all declared runtime, optional, build and PUR dependencies.
- Verify architecture declarations and .deb control metadata.
- Inspect package file lists, ownership, permissions, maintainer scripts, systemd units, capabilities and setuid/setgid files.
- Ensure the package does not overwrite official Percent files or claim official trust.

## Publication

- CI must pass, but CI is not a security review.
- Run a manual sandbox build after review.
- Review the resulting artifact and its build info.
- Change the recipe status to active.
- Add the exact version, maintainer identity and date to repository/approvals.json.
- Keep package approval changes under maintainer review and branch protection.

## Updates and removal

Re-review every new version. A version bump must never inherit approval automatically. Before removal, inspect reverse dependencies and document migration or replacement advice.
