# Percent User Repository (PUR)

**PUR is the community recipe repository for Percent Linux.**

PUR stores reviewed build recipes and upstream source metadata. It is separate
from Percent's official binary repositories and does not become a trusted
binary source merely because a recipe is present here.

## Status

The first recipe metadata format (v1), JSON schema, local validator, and GitHub
Actions validation workflow are now present. There are not yet published
package recipes, sandboxed build workers, signed binary artifacts, or a
production installation endpoint.

## Repository layout

- `schema/recipe.schema.json`: machine-readable recipe metadata schema.
- `docs/RECIPE-FORMAT.md`: recipe format, source integrity, and build boundary.
- `scripts/validate-recipes.py`: metadata/path validator; never executes recipes.
- `packages/<name>/recipe.json`: package metadata.
- `packages/<name>/<build-script>`: untrusted build instructions referenced by metadata.

## Security model

Every source archive must be HTTPS and pinned by SHA-256. A checksum detects
unexpected source changes; it does not independently prove who published the
archive. Recipe build scripts are untrusted code and must only run in a
disposable, restricted build environment. CI validates metadata only and never
executes community build scripts.

PUR recipes are not binary packages. Aqua must not install a recipe directly
as if it were a signed repository artifact. A future build and publication
pipeline must produce reviewed, reproducible where feasible, signed binaries
before any installation integration is enabled.

## Validate locally

```sh
python3 scripts/validate-recipes.py
```

Pull requests and pushes to `main` run the same metadata validator through
GitHub Actions.

## Related projects

- [Percent Linux](https://github.com/irahax/percent-linux)
- [Aqua](https://github.com/irahax/Aqua)

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [the recipe format](docs/RECIPE-FORMAT.md)
before proposing a recipe. The validator does not replace human review of
licenses, upstream provenance, build behavior, or security implications.
