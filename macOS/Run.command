#!/bin/bash
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
"$SCRIPT_DIR/run.sh"
status=$?
echo
if [ "$status" -eq 0 ]; then echo "Platform startup finished."; else echo "Platform startup failed (exit $status)."; fi
read -r -p "Press Return to close this window... " _
exit "$status"
