#!/usr/bin/env bash
# Copy what the demo image needs into build/demo-data: the local-mode index and the filing list.
#   scripts/stage_demo_data.sh ../finrag/data
# Then: docker build --target demo --build-context demo_data=build/demo-data -t finrag-demo .
set -euo pipefail

src="${1:?usage: $0 DATA_DIR}"
out=build/demo-data

if [[ ! -f "$src/qdrant/meta.json" ]]; then
  echo "no local-mode index in $src/qdrant; run scripts/export_local_index.py first" >&2
  exit 1
fi

rm -rf "$out"
mkdir -p "$out/raw/financebench"
cp -r "$src/qdrant" "$out/qdrant"
rm -f "$out/qdrant/.lock"  # a lock left by a local-mode client; the container makes its own
cp "$src"/raw/financebench/*.jsonl "$out/raw/financebench/"
du -sh "$out/qdrant" "$out/raw/financebench"
