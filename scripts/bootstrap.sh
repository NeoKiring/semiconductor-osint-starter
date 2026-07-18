#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

if [[ ! -f "${PROJECT_ROOT}/pyproject.toml" ]]; then
  echo "ERROR: Could not identify repository root from ${SCRIPT_DIR}" >&2
  exit 2
fi

cd "${PROJECT_ROOT}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi
exec "${PYTHON_BIN}" "${PROJECT_ROOT}/scripts/bootstrap.py" "$@"
