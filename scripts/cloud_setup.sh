#!/usr/bin/env bash
# Setup script for a Claude Code cloud session (claude.ai/code).
#
# Paste this line into the environment's "Setup script" field:
#
#     bash scripts/cloud_setup.sh
#
# Why it exists: .mcp.json starts the server with `.venv/Scripts/python.exe`,
# the Windows venv layout. A cloud session runs on Linux, where the
# interpreter is `.venv/bin/python`, so the frc-cad-copilot server would not
# start. Rather than edit .mcp.json (and break the Windows machine), this
# links the Windows path to the Linux interpreter.
#
# A cloud session has no .env: the offline test suite needs no keys. Give it
# ONSHAPE_ACCESS_KEY / ONSHAPE_SECRET_KEY as environment variables only when
# a live run is meant, because every live request spends the annual
# allocation (see CLAUDE.md).
#
# Safe to run twice: an existing Linux venv is reused.

set -euo pipefail

cd "$(dirname "$0")/.."

# Never run this on the Windows machine. There .venv/Scripts/python.exe is
# the real interpreter, and replacing it with a link would break the venv
# that .mcp.json and the frc-copilot workspace depend on (a venv was already
# half-deleted once on 2026-12-09, see STATUS.md).
case "$(uname -s)" in
  Linux|Darwin) ;;
  *)
    echo "cloud_setup.sh: refusing to run on $(uname -s); this is for Linux cloud sessions." >&2
    exit 1
    ;;
esac
if [ -e .venv/Scripts/python.exe ] && [ ! -L .venv/Scripts/python.exe ]; then
  echo "cloud_setup.sh: .venv/Scripts/python.exe is a real file (a Windows venv); not touching it." >&2
  exit 1
fi

# README: Python 3.10+ (developed on 3.11).
PY="${PYTHON:-python3}"
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "cloud_setup.sh: $PY is $("$PY" --version 2>&1); Python 3.10+ is required." >&2
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

# The path .mcp.json names, pointing at the Linux interpreter.
mkdir -p .venv/Scripts
ln -sf ../bin/python .venv/Scripts/python.exe

echo "cloud_setup.sh: ready ($(.venv/Scripts/python.exe --version))."
echo "  tests:  ./.venv/Scripts/python.exe -m pytest tests/ -q"
