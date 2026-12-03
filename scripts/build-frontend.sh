#!/bin/bash
# Build the static frontend into frontend/dist (npm cache stays in .tools/).
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/env.sh"
cd "$GP_ROOT/frontend"
npm ci
exec npm run build
