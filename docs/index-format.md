# Generated index format

The generated package index is UTF-8 JSON with schema_version 1. It is written to repository/index.json and copied to site/data/index.json during a site build.

Top-level fields:

- schema_version: integer 1.
- repository: PUR.
- generated_at: UTC ISO-8601 timestamp.
- package_count: number of published entries.
- packages: array of approved package records.

Each package record includes name, version, description, maintainer, homepage, license, category, architectures, status, source URL and SHA-256, dependency groups, recipe path, approved_by and approved_at.

The index is derived only from valid package recipes plus repository/approvals.json. The exact approved version must match and recipe status must be active. A package directory without an approval record is omitted. An approval that points to a missing, inactive or different version blocks generation.

The index is a discovery document only. It contains no Debian package file, repository signing key, APT Release file or install instruction that bypasses review.
