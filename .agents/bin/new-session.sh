#!/bin/sh
# Create or bind a chat; argument forms are defined in .agents/DOCS.md.
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
exec python3 "$root/.agents/bin/sessions.py" create "$@"
