#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Gregular Ledger needs Python 3.9 or newer. Install Python from python.org, then open this file again."
  read -r -p "Press Return to close."
  exit 1
fi
python3 -B server.py --open
read -r -p "Press Return to close."
