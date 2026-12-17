#!/usr/bin/env python3
"""
Active Directory Simulator - Universal Cross-Platform Launcher
Works on Windows, Linux, and macOS.
Auto-checks dependencies, starts the REST server, and opens the Web Portal.
"""
import os
import sys
import subprocess
import time
import threading
import webbrowser

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(CURRENT_DIR)

def ensure_dependencies():
    """Ensure flask and requests are installed, installing them via pip if missing."""
    missing = []
    try:
        import flask
    except ImportError:
        missing.append("flask")
    try:
        import requests
    except ImportError:
        missing.append("requests")
    
    if missing:
        print(f"[*] Missing dependencies detected: {', '.join(missing)}")
        print("[*] Installing required packages via pip...")
        req_file = os.path.join(CURRENT_DIR, "requirements.txt")
        cmd = [sys.executable, "-m", "pip", "install"]
        if os.path.exists(req_file):
            cmd.extend(["-r", req_file])
        else:
            cmd.extend(missing)
        try:
            subprocess.check_call(cmd)
            print("[*] Dependencies installed successfully.\n")
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] Failed to install dependencies: {e}")
            print("Please manually run: pip install -r requirements.txt")
            sys.exit(1)
    else:
        print("[*] All dependencies (Flask, requests) are satisfied.")

def open_browser_delayed(url, delay=1.5):
    """Opens the web browser after a short delay to allow the server to start."""
    def _target():
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_target, daemon=True).start()

def main():
    print("=" * 66)
    print("      Active Directory Domain Services REST Simulator v2.1")
    print("=" * 66)
    
    ensure_dependencies()
    
    portal_url = "http://127.0.0.1:5000/"
    print(f"[*] Web Portal:    {portal_url}")
    print(f"[*] API Base:      {portal_url}api/ad/")
    print(f"[*] Database file: {os.path.join(CURRENT_DIR, 'ad_directory.json')}")
    print("[*] Opening Web Portal in default browser...")
    print("=" * 66)
    print("[*] Press CTRL+C at any time to stop the simulator.\n")
    
    open_browser_delayed(portal_url, delay=1.8)
    
    # Import and run server
    import ad_rest_server
    ad_rest_server.app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Active Directory Simulator stopped by user. Goodbye!")
        sys.exit(0)

