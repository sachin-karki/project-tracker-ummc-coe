#!/usr/bin/env bash
# Rebuild the tracker from a Zotero CSV export.
# Usage: ./rebuild.sh path/to/export.csv
set -euo pipefail
if [ $# -ne 1 ]; then
  echo "Usage: $0 path/to/export.csv" >&2
  exit 1
fi
cd "$(dirname "$0")"
python3 -I src/build_data.py "$1" data/deliverables.json
python3 -I src/assemble.py src/template.html data/deliverables.json src/fonts index.html
echo "Rebuilt index.html and data/deliverables.json"
