#!/usr/bin/env bash
# Sincroniza um checkout visível dentro do GVC OS de desenvolvimento, sem rebuild da ISO.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec sudo bash "$ROOT/tools/gvc-dev-sync" --source "$ROOT" "$@"
