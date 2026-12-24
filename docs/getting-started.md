# Getting started

PUR is currently an early-stage recipe repository. It contains no approved packages yet.

## Requirements

- Python 3.11 or newer for validation, index generation and tests.
- Git for contributing.
- bubblewrap and Debian package tools for sandboxed local builds.
- A Debian-family disposable environment is recommended for packaging.

## Clone and inspect

~~~sh
git clone https://github.com/irahax/Percent-User-Repo.git
cd Percent-User-Repo
python3 tools/pur.py list
python3 tools/pur.py validate
~~~

An empty listing is expected until the first recipe is submitted.

## Discover packages

The website package explorer and command-line index use the same generated index. Generate it locally with:

~~~sh
python3 tools/pur.py index
~~~

The index contains only exact approved versions from the maintainer registry. It is not an APT source and cannot be passed to apt as a repository.

## Before building

Read the security model and build guide. A recipe is executable code. Do not run it on a machine that contains secrets or important data.
