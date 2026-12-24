#!/bin/bash
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
"$SCRIPT_DIR/install-dependencies.sh"
status=$?
echo
if [ "$status" -eq 0 ]; then echo "Dependency setup finished."; else echo "Dependency setup failed (exit $status)."; fi
read -r -p "Press Return to close this window... " _
exit "$status"
