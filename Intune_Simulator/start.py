#!/usr/bin/env python3
"""
Microsoft Intune Simulator - Cross-Platform Launcher
"""
import os
import subprocess
import sys
import threading
import time
import webbrowser

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(CURRENT_DIR)


def ensure_dependencies():
    missing = []
    for pkg in ("flask", "requests"):
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"[*] Installing missing dependencies: {', '.join(missing)}")
        req_file = os.path.join(CURRENT_DIR, "requirements.txt")
        cmd = [sys.executable, "-m", "pip", "install"]
        cmd.extend(["-r", req_file] if os.path.exists(req_file) else missing)
        subprocess.check_call(cmd)


def open_browser_delayed(url: str, delay: float = 1.6):
    def _target():
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_target, daemon=True).start()


def main():
    ensure_dependencies()
    portal_url = "http://127.0.0.1:5001/"
    print("=" * 66)
    print("  Microsoft Intune Graph API v1.0 Simulator & Admin Portal")
    print(f"  Portal URL: {portal_url}")
    print(f"  Graph Base: {portal_url}v1.0/deviceManagement/")
    print("=" * 66)
    open_browser_delayed(portal_url)
    import intune_rest_server
    intune_rest_server.app.run(host="0.0.0.0", port=5001, debug=False, threaded=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Microsoft Intune Simulator stopped.")
        sys.exit(0)
