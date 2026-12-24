#!/bin/bash
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
"$SCRIPT_DIR/stop.sh"
status=$?
echo
if [ "$status" -eq 0 ]; then echo "Platform stopped."; else echo "Platform stop failed (exit $status)."; fi
read -r -p "Press Return to close this window... " _
exit "$status"
