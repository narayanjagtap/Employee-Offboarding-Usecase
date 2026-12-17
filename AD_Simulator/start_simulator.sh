#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "======================================================================"
echo "          Active Directory Domain Services REST Simulator v2.1"
echo "======================================================================"
echo ""

# Find python3 or python
if command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
else
    echo "[ERROR] Python was not found in your system PATH!"
    echo "Please install Python 3.8 or higher."
    exit 1
fi

echo "[*] Using $($PYTHON_CMD --version)"

# Check and install dependencies
if ! $PYTHON_CMD -c "import flask, requests" >/dev/null 2>&1; then
    echo "[*] Installing dependencies (Flask, requests)..."
    $PYTHON_CMD -m pip install -r requirements.txt
else
    echo "[*] Dependencies are already installed."
fi

echo ""
echo "======================================================================"
echo "  Starting Active Directory Simulator on http://127.0.0.1:5000/"
echo "  Press CTRL+C to stop."
echo "======================================================================"
echo ""

# Open browser if available
if command -v xdg-open >/dev/null 2>&1; then
    (sleep 2 && xdg-open "http://127.0.0.1:5000/") &
elif command -v open >/dev/null 2>&1; then
    (sleep 2 && open "http://127.0.0.1:5000/") &
fi

exec $PYTHON_CMD ad_rest_server.py

