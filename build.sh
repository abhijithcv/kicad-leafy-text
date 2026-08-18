#!/bin/bash
# Zips this package into a KiCad PCM-installable .zip.
# metadata.json, plugins/, and resources/ end up at the ROOT of the zip.
set -euo pipefail
cd "$(dirname "$0")"

identifier=$(python3 -c "import json; print(json.load(open('metadata.json'))['identifier'])")
version=$(python3 -c "import json; print(json.load(open('metadata.json'))['versions'][0]['version'])")

mkdir -p dist
out="$(pwd)/dist/${identifier}-${version}.zip"
rm -f "$out"
zip -rq -X "$out" metadata.json plugins resources -x '*__pycache__*' -x '*.pyc'
echo "Built: dist/${identifier}-${version}.zip"
