# Antigravity Assistant Instructions for Active Directory Simulator

## Project Overview
This repository contains a self-contained Windows Active Directory Domain Services (AD DS) Simulator and Web Management Portal.

## How to Start the Simulator
When the user asks to start, run, or launch the AD Simulator:
1. Execute `python ad_rest_server.py` as a background process or daemon on port `5000`.
2. Confirm the server is running on `http://127.0.0.1:5000/`.
3. Provide the user with the portal link: [http://127.0.0.1:5000/](http://127.0.0.1:5000/).

## Key Architecture
- **Web Portal & REST Server**: `ad_rest_server.py`
  - Runs on `http://127.0.0.1:5000/` or `http://localhost:5000/`
  - Includes real-time auto-sync, quick account creation (with Email), account lock/unlock, password reset, and user deletion.
- **AD Core Engine**: `ad_simulator.py`
  - Thread-safe directory manipulation with `threading.RLock()`.
  - Auto-manages Employee ID generation (`EP_101`, `EP_102`, etc.) unified with `sAMAccountName`.
- **Database File**: `ad_directory.json`
  - Automatically read and written by `ad_simulator.py`.
- **Testing**:
  - Run `python test_simulator.py` to validate all 11 endpoints.

