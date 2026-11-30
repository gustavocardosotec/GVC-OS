#!/usr/bin/env bash
# Instala o GVC WORK (DOCS, SHEETS, SLIDES, PDF, NOTES, SONGS) no Debian/GVC OS. Por Gustavo Vicente Cardoso (GVC Dev).
set -euo pipefail
cd "$(dirname "$0")"
exec sudo ./tools/gvc-work-setup install all
