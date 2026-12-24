# Aqua integration contract

## What exists today

The Aqua source currently identifies itself as a Go-based APT/DPKG frontend. Its command dispatcher includes package operations such as install, remove, purge, download, search, info, policy, depends and rdepends, plus system checks and an APT sources browser. Its repository reader parses existing APT .list and Deb822 .sources files without editing them.

The inspected Aqua code does **not** implement a PUR client, parse PUR recipe metadata, resolve PUR source recipes, build packages, verify PUR approvals, or provide a PUR binary repository. No Aqua command such as aqua pur search is available today.

## Current safe workflow

PUR can validate a recipe, verify its source archive and produce a .deb artifact in a sandbox. The artifact remains outside the official repositories. Review it before installation. Use the host's supported Debian package tools for any local artifact installation; this is a native APT operation, not a PUR feature or a verified Aqua integration.

Do not add PUR as an APT source. PUR publishes neither signed APT repository metadata nor package binaries.

## Future integration contract

A future Aqua change should be made in the separate Aqua repository and should be designed against an explicit, versioned interface. Suggested boundaries:

1. aqua pur search and aqua pur info consume the HTTPS index and show source, checksum, approval version and maintainer provenance.
2. aqua pur show-recipe retrieves or opens the exact reviewed recipe source.
3. aqua pur build invokes a separately installed PUR client or documented build API, never an implicit shell snippet from metadata.
4. Installation remains a separate explicit action after artifact review, using the native APT/DPKG transaction and confirmation flow.
5. PUR trust must not be conflated with official APT signing keys or official Percent packages.

These are design proposals, not implemented commands. No Aqua source files have been modified by this repository implementation.
