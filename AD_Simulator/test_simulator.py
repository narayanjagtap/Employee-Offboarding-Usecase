#!/usr/bin/env python3
"""
Active Directory Simulator - Comprehensive Test Suite
Verifies all REST API endpoints, web portal response, CORS headers,
user creation (with Email), account locking/unlocking, password reset,
and account deletion.
"""
import time
import threading
import sys
import requests

BASE_URL = "http://127.0.0.1:5000"

def is_server_running():
    try:
        r = requests.get(f"{BASE_URL}/", timeout=1.5)
        return r.status_code == 200
    except Exception:
        return False

def ensure_server():
    if is_server_running():
        print("[*] Detected running server at", BASE_URL)
        return None
    
    print("[*] Server not currently running. Starting temporary in-process server...")
    import ad_rest_server
    server_thread = threading.Thread(
        target=lambda: ad_rest_server.app.run(host="127.0.0.1", port=5000, debug=False, threaded=True),
        daemon=True
    )
    server_thread.start()
    
    for _ in range(15):
        time.sleep(0.4)
        if is_server_running():
            print("[*] In-process server is ready on", BASE_URL)
            return server_thread
    print("[ERROR] Timed out waiting for server to start.")
    sys.exit(1)

def run_tests():
    print("\n" + "=" * 68)
    print("      Running Active Directory Simulator Validation Tests")
    print("=" * 68)
    
    tests = []
    
    def test_case(name, func):
        try:
            res = func()
            if res:
                tests.append((name, "PASS", res))
                print(f" [PASS] {name} -> {res}")
            else:
                tests.append((name, "FAIL", "Returned falsy"))
                print(f" [FAIL] {name}")
        except Exception as e:
            tests.append((name, "FAIL", str(e)))
            print(f" [FAIL] {name} -> Error: {e}")

    # Test 1: Web Portal HTML
    def t1():
        r = requests.get(f"{BASE_URL}/", headers={"Accept": "text/html"})
        return f"HTTP {r.status_code}, {len(r.text)} bytes received" if r.status_code == 200 and "Active Directory" in r.text else False
    test_case("1. Web Portal HTML Rendering", t1)

    # Test 2: List Users
    def t2():
        r = requests.get(f"{BASE_URL}/api/ad/users")
        d = r.json()
        count = d.get("count", 0)
        return f"{count} accounts listed in directory" if r.status_code == 200 and count > 0 else False
    test_case("2. List Users (/api/ad/users)", t2)

    # Test 3: Next Employee ID
    def t3():
        r = requests.get(f"{BASE_URL}/api/ad/next_emp_id")
        emp = r.json().get("next_employee_id")
        return f"Generated ID: {emp}" if r.status_code == 200 and emp and emp.startswith("EP_") else False
    test_case("3. Auto Employee ID Generation", t3)

    # Test 4: User Exists
    def t4():
        r = requests.get(f"{BASE_URL}/api/ad/is_user_exists?username=cub8785")
        d = r.json()
        return f"User 'cub8785' exists: {d.get('exists')}" if d.get("exists") is True else False
    test_case("4. Check User Exists (/api/ad/is_user_exists)", t4)

    # Test 5: Check Locked
    def t5():
        r = requests.get(f"{BASE_URL}/api/ad/is_account_locked?username=cub8785")
        d = r.json()
        return f"Account is_locked: {d.get('is_locked')}, badPwdCount: {d.get('badPwdCount')}" if "is_locked" in d else False
    test_case("5. Check Account Lock Status", t5)

    # Test 6: Unlock Account
    def t6():
        r = requests.post(f"{BASE_URL}/api/ad/unlock_account", json={"username": "cub8785"})
        d = r.json()
        return f"Result: {d.get('status')}, message: {d.get('message')}" if d.get("status") == "SUCCESS" else False
    test_case("6. Unlock Account (/api/ad/unlock_account)", t6)

    # Test 7: Lock Account
    def t7():
        r = requests.post(f"{BASE_URL}/api/ad/lock_account", json={"username": "cub8785"})
        d = r.json()
        return f"Result: {d.get('status')}, badPwdCount: 5" if d.get("status") == "SUCCESS" else False
    test_case("7. Lock Account (/api/ad/lock_account)", t7)

    # Test 8: Reset Password
    def t8():
        r = requests.post(f"{BASE_URL}/api/ad/reset_password", json={"username": "cub8785"})
        d = r.json()
        pwd = d.get("temp_password")
        return f"Temp password generated: {pwd}" if d.get("status") == "SUCCESS" and pwd else False
    test_case("8. Reset Password (/api/ad/reset_password)", t8)

    # Test 9: Create User with Email field
    test_user = "validation.testbot"
    test_email = "validation.testbot@custombank.corp"
    def t9():
        r = requests.post(f"{BASE_URL}/api/ad/create_user", json={
            "username": test_user,
            "displayName": "Validation TestBot",
            "mail": test_email,
            "department": "Engineering",
            "is_locked": False
        })
        d = r.json()
        u = d.get("user", {})
        ok = (r.status_code == 201 and u.get("sAMAccountName") == test_user and u.get("mail") == test_email)
        return f"Created: {test_user} | Email: {u.get('mail')} | EmpID: {u.get('employeeID')}" if ok else False
    test_case("9. Create User With Email (/api/ad/create_user)", t9)

    # Test 10: Delete User (Universal POST + Query param)
    def t10():
        r = requests.post(f"{BASE_URL}/api/ad/delete_user", json={"username": test_user})
        d = r.json()
        return f"Deleted: {test_user} ({d.get('message')})" if d.get("status") == "SUCCESS" else False
    test_case("10. Delete User (/api/ad/delete_user)", t10)

    # Test 11: CORS Preflight
    def t11():
        r = requests.options(f"{BASE_URL}/api/ad/delete_user")
        allowed = r.headers.get("Access-Control-Allow-Origin")
        methods = r.headers.get("Access-Control-Allow-Methods")
        return f"CORS Allowed Origin: {allowed}, Methods: {methods}" if allowed == "*" else False
    test_case("11. CORS Preflight & Headers", t11)

    print("\n" + "=" * 68)
    passed = sum(1 for _, st, _ in tests if st == "PASS")
    total = len(tests)
    print(f" Summary: {passed}/{total} tests PASSED")
    print("=" * 68 + "\n")
    return passed == total

if __name__ == "__main__":
    ensure_server()
    success = run_tests()
    sys.exit(0 if success else 1)

