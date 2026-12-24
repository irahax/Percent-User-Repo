<div align="center">

# PUR
### Percent User Repository

**Community package recipes for Percent Linux.**

A reviewed, Git-driven home for community-maintained Debian package recipes — separate from the official binary repositories and from Aqua itself.

[Browse packages](site/packages.html) · [Contribute](CONTRIBUTING.md) · [Architecture](docs/architecture.md) · [Security](SECURITY.md)

**Patience is a virtue.**

</div>

---

## What PUR is

PUR is the community recipe layer of the Percent Linux ecosystem. Contributors propose source-based package recipes; maintainers review them; trusted build infrastructure can build Debian packages from approved recipes.

PUR is **not** an APT repository and does not publish or sign installable binaries. It does not replace Debian's package database, dependency resolver, or repository authentication.

| Component | Responsibility |
|---|---|
| Official Percent repositories | Distribution-maintained binary packages and their signing keys |
| **PUR** | Community recipes, review records, validation, build instructions and a searchable recipe index |
| **Aqua** | Percent's Go-based, APT/DPKG-oriented command-line frontend |
| Build workers | Isolated, unprivileged recipe execution and build artifacts |
| Website | Read-only discovery UI generated from the repository index |

See [the architecture](docs/architecture.md) and [Aqua integration notes](docs/aqua.md).

## Current status

PUR is in its initial implementation stage. The repository currently has **no approved community packages**. The package explorer is driven by the generated index and will show an empty state until maintainers approve the first recipe.

A passing validation job is not an approval. A package enters the public index only when its name and exact version are recorded in the maintainer-controlled approval registry and its recipe has an active status.

## Quick start

Requirements: Python 3.11 or newer. The validator and index generator use only the Python standard library.

~~~sh
git clone https://github.com/irahax/Percent-User-Repo.git
cd Percent-User-Repo

python3 tools/pur.py validate
python3 -m unittest discover -s tests -v
python3 tools/pur.py index
python3 tools/pur.py site-build
python3 -m http.server 8000 --directory site
~~~

Open http://localhost:8000. The local site build copies the generated index into site/data/index.json.

For the build command, see [Building a package](docs/building.md). It requires bubblewrap, Debian package tools, and an unprivileged account. PUR intentionally refuses to run community build scripts as root or without the sandbox.

## Add a package

1. Copy templates/package-template/ to packages/<package-name>/.
2. Edit pur.toml with real upstream metadata and a verified SHA-256 checksum.
3. Implement build.sh so it creates the declared .deb in the PUR output directory.
4. Run python3 tools/pur.py validate <package-name>.
5. Inspect the dependency-first order with python3 tools/pur.py build-order <package-name>.
6. Run python3 tools/pur.py source-verify <package-name>.
7. Test the build locally with python3 tools/pur.py build <package-name>.
8. Open a Pull Request using the package submission template.

A contribution starts in testing state. Maintainers review its source, license, build script, dependency declarations and test results. Approval is a separate maintainer action; see [the lifecycle](docs/package-lifecycle.md).

## Repository map

~~~text
packages/                 Community recipe directories (not binaries)
templates/                Maintained starter recipe
tools/pur.py              Validator, indexer and sandboxed build CLI
schemas/                  Versioned JSON Schema for recipe metadata
repository/               Approval registry and generated index
docs/                     Canonical user, contributor and developer docs
wiki/                     Concise wiki source pages
site/                     Static package discovery website
.github/workflows/        Validation, Pages and manual trusted-build workflows
tests/                    Standard-library automated tests
~~~

## Important boundaries

- Recipes are executable code and are untrusted until reviewed.
- Pull Request CI validates metadata but does not execute contributor build scripts.
- Build scripts run only through pur build, inside bubblewrap with user, PID and network namespaces; no automatic unsandboxed fallback exists.
- PUR does not silently install build dependencies, add APT sources, import signing keys, or execute package maintainer scripts.
- A built .deb is an artifact, not a trusted official Percent package. Review it before installation.
- No license has been selected for this repository yet. Do not assume the repository contents are licensed for reuse.

## Project links

- [Percent Linux](https://github.com/irahax/percent-linux)
- [Aqua](https://github.com/irahax/Aqua)
- [Issues](https://github.com/irahax/Percent-User-Repo/issues)
- [Security policy](SECURITY.md)
