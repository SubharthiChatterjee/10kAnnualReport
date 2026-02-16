#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate and install dependencies
source venv/bin/activate
pip install -q -r requirements.txt

# Run the application
echo ""
echo "Starting SEC 10-K Report Fetcher..."
echo ""
python main.py
