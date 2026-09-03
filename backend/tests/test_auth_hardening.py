"""Iteration 4 focused retest: register min password length, lockout window reset,
X-Forwarded-For based lockout identifier, TTL indexes."""
import os
import time

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

frontend_env = dotenv_values("/app/frontend/.env")
backend_env = dotenv_values("/app/backend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")
LOCAL_URL = "http://localhost:8001"  # deterministic client IP for lockout tests

MONGO_URL = backend_env.get("MONGO_URL") or os.environ.get("MONGO_URL")
DB_NAME = backend_env.get("DB_NAME") or os.environ.get("DB_NAME")


@pytest.fixture(scope="module")
def mongo():
    client = MongoClient(MONGO_URL)
    yield client[DB_NAME]
    client.close()


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---------- TTL indexes ----------
class TestTTLIndexes:
    def test_login_attempts_ttl_index(self, mongo):
        idx = mongo.login_attempts.index_information()
        ttl = [v for v in idx.values() if v.get("key") == [("ttl_at", 1)]]
        assert ttl, f"no ttl_at index: {idx}"
        assert ttl[0].get("expireAfterSeconds") == 0

    def test_reset_tokens_ttl_index(self, mongo):
        idx = mongo.password_reset_tokens.index_information()
        ttl = [v for v in idx.values() if v.get("key") == [("created_dt", 1)]]
        assert ttl, f"no created_dt index: {idx}"
        assert ttl[0].get("expireAfterSeconds") == 7200


# ---------- register password policy ----------
class TestRegisterPasswordPolicy:
    emails = []

    @classmethod
    def teardown_class(cls):
        client = MongoClient(MONGO_URL)
        try:
            for e in cls.emails:
                client[DB_NAME].users.delete_many({"email": e})
        finally:
            client.close()

    def test_short_password_422(self, api):
        email = f"test_hard_{int(time.time())}@example.com"
        TestRegisterPasswordPolicy.emails.append(email)
        r = api.post(f"{BASE_URL}/api/auth/register", json={
            "name": "TEST_Short", "email": email, "password": "123"})
        assert r.status_code == 422, r.text
        body = r.json()
        assert "detail" in body
        # ensure no user was created
        client = MongoClient(MONGO_URL)
        assert client[DB_NAME].users.find_one({"email": email}) is None
        client.close()

    def test_seven_char_password_422(self, api):
        email = f"test_hard7_{int(time.time())}@example.com"
        TestRegisterPasswordPolicy.emails.append(email)
        r = api.post(f"{BASE_URL}/api/auth/register", json={
            "name": "TEST_Seven", "email": email, "password": "1234567"})
        assert r.status_code == 422, r.text

    def test_eight_char_password_ok(self, api):
        email = f"test_hard8_{int(time.time())}@example.com"
        TestRegisterPasswordPolicy.emails.append(email)
        r = api.post(f"{BASE_URL}/api/auth/register", json={
            "name": "TEST_Eight", "email": email, "password": "Abcd1234"})
        assert r.status_code == 200, r.text
        assert r.json()["user"]["email"] == email


# ---------- lockout window reset ----------
class TestLockoutWindowReset:
    EMAIL = "test_lockreset@example.com"

    @classmethod
    def teardown_class(cls):
        client = MongoClient(MONGO_URL)
        try:
            client[DB_NAME].login_attempts.delete_many({"identifier": {"$regex": "test_lockreset|test_xff"}})
        finally:
            client.close()

    def test_lock_then_window_elapsed_resets_count(self, api, mongo):
        mongo.login_attempts.delete_many({"identifier": {"$regex": self.EMAIL}})
        codes = []
        for _ in range(6):
            r = api.post(f"{LOCAL_URL}/api/auth/login",
                         json={"email": self.EMAIL, "password": "wrongpass"})
            codes.append(r.status_code)
        assert codes[:5] == [401] * 5, codes
        assert codes[5] == 429, codes

        doc = mongo.login_attempts.find_one({"identifier": {"$regex": self.EMAIL}})
        assert doc is not None
        assert doc["count"] == 5
        assert "ttl_at" in doc

        # simulate elapsed lockout window
        from datetime import datetime, timedelta, timezone
        past = datetime.now(timezone.utc) - timedelta(minutes=1)
        mongo.login_attempts.update_one(
            {"identifier": doc["identifier"]},
            {"$set": {"locked_until": past.isoformat()}})

        # next failure should start a FRESH window (count back to 1), not instant re-lock
        r = api.post(f"{LOCAL_URL}/api/auth/login",
                     json={"email": self.EMAIL, "password": "wrongpass"})
        assert r.status_code == 401, f"expected fresh window 401, got {r.status_code}"
        doc2 = mongo.login_attempts.find_one({"identifier": {"$regex": self.EMAIL}})
        assert doc2["count"] == 1, f"counter not reset after window: {doc2}"

        # and a further attempt is still 401 (not 429)
        r = api.post(f"{LOCAL_URL}/api/auth/login",
                     json={"email": self.EMAIL, "password": "wrongpass"})
        assert r.status_code == 401
        doc3 = mongo.login_attempts.find_one({"identifier": {"$regex": self.EMAIL}})
        assert doc3["count"] == 2


# ---------- X-Forwarded-For identifier ----------
class TestForwardedForIdentifier:
    EMAIL = "test_xff@example.com"

    @classmethod
    def teardown_class(cls):
        client = MongoClient(MONGO_URL)
        try:
            client[DB_NAME].login_attempts.delete_many({"identifier": {"$regex": "test_xff"}})
        finally:
            client.close()

    def test_distinct_xff_creates_distinct_identifiers(self, api, mongo):
        mongo.login_attempts.delete_many({"identifier": {"$regex": self.EMAIL}})
        for ip in ("203.0.113.10", "203.0.113.20, 10.0.0.1"):
            r = requests.post(f"{LOCAL_URL}/api/auth/login",
                              json={"email": self.EMAIL, "password": "wrongpass"},
                              headers={"X-Forwarded-For": ip})
            assert r.status_code == 401
        docs = list(mongo.login_attempts.find({"identifier": {"$regex": self.EMAIL}}, {"_id": 0}))
        ids = sorted(d["identifier"] for d in docs)
        assert ids == [f"203.0.113.10:{self.EMAIL}", f"203.0.113.20:{self.EMAIL}"], ids
        assert all(d["count"] == 1 for d in docs), docs

    def test_one_ip_lockout_does_not_affect_other_ip(self, api, mongo):
        mongo.login_attempts.delete_many({"identifier": {"$regex": self.EMAIL}})
        for _ in range(6):
            r = requests.post(f"{LOCAL_URL}/api/auth/login",
                              json={"email": self.EMAIL, "password": "wrongpass"},
                              headers={"X-Forwarded-For": "198.51.100.5"})
        assert r.status_code == 429
        r2 = requests.post(f"{LOCAL_URL}/api/auth/login",
                           json={"email": self.EMAIL, "password": "wrongpass"},
                           headers={"X-Forwarded-For": "198.51.100.99"})
        assert r2.status_code == 401, f"other IP unexpectedly locked: {r2.status_code}"


# ---------- owner login still works ----------
class TestOwnerRegression:
    def test_owner_login_and_refresh(self):
        s = requests.Session()
        r = s.post(f"{BASE_URL}/api/auth/login", json={
            "email": "javedjunaid357@gmail.com", "password": "Admin@Codevora2026"})
        assert r.status_code == 200, r.text
        assert r.json()["user"]["role"] == "admin"
        assert "access_token" in s.cookies and "refresh_token" in s.cookies
        me = s.get(f"{BASE_URL}/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "javedjunaid357@gmail.com"
        rf = s.post(f"{BASE_URL}/api/auth/refresh")
        assert rf.status_code == 200, rf.text
        assert rf.json()["token"]
