#!/bin/bash
# ======================================================================
#             VORTEX AI VIDEO UPSCALER LINUX SERVER LAUNCHER
# ======================================================================

# Ensure script halts if a critical command fails
set -e

# Clear screen and show header
clear
echo "======================================================================"
echo "            VORTEX AI VIDEO UPSCALER LINUX LAUNCHER"
echo "======================================================================"

# 1. Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "[-] Error: python3 is not installed or not in your PATH."
    echo "    Please run: sudo apt update && sudo apt install -y python3 python3-venv python3-pip"
    exit 1
fi

# 2. Check if venv directory exists, if not create it
if [ ! -d "venv" ]; then
    echo "[*] Creating isolated Python virtual environment (venv)..."
    python3 -m venv venv
    echo "[+] Virtual environment created successfully!"
fi

# 3. Activate virtual environment
echo "[*] Activating virtual environment..."
source venv/bin/activate

# 4. Check/Install bootstrapper requirements in virtual environment
echo "[*] Bootstrapping packages and dependencies..."
python3 app/bootstrapper.py

# 5. Start Web Server
echo "[*] Launching Web Server..."
python3 app/main.py
