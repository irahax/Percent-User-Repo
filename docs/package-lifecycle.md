# Package lifecycle and approval

## States

- **testing** — submitted or updated; not published.
- **active** — eligible for publication only after a separate approval record exists.
- **deprecated** — retained for historical context, but not included in the index or buildable by PUR.

## Review and publication

1. Contributor opens a Pull Request with a recipe in testing state.
2. CI checks the metadata, naming, cross-recipe dependencies, schema constraints, docs/tests and static-site build. It never executes the proposed build script.
3. Maintainers inspect upstream provenance, license, checksum, complete build script, patches, runtime/build dependencies, package contents and security impact.
4. A maintainer can initiate a manual sandbox build after review.
5. The maintainer changes status to active and records the exact version in repository/approvals.json.
6. Merge to the deployment branch regenerates the index and website.

The approval record is intentionally separate from the recipe:

~~~json
{
  "schema_version": 1,
  "packages": {
    "example-tool": {
      "version": "1.2.3-1",
      "approved_by": "@maintainer",
      "approved_at": "2026-12-24"
    }
  }
}
~~~

Do not copy this example into a contributor Pull Request. It is a maintainer operation. A stale version record blocks index generation rather than silently publishing the new version.

## Update, deprecation and removal

A version update requires a new immutable source reference, checksum, build test and review. The previous approval does not approve the new version.

For deprecation, set status to deprecated and remove the approval record in the same maintainer change. For removal, review reverse dependencies first, remove the approval record, then remove the package directory. The generated index must be rebuilt from source after every approval change.

The approval registry is a policy file, not a cryptographic signature. Repository branch protection and required maintainer review are still needed to protect it.
