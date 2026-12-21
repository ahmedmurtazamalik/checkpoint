#!/usr/bin/env bash
set -euo pipefail

# A PR with only presentation changes needs no catalog compilation.
if [[ "$GITHUB_EVENT_NAME" != pull_request || "$CHECKS" =~ (full|ranking|search|map) ]]; then
  npm run build:production
fi
for check in $CHECKS; do
  case "$check" in
    style) node tests/app-startup.test.mjs ;;
    app) node tests/app-startup.test.mjs; node tests/updates.test.mjs ;;
    map) npm run test:map ;;
    search) node tests/runtime.test.mjs; node tests/browser-runtime.test.mjs ;;
    ranking) node tests/similarity.test.mjs; node tests/runtime.test.mjs; npm run evaluate ;;
    full)
      sudo apt-get update
      sudo apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-eng
      python3 -m venv .venv
      .venv/bin/python -m pip install -r scripts/layout-requirements.txt -r scripts/description-requirements.txt
      npm run check
      PATH="$PWD/.venv/bin:$PATH" npm test
      npm run evaluate
      ;;
    *) exit 2 ;;
  esac
done
