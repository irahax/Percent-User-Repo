#!/usr/bin/env bash
# Packaging skeleton only. Replace this body with the upstream project's build steps.
set -euo pipefail

: "${PUR_SOURCE_DIR:?PUR_SOURCE_DIR is required}"
: "${PUR_OUTPUT_DIR:?PUR_OUTPUT_DIR is required}"
: "${PUR_NAME:?PUR_NAME is required}"
: "${PUR_VERSION:?PUR_VERSION is required}"
: "${PUR_ARCHITECTURE:?PUR_ARCHITECTURE is required}"

echo "Replace this template with the project's real build steps." >&2
exit 1
