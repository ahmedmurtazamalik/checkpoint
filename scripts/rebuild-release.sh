#!/usr/bin/env bash
# Rebuild the current, reviewed catalog in place. This script never fetches
# catalog inputs, approves candidates or deploys the resulting static site.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

layout_args=(--incremental)
run_tests=true
weekly=false
for option in "$@"; do
  case "$option" in
    --refit) layout_args=() ;;
    --weekly) weekly=true ;;
    --skip-tests) run_tests=false ;;
    --help|-h)
      cat <<'HELP'
Usage: scripts/rebuild-release.sh [--refit] [--skip-tests] [--weekly]
  --weekly      Run only the catalog publication checks.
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
if [[ "$weekly" == false ]]; then
  run_step descriptions node scripts/discovery-descriptions.mjs --require-complete
fi
if [[ "$run_tests" == true && "$weekly" == false ]]; then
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

# Artwork needs only the packed coordinates and regions. Build the site once.
run_step package-map node --input-type=module - "$work" <<'JS'
import fs from 'node:fs';
import {readCatalog} from './scripts/catalog-source.mjs';
import {packOverview} from './scripts/incremental-layout.mjs';
const dir=process.argv[2],layout=JSON.parse(fs.readFileSync('dist/data/layout.json'));
const ids=readCatalog().map(game=>game.id),overview=packOverview(layout,ids);
fs.writeFileSync(dir+'/map.bin',Buffer.from(overview.coordinates.buffer));
fs.writeFileSync(dir+'/runtime-manifest.json',JSON.stringify({
  count:ids.length,mapUrl:'/map.bin',regions:overview.transformRegions(layout.regions)
}));
JS
run_step themes "$theme_python" scripts/build-theme-backgrounds.py --client "$work"
run_step package-final npm run build:production
run_step registration node -e '
  const manifest = require("./dist/client/runtime-manifest.json");
  if (!manifest.registeredBackgrounds) throw Error("Theme sheets do not match the packaged map");
  console.log(manifest.count, "games in catalog version", manifest.version);
'

if [[ "$weekly" == true ]]; then
  run_step smoke node scripts/check-catalog.mjs
elif [[ "$run_tests" == true ]]; then
  run_step test env PATH="$PWD/.venv/bin:$PATH" npm test
  run_step evaluate npm run evaluate
  echo "Release checks passed. Review $logs/evaluate.log and preview dist/client/."
else
  echo 'Local build only. Release checks were skipped.' >&2
fi
