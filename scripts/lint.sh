#!/bin/bash
# Lint: byte-compile all Python sources and type-check the frontend.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/env.sh"
cd "$GP_ROOT"
.venv/bin/python -m compileall -q -x "ghostproof/fixtures/" ghostproof probe tests
(cd frontend && npm run lint)
