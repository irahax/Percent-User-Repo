# Developer guide

## Toolchain

- Python 3.11+ (tomllib is part of the standard library).
- Git.
- For real package builds: bubblewrap, dpkg and dpkg-query.
- For CI website syntax checking: Node.js is supplied by the GitHub-hosted runner.

No third-party Python packages are needed for validation, index generation or tests.

## Run checks locally

~~~sh
python3 -m unittest discover -s tests -v
python3 tools/pur.py validate
python3 tools/pur.py index --output /tmp/pur-index.json
python3 tools/pur.py site-build
node --check site/assets/app.js
bash -n templates/package-template/build.sh
~~~

## Change a schema

The TOML format is contract version 1. Update schemas/package.schema.json, tools/pur.py, docs/package-format.md and tests together. Never silently reinterpret existing fields. Bump schema_version for incompatible changes and document a migration path.

## Index generation

The generated JSON is deterministic in package ordering but includes generated_at. Do not commit generated timestamps by hand. CI generates the site copy from the repository state it deploys.

## Release and publishing

PUR has no binary release pipeline. The Pages workflow builds a static site from the default branch. The manual sandbox-build workflow can upload a build artifact for inspection; it does not sign, publish or place binaries in an APT repository.
