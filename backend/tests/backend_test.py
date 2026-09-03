"""Codevora backend API regression tests."""
import os
import re
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL missing")
BASE_URL = base_url.rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="session")
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def test_credentials():
    p = Path("/app/memory/test_credentials.md")
    if not p.exists():
        pytest.skip("missing test_credentials.md")
    c = p.read_text(encoding="utf-8")
    e = re.search(r'(?im)^\s*(?:[-*]\s*)?(?:\*\*)?email(?:\*\*)?\s*:\s*`?([^`\s]+)', c)
    pw = re.search(r'(?im)^\s*(?:[-*]\s*)?(?:\*\*)?password(?:\*\*)?\s*:\s*`?([^`\s]+)', c)
    if not e or not pw:
        pytest.skip("no creds parsed")
    return {"email": e.group(1), "password": pw.group(1)}


@pytest.fixture(scope="session")
def admin_token(test_credentials):
    r = requests.post(f"{API}/auth/login", json=test_credentials)
    if r.status_code != 200:
        pytest.fail(f"admin login failed {r.status_code}: {r.text[:300]}")
    t = r.json().get("token")
    assert t
    return t


@pytest.fixture(scope="session")
def admin_client(admin_token):
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json", "Authorization": f"Bearer {admin_token}"})
    return s


# ---------- AUTH ----------
class TestAuth:
    def test_login_success(self, api_client, test_credentials):
        r = api_client.post(f"{API}/auth/login", json=test_credentials)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["token"], str) and len(d["token"]) > 20
        assert d["user"]["email"] == test_credentials["email"]
        assert d["user"]["role"] == "admin"
        assert "password" not in d["user"] and "_id" not in d["user"]

    def test_login_invalid(self, api_client):
        r = api_client.post(f"{API}/auth/login", json={"email": "nope@example.com", "password": "bad"})
        assert r.status_code == 401

    def test_me_requires_token(self, api_client):
        api_client.cookies.clear()
        assert api_client.get(f"{API}/auth/me").status_code == 401

    def test_me_with_token(self, admin_client):
        r = admin_client.get(f"{API}/auth/me")
        assert r.status_code == 200
        assert r.json()["role"] == "admin"

    def test_me_bad_token(self, api_client):
        api_client.cookies.clear()
        r = api_client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})
        assert r.status_code == 401


# ---------- PUBLIC LISTS / DETAILS ----------
@pytest.mark.parametrize("path,min_count", [
    ("internships", 6), ("courses", 4), ("workshops", 2), ("webinars", 2),
    ("bootcamps", 2), ("services", 9), ("technologies", 9), ("blog", 3),
    ("faqs", 6), ("testimonials", 2),
])
def test_public_lists(api_client, path, min_count):
    r = api_client.get(f"{API}/{path}")
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert isinstance(d, list) and len(d) >= min_count
    for item in d:
        assert "_id" not in item


@pytest.mark.parametrize("path", ["internships", "courses", "workshops", "webinars",
                                 "bootcamps", "services", "technologies", "blog"])
def test_public_detail_roundtrip(api_client, path):
    items = api_client.get(f"{API}/{path}").json()
    slug = items[0]["slug"]
    r = api_client.get(f"{API}/{path}/{slug}")
    assert r.status_code == 200
    assert r.json()["slug"] == slug


@pytest.mark.parametrize("path", ["internships", "courses", "workshops", "webinars",
                                 "bootcamps", "services", "technologies", "blog"])
def test_public_detail_404(api_client, path):
    assert api_client.get(f"{API}/{path}/no-such-slug-xyz").status_code == 404


def test_internship_detail_fields(api_client):
    r = api_client.get(f"{API}/internships/ai-machine-learning-internship")
    assert r.status_code == 200
    d = r.json()
    assert d["title"] == "AI & Machine Learning Internship"
    for k in ("objectives", "technologies", "projects"):
        assert isinstance(d[k], list) and len(d[k]) > 0


def test_internship_category_filter(api_client):
    r = api_client.get(f"{API}/internships", params={"category": "Cloud"})
    assert r.status_code == 200
    d = r.json()
    assert len(d) >= 1 and all(x["category"] == "Cloud" for x in d)


def test_service_ai_detail(api_client):
    r = api_client.get(f"{API}/services/ai")
    assert r.status_code == 200
    assert r.json()["title"] == "AI Solutions"


def test_technology_ai_detail(api_client):
    r = api_client.get(f"{API}/technologies/ai")
    assert r.status_code == 200
    assert r.json()["title"] == "Artificial Intelligence"


def test_stats(api_client):
    r = api_client.get(f"{API}/stats")
    assert r.status_code == 200
    d = r.json()
    assert d["internships"] >= 6 and d["services"] >= 9 and d["blog_posts"] >= 3


def test_announcement(api_client):
    r = api_client.get(f"{API}/announcement")
    assert r.status_code == 200
    d = r.json()
    assert d and d.get("message") and d.get("active") is True


def test_search(api_client):
    r = api_client.get(f"{API}/search", params={"q": "AI"})
    assert r.status_code == 200
    d = r.json()
    assert set(["internships", "courses", "workshops", "webinars", "blog", "services"]) <= set(d)
    assert sum(len(v) for v in d.values()) > 0


def test_search_requires_q(api_client):
    assert api_client.get(f"{API}/search").status_code == 422


# ---------- CERTIFICATE VERIFY ----------
class TestVerify:
    def test_valid(self, api_client):
        r = api_client.get(f"{API}/verify/CDVR-2026-DEMO0001")
        assert r.status_code == 200
        d = r.json()
        assert d["certificate_id"] == "CDVR-2026-DEMO0001"
        assert d["student_name"] == "Sample Student"
        assert d["status"] == "issued"

    def test_case_insensitive(self, api_client):
        r = api_client.get(f"{API}/verify/cdvr-2026-demo0001")
        assert r.status_code == 200

    def test_invalid(self, api_client):
        assert api_client.get(f"{API}/verify/CDVR-0000-XXXX").status_code == 404


# ---------- LEAD SUBMISSIONS ----------
class TestLeadSubmissions:
    def test_internship_apply_and_appears_in_admin(self, api_client, admin_client):
        payload = {"name": "TEST_Applicant", "email": "TEST_apply@example.com", "phone": "9999911111",
                   "college": "TEST College", "message": "TEST apply"}
        r = api_client.post(f"{API}/internships/ai-machine-learning-internship/apply", json=payload)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["ok"] is True and isinstance(d["id"], str)
        leads = admin_client.get(f"{API}/admin/leads/applications")
        assert leads.status_code == 200
        match = [x for x in leads.json() if x["id"] == d["id"]]
        assert match, "submitted application not found in admin leads"
        lead = match[0]
        assert lead["type"] == "internship"
        assert lead["program_title"] == "AI & Machine Learning Internship"
        assert lead["status"] == "new"
        # status update
        up = admin_client.patch(f"{API}/admin/leads/applications/{d['id']}", json={"status": "contacted"})
        assert up.status_code == 200
        again = [x for x in admin_client.get(f"{API}/admin/leads/applications").json() if x["id"] == d["id"]][0]
        assert again["status"] == "contacted"
        # cleanup
        assert admin_client.delete(f"{API}/admin/leads/applications/{d['id']}").status_code == 200

    def test_apply_unknown_program_404(self, api_client):
        r = api_client.post(f"{API}/internships/nope-xyz/apply",
                            json={"name": "a", "email": "a@b.com", "phone": "1"})
        assert r.status_code == 404

    def test_apply_invalid_email_422(self, api_client):
        r = api_client.post(f"{API}/internships/ai-machine-learning-internship/apply",
                            json={"name": "a", "email": "not-an-email", "phone": "1"})
        assert r.status_code == 422

    @pytest.mark.parametrize("coll,slug,action,kind", [
        ("courses", "generative-ai-for-developers", "enroll", "course"),
        ("workshops", "building-ai-chatbots-with-llms", "register", "workshop"),
        ("webinars", "the-future-of-ai-careers-in-2026", "register", "webinar"),
        ("bootcamps", "aiml-intensive-bootcamp", "register", "bootcamp"),
    ])
    def test_other_registrations(self, api_client, admin_client, coll, slug, action, kind):
        r = api_client.post(f"{API}/{coll}/{slug}/{action}",
                            json={"name": f"TEST_{kind}", "email": f"TEST_{kind}@example.com", "phone": "9999900000"})
        assert r.status_code == 200, r.text[:300]
        lid = r.json()["id"]
        rows = admin_client.get(f"{API}/admin/leads/applications").json()
        row = [x for x in rows if x["id"] == lid]
        assert row and row[0]["type"] == kind
        admin_client.delete(f"{API}/admin/leads/applications/{lid}")

    @pytest.mark.parametrize("endpoint,lead_type,payload", [
        ("/contact", "contact", {"name": "TEST_C", "email": "TEST_c@example.com", "message": "TEST hello"}),
        ("/project-inquiry", "project", {"name": "TEST_P", "email": "TEST_p@example.com",
                                        "project_type": "AI", "description": "TEST project"}),
        ("/institution-inquiry", "institution", {"institution_name": "TEST_Inst", "contact_person": "TEST_CP",
                                                "email": "TEST_i@example.com", "phone": "9999900001"}),
        ("/corporate-inquiry", "corporate", {"company_name": "TEST_Co", "contact_person": "TEST_CP",
                                            "email": "TEST_co@example.com", "phone": "9999900002"}),
    ])
    def test_inquiry_forms_persist(self, api_client, admin_client, endpoint, lead_type, payload):
        r = api_client.post(f"{API}{endpoint}", json=payload)
        assert r.status_code == 200, r.text[:300]
        lid = r.json()["id"]
        rows = admin_client.get(f"{API}/admin/leads/{lead_type}").json()
        assert any(x["id"] == lid for x in rows)
        assert admin_client.delete(f"{API}/admin/leads/{lead_type}/{lid}").status_code == 200

    def test_contact_missing_required_422(self, api_client):
        assert api_client.post(f"{API}/contact", json={"name": "x"}).status_code == 422


# ---------- ADMIN AUTHZ ----------
@pytest.mark.parametrize("method,path", [
    ("get", "/admin/stats"), ("get", "/admin/resources/internships"),
    ("post", "/admin/resources/internships"), ("get", "/admin/leads/applications"),
    ("get", "/admin/certificates"), ("post", "/admin/certificates"),
    ("get", "/admin/announcement"), ("post", "/admin/announcement"),
])
def test_admin_requires_auth(api_client, method, path):
    r = getattr(api_client, method)(f"{API}{path}", json={})
    assert r.status_code in (401, 403), f"{path} -> {r.status_code}"


def test_admin_stats(admin_client):
    r = admin_client.get(f"{API}/admin/stats")
    assert r.status_code == 200
    d = r.json()
    assert d["content"]["internships"] >= 6
    assert "applications" in d["leads"]
    assert isinstance(d["users"], int)


def test_admin_unknown_resource(admin_client):
    assert admin_client.get(f"{API}/admin/resources/unknownres").status_code == 404


# ---------- ADMIN CRUD ----------
class TestAdminCRUD:
    def test_internship_full_lifecycle(self, admin_client, api_client):
        payload = {"title": "TEST_QA Internship", "category": "QA", "duration": "2 weeks",
                   "mode": "Online", "level": "Beginner", "description": "TEST created by QA",
                   "objectives": ["a", "b"], "technologies": ["Python"], "projects": ["p1"],
                   "published": True}
        c = admin_client.post(f"{API}/admin/resources/internships", json=payload)
        assert c.status_code == 200, c.text[:300]
        created = c.json()
        item_id, slug = created["id"], created["slug"]
        # slugify() now converts underscores to hyphens
        assert slug == "test-qa-internship"
        assert "_id" not in created
        try:
            # appears in admin list
            rows = admin_client.get(f"{API}/admin/resources/internships").json()
            assert any(x["id"] == item_id for x in rows)
            # appears publicly
            pub = api_client.get(f"{API}/internships").json()
            assert any(x["slug"] == slug for x in pub)
            det = api_client.get(f"{API}/internships/{slug}")
            assert det.status_code == 200 and det.json()["title"] == payload["title"]
            # update
            u = admin_client.put(f"{API}/admin/resources/internships/{item_id}",
                                 json={**payload, "title": "TEST_QA Internship Updated"})
            assert u.status_code == 200
            g = admin_client.get(f"{API}/admin/resources/internships/{item_id}")
            assert g.status_code == 200 and g.json()["title"] == "TEST_QA Internship Updated"
            # unpublish hides from public
            admin_client.put(f"{API}/admin/resources/internships/{item_id}",
                             json={**payload, "published": False})
            assert api_client.get(f"{API}/internships/{slug}").status_code == 404
        finally:
            d = admin_client.delete(f"{API}/admin/resources/internships/{item_id}")
            assert d.status_code == 200
            assert admin_client.get(f"{API}/admin/resources/internships/{item_id}").status_code == 404

    def test_update_nonexistent_404(self, admin_client):
        assert admin_client.put(f"{API}/admin/resources/internships/no-id", json={"title": "x"}).status_code == 404

    def test_delete_nonexistent_404(self, admin_client):
        assert admin_client.delete(f"{API}/admin/resources/internships/no-id").status_code == 404

    @pytest.mark.parametrize("resource", ["courses", "workshops", "webinars", "bootcamps",
                                          "services", "technologies", "blog", "faqs", "testimonials"])
    def test_admin_list_all_resources(self, admin_client, resource):
        r = admin_client.get(f"{API}/admin/resources/{resource}")
        assert r.status_code == 200 and isinstance(r.json(), list)


# ---------- CERTIFICATES ----------
class TestCertificates:
    def test_issue_and_verify_then_revoke(self, admin_client, api_client):
        r = admin_client.post(f"{API}/admin/certificates", json={
            "student_name": "TEST_Cert Student", "student_email": "TEST_cert@example.com",
            "program_name": "TEST_QA Program", "program_type": "Internship",
            "duration": "4 weeks", "grade": "A"})
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        cid = d["certificate_id"]
        assert cid.startswith("CDVR-")
        assert d["status"] == "issued" and "_id" not in d
        v = api_client.get(f"{API}/verify/{cid}")
        assert v.status_code == 200
        assert v.json()["student_name"] == "TEST_Cert Student"
        lst = admin_client.get(f"{API}/admin/certificates").json()
        assert any(x["certificate_id"] == cid for x in lst)
        rev = admin_client.delete(f"{API}/admin/certificates/{d['id']}")
        assert rev.status_code == 200
        v2 = api_client.get(f"{API}/verify/{cid}")
        assert v2.status_code == 410

    def test_issue_invalid_email(self, admin_client):
        r = admin_client.post(f"{API}/admin/certificates", json={
            "student_name": "x", "student_email": "bad", "program_name": "y"})
        assert r.status_code == 422

    def test_revoke_unknown(self, admin_client):
        assert admin_client.delete(f"{API}/admin/certificates/no-such-id").status_code == 404


# ---------- ANNOUNCEMENT ----------
class TestAnnouncement:
    def test_update_and_read_public(self, admin_client, api_client):
        original = api_client.get(f"{API}/announcement").json()
        msg = "TEST_QA announcement message"
        r = admin_client.post(f"{API}/admin/announcement", json={"message": msg, "link": "/internships", "active": True})
        assert r.status_code == 200
        pub = api_client.get(f"{API}/announcement").json()
        assert pub["message"] == msg and pub["active"] is True
        # restore
        admin_client.post(f"{API}/admin/announcement", json={
            "message": original.get("message"), "link": original.get("link"), "active": True})
        assert api_client.get(f"{API}/announcement").json()["message"] == original.get("message")


# ---------- STUDENT REGISTER ----------
class TestStudentRegister:
    @pytest.fixture(scope="class", autouse=True)
    def cleanup_registered_students(self):
        yield
        from pymongo import MongoClient
        env = dotenv_values("/app/backend/.env")
        if env.get("MONGO_URL") and env.get("DB_NAME"):
            c = MongoClient(env["MONGO_URL"])
            c[env["DB_NAME"]].users.delete_many({"email": {"$regex": "^test_student_", "$options": "i"}})
            c.close()

    def test_register_and_duplicate(self, api_client):
        import uuid as _u
        email = f"TEST_student_{_u.uuid4().hex[:8]}@example.com"
        r = api_client.post(f"{API}/auth/register", json={"name": "TEST_Student", "email": email, "password": "Pass@1234"})
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["user"]["email"] == email.lower() and d["user"]["role"] == "student"
        assert "password" not in d["user"]
        dup = api_client.post(f"{API}/auth/register", json={"name": "x", "email": email, "password": "Pass@1234"})
        assert dup.status_code == 400
        # student cannot access admin
        s = requests.Session()
        s.headers.update({"Authorization": f"Bearer {d['token']}"})
        assert s.get(f"{API}/admin/stats").status_code == 403
