# Project-local toolchain environment for GhostProof.
# Usage (always with bash and an absolute path):
#   /bin/bash -c 'source /abs/path/to/ghostproof/scripts/env.sh && <cmd>'
# It only sets variables for the current process; it never edits shell profiles,
# never changes the caller's working directory, and never installs anything.

if [ -z "${BASH_VERSION:-}" ]; then
  echo "env.sh: must be sourced from bash (use /bin/bash -c 'source <abs path>/scripts/env.sh && ...')" >&2
  return 1 2>/dev/null || exit 1
fi

_gp_script="${BASH_SOURCE[0]}"
case "$_gp_script" in
  /*) ;;
  *) _gp_script="$PWD/$_gp_script" ;;
esac
GP_ROOT="$(cd "$(dirname "$_gp_script")/.." >/dev/null 2>&1 && pwd -P)"
unset _gp_script
if [ -z "$GP_ROOT" ] || [ ! -d "$GP_ROOT/.kiro" ] || [ ! -f "$GP_ROOT/scripts/env.sh" ]; then
  echo "env.sh: cannot resolve GhostProof root (got '$GP_ROOT'; expected a directory containing .kiro/ and scripts/env.sh)" >&2
  unset GP_ROOT
  return 1 2>/dev/null || exit 1
fi
export GP_ROOT

export UV_UNMANAGED_INSTALL="$GP_ROOT/.tools/uv-bin"
export UV_PYTHON_INSTALL_DIR="$GP_ROOT/.python"
export UV_CACHE_DIR="$GP_ROOT/.tools/uv-cache"
export UV_PYTHON_CACHE_DIR="$GP_ROOT/.tools/uv-python-cache"
export UV_PYTHON_BIN_DIR="$GP_ROOT/.tools/py-bin"
export UV_NO_MODIFY_PATH=1
export UV_PYTHON_INSTALL_BIN=0
export UV_PYTHON_PREFERENCE=only-managed
# "manual" blocks implicit downloads only; an explicit `uv python install` is still allowed.
export UV_PYTHON_DOWNLOADS=manual
export PIP_CACHE_DIR="$GP_ROOT/.tools/pip-cache"
export PIP_REQUIRE_VIRTUALENV=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
export npm_config_cache="$GP_ROOT/.tools/npm-cache"
export npm_config_update_notifier=false
export npm_config_fund=false
export npm_config_audit=false
export PATH="$GP_ROOT/.tools/uv-bin:$PATH"

if [ -n "${GP_ENV_VERBOSE:-}" ]; then
  echo "GP_ROOT=$GP_ROOT"
  echo "script=$GP_ROOT/scripts/env.sh"
  env | grep -E '^(UV_|PIP_|npm_config_)' | sort
fi
