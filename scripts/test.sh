#!/bin/bash
# Run the Python test suite with the project-local venv.
# Exit code 5 (no tests collected) is treated as success while tests/ is empty.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/env.sh" || exit 1
cd "$GP_ROOT"
.venv/bin/python -m pytest "$@"
rc=$?
[ "$rc" -eq 5 ] && exit 0
exit "$rc"
