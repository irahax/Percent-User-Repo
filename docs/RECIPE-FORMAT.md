# PUR recipe format v1

PUR stores community build recipes, not prebuilt binaries. A package lives at
`packages/<package-name>/` and contains:

- `recipe.json`: machine-readable metadata matching `schema/recipe.schema.json`.
- The build script named by `build.script`.

## Trust and build boundary

The validator checks metadata and paths only. It never executes a recipe.
A recipe's build script is untrusted code and must only be run in a disposable,
network-restricted build environment with no host credentials, no signing keys,
and no writable access to the user's home directory.

Every source archive must use HTTPS and include a SHA-256 digest. The digest
must be independently calculated from the upstream source archive and reviewed
with the recipe change. HTTPS alone does not establish source authenticity.

## Metadata fields

| Field | Purpose |
|---|---|
| `schema_version` | Recipe format version; currently integer `1` |
| `name` | Lowercase package identifier matching the directory |
| `version` | Upstream package version |
| `description` | Short package summary |
| `license` | SPDX identifier or reviewed license expression |
| `homepage` | HTTPS upstream project page |
| `architectures` | Optional supported Debian architectures |
| `source.url` | HTTPS source archive URL |
| `source.sha256` | 64-character SHA-256 checksum |
| `build.script` | Relative path to the build script |
| `dependencies.runtime` | Runtime Debian/PUR package identifiers |
| `dependencies.build` | Build-time Debian/PUR package identifiers |

## Validation

Run:

```sh
python3 scripts/validate-recipes.py
```

The GitHub Actions workflow runs this validator on pushes and pull requests.
It does not build or execute community recipes. Recipe review, sandboxed builds,
binary signing, and Aqua integration remain separate release gates.
