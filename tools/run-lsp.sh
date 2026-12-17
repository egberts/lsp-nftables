#!/bin/sh
set -eu

launcher=$(realpath "$0")
tools_dir=$(dirname "$launcher")
interpreter="$tools_dir/../.venv/lsp/bin/python"

if [ ! -x "$interpreter" ]; then
    printf '%s\n' "Create the .venv/lsp environment described in the README." >&2
    exit 1
fi

exec "$interpreter" "$tools_dir/run-lsp.py" "$@"
