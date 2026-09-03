"""Tests for Emergent-managed Google auth seams: session token cookie/Bearer, logout, invalid session exchange."""
import os
import subprocess
import time

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")
API = f"{BASE_URL}/api"


def _mongosh(script):
    out = subprocess.run(["mongosh", "--quiet", "--eval", script], capture_output=True, text=True)
    return out.stdout.strip()


@pytest.fixture(scope="module")
def google_session():
    """Create a google-style user + session in codevora_db via mongosh."""
    ts = int(time.time() * 1000)
    user_id = f"user_test{ts}"
    token = f"test_session_{ts}"
    email = f"test.user.{ts}@example.com"
    script = f"""
use('codevora_db');
db.users.insertOne({{id:'{user_id}',user_id:'{user_id}',email:'{email}',name:'TEST_Google User',picture:'https://via.placeholder.com/150',role:'student',auth_provider:'google',created_at:new Date().toISOString()}});
db.user_sessions.insertOne({{user_id:'{user_id}',session_token:'{token}',expires_at:new Date(Date.now()+7*24*60*60*1000).toISOString(),created_at:new Date().toISOString()}});
print('ok');
"""
    assert "ok" in _mongosh(script), "mongosh seed failed"
    yield {"user_id": user_id, "session_token": token, "email": email}
    _mongosh(f"use('codevora_db');db.users.deleteMany({{id:'{user_id}'}});db.user_sessions.deleteMany({{session_token:'{token}'}});")


@pytest.fixture(scope="module")
def expired_session():
    ts = int(time.time() * 1000) + 1
    user_id = f"user_test{ts}"
    token = f"test_session_expired_{ts}"
    script = f"""
use('codevora_db');
db.users.insertOne({{id:'{user_id}',user_id:'{user_id}',email:'test.user.{ts}@example.com',name:'TEST_Expired',role:'student',auth_provider:'google',created_at:new Date().toISOString()}});
db.user_sessions.insertOne({{user_id:'{user_id}',session_token:'{token}',expires_at:new Date(Date.now()-3600*1000).toISOString(),created_at:new Date().toISOString()}});
print('ok');
"""
    assert "ok" in _mongosh(script)
    yield token
    _mongosh(f"use('codevora_db');db.users.deleteMany({{id:'{user_id}'}});db.user_sessions.deleteMany({{session_token:'{token}'}});")


class TestSessionTokenAuth:
    def test_me_with_cookie(self, google_session):
        r = requests.get(f"{API}/auth/me", cookies={"session_token": google_session["session_token"]})
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["email"] == google_session["email"]
        assert d["user_id"] == google_session["user_id"]
        assert d["role"] == "student"
        assert "_id" not in d and "password" not in d

    def test_me_with_bearer_session_token(self, google_session):
        r = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {google_session['session_token']}"})
        assert r.status_code == 200, r.text[:300]
        assert r.json()["email"] == google_session["email"]

    def test_me_no_auth(self):
        assert requests.get(f"{API}/auth/me").status_code == 401

    def test_me_invalid_session_token(self):
        r = requests.get(f"{API}/auth/me", cookies={"session_token": "test_session_bogus_xyz"})
        assert r.status_code == 401

    def test_me_expired_session(self, expired_session):
        r = requests.get(f"{API}/auth/me", cookies={"session_token": expired_session})
        assert r.status_code == 401

    def test_session_student_cannot_access_admin(self, google_session):
        r = requests.get(f"{API}/admin/stats", cookies={"session_token": google_session["session_token"]})
        assert r.status_code == 403


class TestGoogleSessionExchange:
    def test_invalid_session_id_returns_401(self):
        r = requests.post(f"{API}/auth/google/session", json={"session_id": "invalid-session-id-xyz"})
        assert r.status_code == 401, r.text[:300]
        assert "detail" in r.json()

    def test_missing_session_id_validation(self):
        r = requests.post(f"{API}/auth/google/session", json={})
        assert r.status_code == 422


class TestLogout:
    def test_logout_deletes_session_and_me_401(self):
        ts = int(time.time() * 1000) + 2
        user_id = f"user_test{ts}"
        token = f"test_session_logout_{ts}"
        script = f"""
use('codevora_db');
db.users.insertOne({{id:'{user_id}',user_id:'{user_id}',email:'test.user.{ts}@example.com',name:'TEST_Logout',role:'student',auth_provider:'google',created_at:new Date().toISOString()}});
db.user_sessions.insertOne({{user_id:'{user_id}',session_token:'{token}',expires_at:new Date(Date.now()+3600*1000).toISOString(),created_at:new Date().toISOString()}});
print('ok');
"""
        assert "ok" in _mongosh(script)
        try:
            s = requests.Session()
            s.cookies.set("session_token", token, domain=BASE_URL.split("//")[1])
            assert s.get(f"{API}/auth/me").status_code == 200
            lo = s.post(f"{API}/auth/logout")
            assert lo.status_code == 200 and lo.json().get("ok") is True
            # session removed from DB
            count = _mongosh(f"use('codevora_db');print(db.user_sessions.countDocuments({{session_token:'{token}'}}));")
            assert count.strip().endswith("0"), f"session not deleted: {count}"
            # explicit cookie retry must now fail
            assert requests.get(f"{API}/auth/me", cookies={"session_token": token}).status_code == 401
        finally:
            _mongosh(f"use('codevora_db');db.users.deleteMany({{id:'{user_id}'}});db.user_sessions.deleteMany({{session_token:'{token}'}});")


class TestJWTRegression:
    def test_admin_login_and_me(self):
        r = requests.post(f"{API}/auth/login", json={"email": "admin@codevora.com", "password": "Admin@Codevora2026"})
        assert r.status_code == 200, r.text[:300]
        token = r.json()["token"]
        assert r.json()["user"]["role"] == "admin"
        me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "admin@codevora.com"
        assert me.json()["role"] == "admin"
        assert requests.get(f"{API}/admin/stats", headers={"Authorization": f"Bearer {token}"}).status_code == 200


class TestOwnerConfig:
    def test_owner_email_configured(self):
        env = dotenv_values("/app/backend/.env")
        assert env.get("OWNER_EMAIL") == "javedjunaid357@gmail.com"
