import os
import json
import random
import string
import re
import threading
from datetime import datetime

# AD_SIM_DB_FILE lets tests (or a second instance) point the simulator at another JSON store.
AD_DB_FILE = os.environ.get("AD_SIM_DB_FILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "ad_directory.json")

# Standard AD userAccountControl flags
UAC_NORMAL_ACCOUNT = 512       # 0x0200 - Normal user account
UAC_ACCOUNTDISABLE = 514       # 0x0202 - Disabled user account

class ActiveDirectorySimulator:
    """
    Simulates a Windows Active Directory Domain Controller (AD DC).
    Stores directory attributes:
      - sAMAccountName (username)
      - employeeID (Unique Employee ID, e.g. EP_101)
      - displayName
      - userPrincipalName
      - mail
      - userAccountControl (512 = Active, 514 = Disabled)
      - lockoutTime (0 = Unlocked, >0 = Locked)
      - badPwdCount (Count of failed logins)
      - pwdLastSet (0 = must change at next logon, or timestamp)
      - department
    """
    def __init__(self, db_path=AD_DB_FILE):
        self.db_path = os.path.abspath(db_path)
        self.lock = threading.RLock()
        self.users = {}
        self._last_mtime = 0
        self.load_or_seed()

    def reload_if_changed(self):
        """Auto-reloads the user database from disk if modified by another process/script."""
        with self.lock:
            if not os.path.exists(self.db_path):
                return
            try:
                mtime = os.path.getmtime(self.db_path)
                if mtime != self._last_mtime:
                    with open(self.db_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        if isinstance(data, dict) and data:
                            self.users = data
                    self._last_mtime = mtime
            except Exception as e:
                pass

    def load_or_seed(self):
        with self.lock:
            if os.path.exists(self.db_path):
                try:
                    with open(self.db_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        if isinstance(data, dict) and data:
                            self.users = data
                            self._last_mtime = os.path.getmtime(self.db_path)
                            # SupportFlo offboarding accounts: add idempotently to an existing store.
                            from ad_offboarding import apply_offboarding_seed
                            if apply_offboarding_seed(self.users):
                                self.save()
                            return
                except Exception as e:
                    print(f"[AD Simulator] Warning: Could not read {self.db_path}: {e}")
            
            self.seed_default_users()
            self.save()

    def save(self):
        with self.lock:
            try:
                with open(self.db_path, "w", encoding="utf-8") as f:
                    json.dump(self.users, f, indent=2)
                self._last_mtime = os.path.getmtime(self.db_path)
                return True
            except Exception as e:
                print(f"[AD Simulator] Error saving database: {e}")
                return False

    def generate_next_employee_id(self, preferred_id=None):
        """
        Auto-generates the next unique Employee ID (e.g. EP_103, EP_104).
        If preferred_id is given and not already taken, returns it.
        """
        if preferred_id and str(preferred_id).strip():
            candidate = str(preferred_id).strip().upper()
            if not self.find_user_key(candidate):
                return candidate

        # Find the next clean sequential employee ID starting from EP_101, EP_102...
        max_num = 100
        for u in self.users.values():
            emp_id = str(u.get("employeeID", "")).strip()
            m = re.search(r"^EP[_-]?(\d+)$", emp_id, re.I)
            if m:
                try:
                    num = int(m.group(1))
                    if 100 <= num < 1000 and num > max_num:
                        max_num = num
                except ValueError:
                    pass

        return f"EP_{max_num + 1}"

    def find_user_key(self, identifier):
        """
        Resolves an identifier (sAMAccountName, employeeID, mail, email, or UPN)
        to the primary dictionary key in self.users. Case-insensitive and URL-decode resilient.
        """
        if not identifier:
            return None
        import urllib.parse
        ident = urllib.parse.unquote(str(identifier).strip()).lower()
        if not ident:
            return None
        
        # 1. Direct dictionary key match
        if ident in self.users:
            return ident
        
        # 2. Check employeeID (exact match case-insensitive)
        for key, u in list(self.users.items()):
            emp = str(u.get("employeeID", "")).strip().lower()
            if emp and emp == ident:
                return key

        # 3. Check sAMAccountName case-insensitive
        for key, u in list(self.users.items()):
            sam = str(u.get("sAMAccountName", "")).strip().lower()
            if sam and sam == ident:
                return key

        # 4. Check mail or email
        for key, u in list(self.users.items()):
            mail = str(u.get("mail", "")).strip().lower()
            email = str(u.get("email", "")).strip().lower()
            if (mail and mail == ident) or (email and email == ident):
                return key

        # 5. Check userPrincipalName
        for key, u in list(self.users.items()):
            upn = str(u.get("userPrincipalName", "")).strip().lower()
            if upn and upn == ident:
                return key

        # 6. Fallback: If identifier is an email (e.g. user@company.com), check if username prefix matches sAMAccountName
        if "@" in ident:
            prefix = ident.split("@")[0].strip().lower()
            if prefix in self.users:
                return prefix
            for key, u in list(self.users.items()):
                sam = str(u.get("sAMAccountName", "")).strip().lower()
                if sam and sam == prefix:
                    return key

        return None

    def find_user(self, identifier):
        self.reload_if_changed()
        key = self.find_user_key(identifier)
        if key:
            return key, self.users[key]
        return None, None

    def seed_default_users(self):
        print("[AD Simulator] Seeding simulated Active Directory accounts...")
        self.users = {}
        
        # 1. Accounts with specific test states (Unique single accounts with both Username and Employee ID)
        self.add_user("cub8785", display_name="Priyadharshini", mail="cub8785@bank.corp",
                      employee_id="EP_8785", is_active=True, is_locked=True, bad_pwd_count=5, dept="Branch Banking")
        self.add_user("mroq", display_name="Naresh Desai", mail="mroq@bank.corp",
                      employee_id="EP_MROQ", is_active=True, is_locked=False, bad_pwd_count=0, dept="Adilabad BDM")
        self.add_user("lprpq", display_name="Lakshmi Priya L", mail="lprpq@bank.corp",
                      employee_id="EP_LPRPQ", is_active=True, is_locked=False, bad_pwd_count=0, dept="Egmore BDM")
        self.add_user("ecggf", display_name="Staff ECGGF", mail="ecggf@bank.corp",
                      employee_id="EP_ECGGF", is_active=True, is_locked=True, bad_pwd_count=6, dept="Retail Assets")
        self.add_user("didag", display_name="V Balaji", mail="didag@bank.corp",
                      employee_id="EP_DIDAG", is_active=True, is_locked=False, bad_pwd_count=0, dept="Coimbatore BDM")
        
        # Unified single account for Hritik Sontakke (Username: hritik.sontakke, Employee ID: EP_101)
        self.add_user("hritik.sontakke", display_name="Hritik Sontakke", mail="hritik.sontakke_cw@valuedx.com",
                      employee_id="EP_101", is_active=True, is_locked=True, bad_pwd_count=5, dept="Engineering")
        
        # Unified single account for Apoorva Giri (Username: apoorva.giri, Employee ID: EP_102)
        self.add_user("apoorva.giri", display_name="Apoorva Giri", mail="apoorvagiri2003@gmail.com",
                      employee_id="EP_102", is_active=True, is_locked=True, bad_pwd_count=5, dept="Branch Staff")

        # Unified single account for Harsh Makadiya (Username: Harsh.Makadiya, Employee ID: EP_108)
        self.add_user("harsh.makadiya", display_name="Harsh", mail="harsh.makadiya@bank.corp",
                      employee_id="EP_108", is_active=True, is_locked=True, bad_pwd_count=5, dept="Branch Banking")
        
        # Disabled account for testing business rule
        self.add_user("disabled_emp_99", display_name="Former Staff 99", mail="emp99@bank.corp",
                      employee_id="EP_99", is_active=False, is_locked=False, dept="Ex-Staff")

        # Seed other known bank users as Active
        other_staff = [
            "cub2746", "cub15756", "cub17037", "cub18106", "cub11764", "cub8605",
            "cub3633", "cub11960", "cub14623", "cub16664", "cub5993", "cub13452",
            "cub9626", "cub9238", "cub14885", "cub18169", "cub15593", "cub17515",
            "cub16057", "cub10713", "cub16238", "cub13801", "cub2029", "cub18321",
            "cub9084", "cub4513", "cub16268", "cub16463", "cub3115", "cub13098",
            "cub12879", "cub17802", "cub5242", "cub8331", "cub12679", "cub9827",
            "cub10206", "cub14509", "cub3195", "cub8984", "cub13648"
        ]
        for uname in other_staff:
            if uname not in self.users:
                is_locked = (hash(uname) % 3 == 0)
                bad_count = 4 if is_locked else 0
                emp_id = f"EP_{uname[3:]}" if uname.startswith("cub") and uname[3:].isdigit() else f"EP_{uname.upper()}"
                self.add_user(uname, display_name=f"Staff {uname.upper()}",
                              mail=f"{uname}@bank.corp", employee_id=emp_id, is_active=True,
                              is_locked=is_locked, bad_pwd_count=bad_count, dept="Branch Staff")

        # SupportFlo offboarding demo accounts (contoso.sim): rmehta, rmehta-admin, decoy rmehta2, adesai, pnair
        from ad_offboarding import apply_offboarding_seed
        apply_offboarding_seed(self.users, overwrite=True)

    def add_user(self, username, display_name="", mail="", employee_id="", is_active=True, is_locked=False, bad_pwd_count=0, dept="General", last_action="Initial Provisioning"):
        with self.lock:
            uname = username.strip().lower()
            uac = UAC_NORMAL_ACCOUNT if is_active else UAC_ACCOUNTDISABLE
            now_ts = int(datetime.now().timestamp())
            lock_ts = now_ts if is_locked else 0
            
            # Auto-create employee_id if missing
            if not employee_id or not str(employee_id).strip():
                emp_id = self.generate_next_employee_id()
            else:
                emp_id = str(employee_id).strip().upper()
            
            mail_val = mail.strip() if (mail and str(mail).strip()) else f"{uname}@bank.corp"
            self.users[uname] = {
                "sAMAccountName": username.strip(),
                "employeeID": emp_id,
                "displayName": display_name or username.strip().upper(),
                "userPrincipalName": f"{uname}@bank.corp",
                "mail": mail_val,
                "email": mail_val,
                "userAccountControl": uac,
                "is_active": is_active,
                "lockoutTime": lock_ts,
                "is_locked": is_locked,
                "badPwdCount": bad_pwd_count,
                "pwdLastSet": now_ts,
                "department": dept,
                "last_action": last_action,
                "last_action_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": now_ts
            }
            return self.users[uname]

    def update_user(self, identifier, display_name=None, mail=None, employee_id=None, is_active=None, is_locked=None, bad_pwd_count=None, dept=None, last_action=None):
        with self.lock:
            self.reload_if_changed()
            key = self.find_user_key(identifier)
            if not key or key not in self.users:
                return False, "User not found"
            
            u = self.users[key]
            if display_name is not None and display_name.strip():
                u["displayName"] = display_name.strip()
            if mail is not None and mail.strip():
                u["mail"] = mail.strip()
                u["email"] = mail.strip()
            if employee_id is not None and employee_id.strip():
                u["employeeID"] = employee_id.strip().upper()
            if dept is not None and dept.strip():
                u["department"] = dept.strip()
            if is_active is not None:
                u["is_active"] = bool(is_active)
                u["userAccountControl"] = UAC_NORMAL_ACCOUNT if u["is_active"] else UAC_ACCOUNTDISABLE
            if is_locked is not None:
                u["is_locked"] = bool(is_locked)
                u["lockoutTime"] = int(datetime.now().timestamp()) if u["is_locked"] else 0
                if u["is_locked"] and bad_pwd_count is None and u.get("badPwdCount", 0) < 3:
                    u["badPwdCount"] = 5
                elif not u["is_locked"] and bad_pwd_count is None:
                    u["badPwdCount"] = 0
            if bad_pwd_count is not None:
                u["badPwdCount"] = int(bad_pwd_count)
            now_ts = int(datetime.now().timestamp())
            u["last_action"] = last_action or "Updated via AD Portal"
            u["last_action_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            u["updated_at"] = now_ts
            self.save()
            return True, f"User '{u.get('sAMAccountName', key)}' updated successfully."

    def delete_user(self, identifier):
        with self.lock:
            self.reload_if_changed()
            key = self.find_user_key(identifier)
            if key and key in self.users:
                uname = self.users[key].get("sAMAccountName", key)
                del self.users[key]
                self.save()
                return True, f"User '{uname}' deleted successfully."
            return False, f"User '{identifier}' not found in Active Directory."

    # ================= Required Workflow Verification Operations =================

    def check_user_exists(self, identifier):
        """Step 1: Check if user has an account in AD by username OR employee_id"""
        self.reload_if_changed()
        key = self.find_user_key(identifier)
        if key and key in self.users:
            return True, self.users[key]
        return False, None

    def is_user_active(self, identifier):
        """Step 2: Check if user is active (userAccountControl)"""
        exists, u = self.check_user_exists(identifier)
        if not exists:
            return False, "User not found in Active Directory"
        uac = u.get("userAccountControl", UAC_NORMAL_ACCOUNT)
        is_active = (uac & 0x0002) == 0 and u.get("is_active", True)
        status_msg = "Account Active" if is_active else "Account Disabled"
        return is_active, status_msg

    def is_user_locked(self, identifier):
        """Step 3: Check if account is locked out"""
        exists, u = self.check_user_exists(identifier)
        if not exists:
            return False, "User not found in Active Directory"
        is_locked = u.get("lockoutTime", 0) > 0 or u.get("is_locked", False) or u.get("badPwdCount", 0) >= 3
        status_msg = f"Account Locked (badPwdCount={u.get('badPwdCount', 0)})" if is_locked else "Account Unlocked"
        return is_locked, status_msg

    def unlock_user(self, identifier):
        """Step 3b: Unlock the account and reset lockout counters"""
        self.reload_if_changed()
        key = self.find_user_key(identifier)
        if not key or key not in self.users:
            return False, "User not found"
        
        now_ts = int(datetime.now().timestamp())
        self.users[key]["lockoutTime"] = 0
        self.users[key]["is_locked"] = False
        self.users[key]["badPwdCount"] = 0
        self.users[key]["last_action"] = "Unlocked by IT Helpdesk"
        self.users[key]["last_action_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.users[key]["updated_at"] = now_ts
        self.save()
        return True, f"Account '{self.users[key].get('sAMAccountName', key)}' successfully unlocked in Active Directory."

    def lock_user(self, identifier):
        """Locks a user account for testing workflow automation"""
        self.reload_if_changed()
        key = self.find_user_key(identifier)
        if not key or key not in self.users:
            return False, "User not found"
        
        now_ts = int(datetime.now().timestamp())
        self.users[key]["is_locked"] = True
        self.users[key]["badPwdCount"] = 5
        self.users[key]["lockoutTime"] = now_ts
        self.users[key]["last_action"] = "Locked manually for testing"
        self.users[key]["last_action_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.users[key]["updated_at"] = now_ts
        self.save()
        return True, f"User account '{self.users[key].get('sAMAccountName', key)}' has been locked (badPwdCount=5)."

    def reset_password(self, identifier, temp_password=None, must_change_at_next_logon=True):
        """Step 4: Reset password with standard domain password policy"""
        self.reload_if_changed()
        key = self.find_user_key(identifier)
        if not key or key not in self.users:
            return False, None, "User not found"
        
        if not temp_password:
            # Generate compliant password: 1 uppercase, 1 lowercase, 1 digit, 1 special char, 12 chars
            letters = string.ascii_letters
            digits = string.digits
            specials = "#!@$%&*"
            rand_chars = [
                random.choice(string.ascii_uppercase),
                random.choice(string.ascii_lowercase),
                random.choice(digits),
                random.choice(specials)
            ] + [random.choice(letters + digits) for _ in range(8)]
            random.shuffle(rand_chars)
            temp_password = "Bank@" + "".join(rand_chars[:6]) + str(random.randint(10, 99)) + "!"

        now_ts = int(datetime.now().timestamp())
        self.users[key]["pwdLastSet"] = 0 if must_change_at_next_logon else now_ts
        self.users[key]["badPwdCount"] = 0
        self.users[key]["is_locked"] = False
        self.users[key]["lockoutTime"] = 0
        self.users[key]["last_action"] = "Password Reset by IT Helpdesk"
        self.users[key]["last_action_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.users[key]["updated_at"] = now_ts
        self.save()
        return True, temp_password, "Password reset successfully. Must change at next logon."

if __name__ == "__main__":
    ad = ActiveDirectorySimulator()
    print(f"\n[AD Simulator] Active Directory initialized with {len(ad.users)} user accounts.")
    print("Testing check on 'cub8785':")
    exists, u = ad.check_user_exists("cub8785")
    print(f"  cub8785: Exists={exists}, EmployeeID={u.get('employeeID')}")
    
    print("Testing lookup by EmployeeID 'EP_101':")
    exists, u = ad.check_user_exists("EP_101")
    print(f"  EP_101: Exists={exists}, Username={u.get('sAMAccountName')}, Display={u.get('displayName')}")
    
    print("Testing lookup by Username 'hritik.sontakke':")
    exists, u = ad.check_user_exists("hritik.sontakke")
    print(f"  hritik.sontakke: Exists={exists}, EmployeeID={u.get('employeeID')}, Display={u.get('displayName')}")
