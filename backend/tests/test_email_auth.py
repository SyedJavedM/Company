"""Email/password auth hardening tests: JWT cookies, refresh, brute-force lockout,
forgot/reset password. (iteration 3)"""
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
API = f"{base_url.rstrip('/')}/api"
LOCAL_API = "http://localhost:8001/api"

backend_env = dotenv_values("/app/backend/.env")
MONGO_URL = os.environ.get("MONGO_URL") or backend_env.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME") or backend_env.get("DB_NAME")


@pytest.fixture(scope="module")
def mongo_db():
    if not MONGO_URL or not DB_NAME:
        pytest.skip("MONGO_URL/DB_NAME missing")
    client = MongoClient(MONGO_URL)
    yield client[DB_NAME]
    client.close()


def _creds():
    p = Path("/app/memory/test_credentials.md")
    c = p.read_text(encoding="utf-8")
    e = re.search(r'(?im)^\s*[-*]\s*Email\s*:\s*`?([^`\s]+)', c)
    pw = re.search(r'(?im)^\s*[-*]\s*Password\s*:\s*`?([^`\s]+)', c)
    if not e or not pw:
        pytest.skip("creds not parsed")
    return {"email": e.group(1), "password": pw.group(1)}


OWNER = _creds()
LEGACY = {"email": "admin@codevora.com", "password": "Admin@Codevora2026"}


# ---------- Mongo-level guarantees ----------
class TestMongoSetup:
    def test_bcrypt_hash_format(self, mongo_db):
        admin = mongo_db.users.find_one({"email": OWNER["email"]})
        assert admin is not None, "owner admin not seeded"
        assert admin.get("role") == "admin"
        assert admin["password"].startswith("$2b$"), admin["password"][:10]

    def test_unique_email_index(self, mongo_db):
        idx = mongo_db.users.index_information()
        assert any(v.get("unique") and v["key"][0][0] == "email" for v in idx.values()), idx

    def test_login_attempts_index(self, mongo_db):
        idx = mongo_db.login_attempts.index_information()
        assert any(v["key"][0][0] == "identifier" for v in idx.values()), idx


# ---------- Owner / legacy admin login + cookies ----------
class TestAdminLogin:
    def test_owner_login_sets_cookies_and_role(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json=OWNER)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["user"]["role"] == "admin"
        assert d["user"]["email"] == OWNER["email"].lower()
        assert "password" not in d["user"] and "_id" not in d["user"]
        assert isinstance(d["token"], str) and len(d["token"]) > 20
        names = {c.name for c in s.cookies}
        assert {"access_token", "refresh_token"} <= names, names
        # httpOnly flag present on set-cookie header
        sc = r.headers.get("set-cookie", "")
        assert "HttpOnly" in sc

    def test_legacy_admin_login(self):
        r = requests.post(f"{API}/auth/login", json=LEGACY)
        assert r.status_code == 200, r.text[:300]
        assert r.json()["user"]["role"] == "admin"

    def test_email_case_insensitive_login(self):
        r = requests.post(f"{API}/auth/login", json={"email": OWNER["email"].upper(),
                                                     "password": OWNER["password"]})
        assert r.status_code == 200, r.text[:300]
        assert r.json()["user"]["email"] == OWNER["email"].lower()

    def test_me_via_cookie_and_bearer_and_refresh(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json=OWNER)
        token = r.json()["token"]

        # cookie-based
        cookie_only = requests.Session()
        cookie_only.cookies.update({"access_token": s.cookies["access_token"]})
        m1 = cookie_only.get(f"{API}/auth/me")
        assert m1.status_code == 200, m1.text[:200]
        assert m1.json()["email"] == OWNER["email"].lower()
        assert "password" not in m1.json()

        # bearer JWT
        m2 = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert m2.status_code == 200, m2.text[:200]
        assert m2.json()["role"] == "admin"

        # refresh issues a new access token
        old_access = s.cookies["access_token"]
        time.sleep(1)
        rr = s.post(f"{API}/auth/refresh")
        assert rr.status_code == 200, rr.text[:200]
        new_token = rr.json()["token"]
        assert isinstance(new_token, str) and len(new_token) > 20
        assert s.cookies["access_token"] != old_access
        m3 = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new_token}"})
        assert m3.status_code == 200

    def test_refresh_without_cookie_401(self):
        r = requests.post(f"{API}/auth/refresh")
        assert r.status_code == 401

    def test_refresh_rejects_access_token_as_refresh(self):
        login = requests.post(f"{API}/auth/login", json=OWNER)
        access = login.json()["token"]
        r = requests.post(f"{API}/auth/refresh", cookies={"refresh_token": access})
        assert r.status_code == 401
        assert "type" in r.json()["detail"].lower() or "invalid" in r.json()["detail"].lower()

    def test_refresh_invalid_token_401(self):
        r = requests.post(f"{API}/auth/refresh", cookies={"refresh_token": "garbage.token.value"})
        assert r.status_code == 401

    def test_logout_clears_cookies(self):
        s = requests.Session()
        s.post(f"{API}/auth/login", json=OWNER)
        r = s.post(f"{API}/auth/logout")
        assert r.status_code == 200 and r.json()["ok"] is True
        assert not s.cookies.get("access_token")
        assert not s.cookies.get("refresh_token")


# ---------- Registration ----------
class TestRegistration:
    email = f"test_reg_{uuid.uuid4().hex[:8]}@example.com"

    @pytest.fixture(scope="class", autouse=True)
    def cleanup(self, mongo_db):
        yield
        mongo_db.users.delete_many({"email": {"$regex": "^test_reg_|^test_short_"}})

    def test_register_sets_cookies_and_lowercases(self, mongo_db):
        s = requests.Session()
        r = s.post(f"{API}/auth/register", json={
            "name": "TEST_ Reg User", "email": self.email.upper(),
            "password": "StrongPass123", "phone": "9999999999", "college": "TEST College"})
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["user"]["email"] == self.email.lower()
        assert d["user"]["role"] == "student"
        assert "password" not in d["user"]
        assert {"access_token", "refresh_token"} <= {c.name for c in s.cookies}
        assert mongo_db.users.find_one({"email": self.email.lower()}) is not None

    def test_duplicate_register_400(self):
        r = requests.post(f"{API}/auth/register", json={
            "name": "dup", "email": self.email, "password": "StrongPass123"})
        assert r.status_code == 400
        assert "already" in r.json()["detail"].lower()

    def test_login_with_registered_account(self):
        r = requests.post(f"{API}/auth/login", json={"email": self.email, "password": "StrongPass123"})
        assert r.status_code == 200
        assert r.json()["user"]["email"] == self.email.lower()

    def test_short_password_422(self):
        r = requests.post(f"{API}/auth/register", json={
            "name": "x", "email": f"test_short_{uuid.uuid4().hex[:6]}@example.com", "password": "123"})
        assert r.status_code == 422, r.status_code
        detail = r.json()["detail"]
        assert isinstance(detail, list) and "msg" in detail[0]


# ---------- Forgot / reset password ----------
class TestForgotReset:
    email = f"test_reset_{uuid.uuid4().hex[:8]}@example.com"
    old_pw = "OldPass12345"
    new_pw = "NewPass12345"

    @pytest.fixture(scope="class", autouse=True)
    def user(self, mongo_db):
        requests.post(f"{API}/auth/register", json={
            "name": "TEST_ Reset User", "email": self.email, "password": self.old_pw})
        yield
        mongo_db.users.delete_many({"email": self.email})
        mongo_db.password_reset_tokens.delete_many({"email": self.email})

    def test_forgot_existing_email_creates_token(self, mongo_db):
        r = requests.post(f"{API}/auth/forgot-password", json={"email": self.email.upper()})
        assert r.status_code == 200
        assert r.json()["ok"] is True
        doc = mongo_db.password_reset_tokens.find_one({"email": self.email, "used": False})
        assert doc is not None
        assert doc["used"] is False
        exp = datetime.fromisoformat(doc["expires_at"])
        assert exp > datetime.now(timezone.utc)
        assert exp < datetime.now(timezone.utc) + timedelta(hours=1, minutes=2)

    def test_forgot_unknown_email_no_enumeration(self, mongo_db):
        unknown = f"test_nobody_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{API}/auth/forgot-password", json={"email": unknown})
        assert r.status_code == 200 and r.json()["ok"] is True
        assert mongo_db.password_reset_tokens.find_one({"email": unknown}) is None

    def test_forgot_invalid_email_422(self):
        r = requests.post(f"{API}/auth/forgot-password", json={"email": "not-an-email"})
        assert r.status_code == 422

    def test_reset_link_logged_to_backend_console(self):
        found = False
        for path in Path("/var/log/supervisor").glob("backend.*.log"):
            try:
                if "PASSWORD RESET LINK" in path.read_text(errors="ignore"):
                    found = True
                    break
            except OSError:
                continue
        assert found, "reset link not present in backend logs"

    def test_reset_invalid_token_400(self):
        r = requests.post(f"{API}/auth/reset-password", json={"token": "bogus-token", "password": "Whatever12345"})
        assert r.status_code == 400

    def test_reset_short_password_422(self, mongo_db):
        doc = mongo_db.password_reset_tokens.find_one({"email": self.email, "used": False})
        r = requests.post(f"{API}/auth/reset-password", json={"token": doc["token"], "password": "abc"})
        assert r.status_code == 422

    def test_reset_expired_token_400(self, mongo_db):
        user = mongo_db.users.find_one({"email": self.email})
        expired = f"expired_{uuid.uuid4().hex}"
        mongo_db.password_reset_tokens.insert_one({
            "token": expired, "user_id": user["id"], "email": self.email,
            "expires_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
            "used": False, "created_at": datetime.now(timezone.utc).isoformat()})
        r = requests.post(f"{API}/auth/reset-password", json={"token": expired, "password": "Whatever12345"})
        assert r.status_code == 400
        assert "expired" in r.json()["detail"].lower()

    def test_reset_success_then_reuse_400_and_login(self, mongo_db):
        doc = mongo_db.password_reset_tokens.find_one({"email": self.email, "used": False,
                                                      "token": {"$not": {"$regex": "^expired_"}}})
        assert doc is not None
        token = doc["token"]
        r = requests.post(f"{API}/auth/reset-password", json={"token": token, "password": self.new_pw})
        assert r.status_code == 200, r.text[:300]
        assert r.json()["ok"] is True
        assert mongo_db.password_reset_tokens.find_one({"token": token})["used"] is True

        # reuse blocked
        r2 = requests.post(f"{API}/auth/reset-password", json={"token": token, "password": self.new_pw})
        assert r2.status_code == 400

        # old password rejected, new password works
        bad = requests.post(f"{API}/auth/login", json={"email": self.email, "password": self.old_pw})
        assert bad.status_code in (401, 429), bad.status_code
        good = requests.post(f"{API}/auth/login", json={"email": self.email, "password": self.new_pw})
        assert good.status_code == 200, good.text[:300]
        assert mongo_db.users.find_one({"email": self.email})["password"].startswith("$2b$")


# ---------- Brute force lockout (localhost for deterministic client IP) ----------
class TestBruteForce:
    email = f"test_lockout_{uuid.uuid4().hex[:8]}@example.com"
    pw = "LockoutPass123"

    @pytest.fixture(scope="class", autouse=True)
    def setup(self, mongo_db):
        requests.post(f"{LOCAL_API}/auth/register", json={
            "name": "TEST_ Lockout", "email": self.email, "password": self.pw})
        mongo_db.login_attempts.delete_many({"identifier": {"$regex": self.email}})
        yield
        mongo_db.login_attempts.delete_many({"identifier": {"$regex": self.email}})
        mongo_db.users.delete_many({"email": self.email})

    def test_five_failures_then_429(self, mongo_db):
        codes = []
        for _ in range(5):
            codes.append(requests.post(f"{LOCAL_API}/auth/login",
                                       json={"email": self.email, "password": "wrongpass"}).status_code)
        assert codes == [401] * 5, codes
        sixth = requests.post(f"{LOCAL_API}/auth/login", json={"email": self.email, "password": "wrongpass"})
        assert sixth.status_code == 429, sixth.status_code
        assert "15 minutes" in sixth.json()["detail"]
        # correct password is also blocked while locked
        locked = requests.post(f"{LOCAL_API}/auth/login", json={"email": self.email, "password": self.pw})
        assert locked.status_code == 429
        attempt = mongo_db.login_attempts.find_one({"identifier": {"$regex": self.email}})
        assert attempt["count"] >= 5

    def test_successful_login_clears_attempts(self, mongo_db):
        mongo_db.login_attempts.delete_many({"identifier": {"$regex": self.email}})
        for _ in range(3):
            requests.post(f"{LOCAL_API}/auth/login", json={"email": self.email, "password": "wrongpass"})
        assert mongo_db.login_attempts.find_one({"identifier": {"$regex": self.email}})["count"] == 3
        ok = requests.post(f"{LOCAL_API}/auth/login", json={"email": self.email, "password": self.pw})
        assert ok.status_code == 200, ok.text[:200]
        assert mongo_db.login_attempts.find_one({"identifier": {"$regex": self.email}}) is None


