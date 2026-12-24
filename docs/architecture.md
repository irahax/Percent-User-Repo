# Architecture

## Design goals

PUR is a Git-driven community recipe repository for Percent Linux. It is not a second official binary archive. Package recipes, approval decisions, build outputs and the APT trust domain remain distinct.

## Components and trust boundaries

~~~mermaid
flowchart TD
  C[Contributor] -->|Pull Request| G[GitHub repository]
  G --> V[Read-only validation CI]
  V --> R[Maintainer review]
  R --> A[Approval registry]
  A --> I[Generated package index]
  I --> W[Static website]
  A --> B[Manual sandboxed build]
  B --> O[Build artifact]
  O -. review before use .-> U[User]
  U --> P[Aqua / APT / dpkg]
  P --> D[Official signed Debian repositories]
~~~

- **Official repositories** distribute signed binary packages. Their signing keys and release metadata are not managed by PUR.
- **PUR recipes** are community source metadata plus build scripts and patches, reviewed in Git.
- **Approval registry** is a maintainer-controlled allowlist. It binds a package name to one exact recipe version.
- **Index generator** validates the repository, checks the allowlist and emits a versioned JSON index. It does not build or sign packages.
- **Build tooling** downloads a source archive, verifies its SHA-256, extracts regular files safely and runs the recipe in bubblewrap.
- **Website** reads the generated index. It has no separate package catalogue or write API.
- **Aqua** remains the existing APT/DPKG frontend. PUR currently has no direct Aqua integration.

## Repository layout

- packages/: one directory per submitted recipe.
- templates/: starter recipe; never published.
- schemas/: JSON Schema contract for pur.toml parsed as a TOML document.
- tools/: standard-library Python validation, index and build CLI.
- repository/approvals.json: maintainer allowlist.
- repository/index.json: generated index; do not edit manually.
- docs/ and wiki/: canonical docs and concise knowledge-base entry points.
- site/: static discovery site.
- tests/: automated tests.
- .github/workflows/: metadata CI, GitHub Pages and manual sandbox build.

## Publication rule

A recipe is searchable only if all of the following hold:

1. It is in packages/<name>/ and passes repository validation.
2. Its status is active.
3. Its name exists in repository/approvals.json.
4. The approval version exactly equals the recipe version.

Changing the version invalidates the approval until a maintainer reviews and updates the approval record. A package directory alone never enters the index.

## Static, Git-first operation

Git is the source of truth. No database or package upload service is required. GitHub Actions regenerates the index and copies it into the website artifact. The generated index includes recipe metadata and approval provenance, not package binaries.

The architecture intentionally avoids an APT source definition. A future binary distribution service would need its own signed Release metadata, key management, repository hosting, retention policy and explicit trust review.
