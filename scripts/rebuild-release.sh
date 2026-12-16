#!/usr/bin/env bash
# Rebuild the current, reviewed catalog in place. This script never fetches
# catalog inputs, approves candidates or deploys the resulting static site.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

layout_args=(--incremental)
run_tests=true
for option in "$@"; do
  case "$option" in
    --refit) layout_args=() ;;
    --skip-tests) run_tests=false ;;
    --help|-h)
      cat <<'HELP'
Usage: scripts/rebuild-release.sh [--refit] [--skip-tests]
  By default, keep existing map positions and run all release checks.
  --refit       Refit the full UMAP overview. Existing games can move.
  --skip-tests  Skip check, test and evaluation for local iteration only.

Install scripts/layout-requirements.txt and scripts/description-requirements.txt
into .venv first. Set THEME_PYTHON to use another interpreter for theme artwork.
Each run writes step logs to a new directory under .cache/releases/.
HELP
      exit 0 ;;
    *) echo "Unknown option $option. Run with --help for usage." >&2; exit 2 ;;
  esac
done
if [[ "$run_tests" == false && "${CI:-}" == true ]]; then
  echo '--skip-tests is for local iteration only.' >&2
  exit 2
fi

python="$PWD/.venv/bin/python"
theme_python="${THEME_PYTHON:-$python}"
if [[ ! -x "$python" ]]; then
  echo 'Set up .venv with the layout and description requirements first.' >&2
  exit 1
fi
mkdir -p .cache/releases
logs=$(mktemp -d ".cache/releases/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
echo "Release logs in $logs"
run_step() {
  local name="$1"
  shift
  printf '\n== %s ==\n' "$name"
  "$@" 2>&1 | tee "$logs/$name.log"
}

# Keep the memory-heavy offline stages bounded on shared runners.
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
export NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR="$PWD/.cache/numba"
run_step theme-dependencies "$theme_python" -c 'import numpy, scipy, PIL'
run_step descriptions node scripts/discovery-descriptions.mjs --require-complete
if [[ "$run_tests" == true ]]; then
  run_step check npm run check
fi

# The projection builder requires fresh output paths. Keep its transient
# corpus outside any archived logs and publish only a finished vector pack.
work=$(mktemp -d .cache/release-vectors-XXXXXX)
trap 'rm -rf -- "$work"' EXIT
run_step features node scripts/export-embedding-features.mjs --output "$work/features.json"
run_step embeddings "$python" scripts/build-similarity-embeddings.py \
  --features "$work/features.json" --binary "$work/similarity-embeddings.bin" \
  --descriptor "$work/similarity-embeddings.json"
run_step overview node scripts/build-layout.mjs "${layout_args[@]}"
run_step graph "$python" scripts/build-dynamic-layout.py
mv "$work/similarity-embeddings.bin" "$work/similarity-embeddings.json" dist/data/

# The seven sheets are drawn against the packed overview. Package again so
# their checksum and the map bytes agree in the deployable client.
run_step package-map npm run build:production
run_step themes "$theme_python" scripts/build-theme-backgrounds.py
run_step package-final npm run build:production
run_step registration node -e '
  const manifest = require("./dist/client/runtime-manifest.json");
  if (!manifest.registeredBackgrounds) throw Error("Theme sheets do not match the packaged map");
  console.log(manifest.count, "games in catalog version", manifest.version);
'

if [[ "$run_tests" == true ]]; then
  run_step test env PATH="$PWD/.venv/bin:$PATH" npm test
  run_step evaluate npm run evaluate
  echo "Release checks passed. Review $logs/evaluate.log and preview dist/client/."
else
  echo 'Local build only. Release checks were skipped.' >&2
fi
