# Contributing to PUR

Thank you for helping grow the Percent Linux community package ecosystem. PUR accepts **source recipes**, not prebuilt binaries.

## Before opening a Pull Request

Read the package format, security model, and review checklist. Check that the upstream project permits redistribution and that its license is compatible with the way the recipe packages it.

## Submit a package

1. Fork irahax/Percent-User-Repo.
2. Copy templates/package-template/ to packages/<name>/.
3. Replace every template value. Never submit the template unchanged.
4. Use a stable upstream HTTPS source URL and independently verify its SHA-256 digest.
5. Declare runtime, optional, build-time and PUR package dependencies accurately.
6. Write a deterministic, non-interactive build.sh. It must write the declared .deb to PUR_OUTPUT_DIR.
7. Run:

~~~sh
python3 tools/pur.py validate <name>
python3 tools/pur.py source-verify <name>
python3 -m unittest discover -s tests -v
~~~

8. Test the build with python3 tools/pur.py build <name> on a disposable Debian-based environment with bubblewrap available.
9. Open a Pull Request and complete the package submission template.

Do not add package names to repository/approvals.json. Approval records are maintainer-owned and are not part of a package submission.

## Package changes

- Version changes require a new source checksum and a fresh review.
- Keep one package per directory.
- Do not bundle unrelated tools or downloaded binary blobs in a recipe.
- Explain patches and carry them in the package directory.
- Keep build output out of Git.
- For removal or upstream abandonment, open a package removal request and explain the impact on reverse dependencies.

## What CI does

Pull Request CI parses recipes, checks naming, metadata, dependencies, checksum format, duplicates, tests the repository tooling, and builds the static site. It does **not** download arbitrary sources or execute build.sh. Passing CI is not approval.

Maintainers may start a manual sandboxed build after reviewing the recipe. A maintainer then decides whether to add the exact package version to the approval registry.
