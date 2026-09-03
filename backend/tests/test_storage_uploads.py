"""Object storage / file upload tests (iteration 5).

Covers: POST /api/uploads, POST /api/admin/uploads, GET /api/files/{path},
GET /api/admin/files, DELETE /api/admin/files/{id} and access control.
"""
import io
import os
import re
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values

frontend_env = dotenv_values("/app/frontend/.env")
base_url = os.environ.get("REACT_APP_BACKEND_URL") or frontend_env.get("REACT_APP_BACKEND_URL")
if not base_url:
    raise RuntimeError("REACT_APP_BACKEND_URL is missing")
BASE_URL = base_url.rstrip("/")
API = f"{BASE_URL}/api"

MIN_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
# 1x1 transparent PNG
MIN_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
    "890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


# ---------------- fixtures ----------------
@pytest.fixture(scope="module")
def admin_creds():
    content = Path("/app/memory/test_credentials.md").read_text(encoding="utf-8")
    email = re.search(r"(?im)^\s*-\s*Email:\s*(\S+)", content)
    pwd = re.search(r"(?im)^\s*-\s*Password:\s*(\S+)", content)
    if not email or not pwd:
        pytest.skip("credentials not found")
    return {"email": email.group(1), "password": pwd.group(1)}


@pytest.fixture(scope="module")
def admin_client(admin_creds):
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json=admin_creds, timeout=30)
    if r.status_code != 200:
        pytest.fail(f"admin login failed {r.status_code}: {r.text[:300]}")
    return s


@pytest.fixture(scope="module")
def student_client():
    """A separate non-admin authenticated user."""
    s = requests.Session()
    email = f"TEST_storage_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "TestUser@2026x"
    r = s.post(f"{API}/auth/register", json={"name": "TEST Storage User", "email": email, "password": pwd}, timeout=30)
    if r.status_code not in (200, 201):
        pytest.fail(f"register failed {r.status_code}: {r.text[:300]}")
    s._email = email
    return s


@pytest.fixture(scope="module")
def created_file_ids():
    return []


@pytest.fixture(scope="module", autouse=True)
def cleanup(admin_client, created_file_ids):
    yield
    for fid in created_file_ids:
        admin_client.delete(f"{API}/admin/files/{fid}", timeout=30)


def _upload(client, filename, data, content_type, endpoint="/uploads"):
    return client.post(
        f"{API}{endpoint}",
        files={"file": (filename, io.BytesIO(data), content_type)},
        timeout=120,
    )


# ---------------- POST /api/uploads validation ----------------
class TestPublicUpload:
    def test_anonymous_pdf_upload(self, created_file_ids):
        r = _upload(requests, "TEST_resume.pdf", MIN_PDF, "application/pdf")
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["path"], str) and d["path"].startswith("codevora/uploads/anonymous/")
        assert d["path"].endswith(".pdf")
        assert d["url"] == f"/api/files/{d['path']}"
        assert d["size"] == len(MIN_PDF)
        assert d["original_filename"] == "TEST_resume.pdf"
        assert isinstance(d["id"], str)
        created_file_ids.append(d["id"])

    @pytest.mark.parametrize("name,ctype", [
        ("evil.sh", "application/x-sh"),
        ("evil.exe", "application/octet-stream"),
        ("logo.svg", "image/svg+xml"),
        ("noext", "application/pdf"),
    ])
    def test_disallowed_extensions(self, name, ctype):
        r = _upload(requests, name, b"harmless", ctype)
        assert r.status_code == 400, f"{name} -> {r.status_code} {r.text[:200]}"
        assert "not allowed" in r.json()["detail"].lower()

    def test_mime_extension_mismatch(self):
        r = _upload(requests, "TEST_fake.pdf", MIN_PDF, "text/html")
        assert r.status_code == 400
        assert "content type" in r.json()["detail"].lower()

    def test_oversized_file_rejected(self):
        big = MIN_PDF + b"0" * (5 * 1024 * 1024 + 10)
        r = _upload(requests, "TEST_big.pdf", big, "application/pdf")
        assert r.status_code == 400, r.text
        assert "too large" in r.json()["detail"].lower()

    def test_empty_file_rejected(self):
        r = _upload(requests, "TEST_empty.pdf", b"", "application/pdf")
        assert r.status_code == 400
        assert "empty" in r.json()["detail"].lower()

    def test_missing_file_field(self):
        r = requests.post(f"{API}/uploads", timeout=30)
        assert r.status_code == 422


# ---------------- access control on GET /api/files ----------------
class TestFileAccessControl:
    def test_private_file_access_matrix(self, student_client, admin_client, created_file_ids):
        # student uploads a private file
        r = _upload(student_client, "TEST_private.pdf", MIN_PDF, "application/pdf")
        assert r.status_code == 200, r.text
        path = r.json()["path"]
        created_file_ids.append(r.json()["id"])

        # anonymous -> 401
        anon = requests.get(f"{API}/files/{path}", timeout=60)
        assert anon.status_code == 401, anon.status_code

        # owner -> 200
        own = student_client.get(f"{API}/files/{path}", timeout=60)
        assert own.status_code == 200, own.text[:200]
        assert own.headers["Content-Type"].startswith("application/pdf")
        assert own.content == MIN_PDF

        # admin -> 200
        adm = admin_client.get(f"{API}/files/{path}", timeout=60)
        assert adm.status_code == 200
        assert adm.content == MIN_PDF

    def test_other_non_admin_user_forbidden(self, student_client, created_file_ids):
        r = _upload(student_client, "TEST_owned.pdf", MIN_PDF, "application/pdf")
        assert r.status_code == 200
        path = r.json()["path"]
        created_file_ids.append(r.json()["id"])

        other = requests.Session()
        email = f"TEST_other_{uuid.uuid4().hex[:8]}@example.com"
        reg = other.post(f"{API}/auth/register", json={"name": "TEST Other", "email": email,
                                                      "password": "TestUser@2026x"}, timeout=30)
        assert reg.status_code in (200, 201), reg.text[:200]
        resp = other.get(f"{API}/files/{path}", timeout=60)
        assert resp.status_code == 403, f"expected 403 got {resp.status_code}"

    def test_bearer_token_auth_works(self, admin_creds, created_file_ids):
        s = requests.Session()
        login = s.post(f"{API}/auth/login", json=admin_creds, timeout=30)
        token = login.json().get("access_token") or login.json().get("token")
        assert token, login.text[:300]
        up = _upload(requests, "TEST_bearer.pdf", MIN_PDF, "application/pdf")
        path = up.json()["path"]
        created_file_ids.append(up.json()["id"])
        r = requests.get(f"{API}/files/{path}", headers={"Authorization": f"Bearer {token}"}, timeout=60)
        assert r.status_code == 200, r.text[:200]

    def test_nonexistent_path_404(self):
        r = requests.get(f"{API}/files/codevora/uploads/anonymous/{uuid.uuid4()}.pdf", timeout=30)
        assert r.status_code == 404


# ---------------- admin uploads ----------------
class TestAdminUpload:
    def test_admin_upload_requires_admin(self, student_client):
        r = _upload(requests, "TEST_a.png", MIN_PNG, "image/png", endpoint="/admin/uploads")
        assert r.status_code in (401, 403), r.status_code
        r2 = _upload(student_client, "TEST_a.png", MIN_PNG, "image/png", endpoint="/admin/uploads")
        assert r2.status_code == 403, r2.status_code

    def test_admin_png_upload_public_and_anonymous_download(self, admin_client, created_file_ids):
        r = _upload(admin_client, "TEST_cover.png", MIN_PNG, "image/png", endpoint="/admin/uploads")
        assert r.status_code == 200, r.text
        d = r.json()
        created_file_ids.append(d["id"])
        anon = requests.get(f"{API}/files/{d['path']}", timeout=60)
        assert anon.status_code == 200, anon.text[:200]
        assert anon.headers["Content-Type"].startswith("image/png")
        assert anon.content == MIN_PNG

    def test_admin_upload_rejects_documents(self, admin_client):
        r = _upload(admin_client, "TEST_doc.pdf", MIN_PDF, "application/pdf", endpoint="/admin/uploads")
        assert r.status_code == 400, r.status_code
        assert "not allowed" in r.json()["detail"].lower()


# ---------------- admin listing + soft delete ----------------
class TestAdminFilesListAndDelete:
    def test_list_requires_admin(self, student_client):
        assert requests.get(f"{API}/admin/files", timeout=30).status_code in (401, 403)
        assert student_client.get(f"{API}/admin/files", timeout=30).status_code == 403

    def test_list_contains_uploaded_file_and_no_object_id(self, admin_client, created_file_ids):
        up = _upload(admin_client, "TEST_listed.png", MIN_PNG, "image/png", endpoint="/admin/uploads")
        assert up.status_code == 200
        fid = up.json()["id"]
        created_file_ids.append(fid)
        r = admin_client.get(f"{API}/admin/files", timeout=30)
        assert r.status_code == 200
        items = r.json()
        assert isinstance(items, list)
        assert all("_id" not in it for it in items)
        match = [it for it in items if it["id"] == fid]
        assert match, "uploaded file not present in admin list"
        rec = match[0]
        assert rec["visibility"] == "public"
        assert rec["is_deleted"] is False
        assert rec["original_filename"] == "TEST_listed.png"

    def test_soft_delete_then_download_404(self, admin_client):
        up = _upload(admin_client, "TEST_delete_me.png", MIN_PNG, "image/png", endpoint="/admin/uploads")
        assert up.status_code == 200
        fid, path = up.json()["id"], up.json()["path"]
        assert requests.get(f"{API}/files/{path}", timeout=60).status_code == 200

        d = admin_client.delete(f"{API}/admin/files/{fid}", timeout=30)
        assert d.status_code == 200 and d.json().get("ok") is True

        assert requests.get(f"{API}/files/{path}", timeout=60).status_code == 404
        listed = admin_client.get(f"{API}/admin/files", timeout=30).json()
        assert fid not in [i["id"] for i in listed]

    def test_delete_unknown_id_404(self, admin_client):
        r = admin_client.delete(f"{API}/admin/files/{uuid.uuid4()}", timeout=30)
        assert r.status_code == 404

    def test_delete_requires_admin(self, student_client):
        r = student_client.delete(f"{API}/admin/files/{uuid.uuid4()}", timeout=30)
        assert r.status_code == 403


# ---------------- attachment end-to-end via lead APIs ----------------
class TestAttachmentInLeads:
    def test_internship_apply_with_attachment(self, admin_client, created_file_ids):
        interns = requests.get(f"{API}/internships", timeout=30).json()
        assert interns, "no internships seeded"
        slug = interns[0]["slug"]
        up = _upload(requests, "TEST_apply_resume.pdf", MIN_PDF, "application/pdf")
        assert up.status_code == 200
        path = up.json()["path"]
        created_file_ids.append(up.json()["id"])

        r = requests.post(f"{API}/internships/{slug}/apply", json={
            "name": "TEST Applicant", "email": "TEST_applicant@example.com",
            "phone": "9999999999", "attachment": path,
        }, timeout=30)
        assert r.status_code == 200, r.text
        app_id = r.json()["id"]

        leads = admin_client.get(f"{API}/admin/leads/applications", timeout=30)
        assert leads.status_code == 200, leads.text[:200]
        rows = leads.json()
        rows = rows.get("items", rows) if isinstance(rows, dict) else rows
        row = next((x for x in rows if x["id"] == app_id), None)
        assert row is not None, "application not visible in admin leads"
        assert row["attachment"] == path

    def test_project_inquiry_with_attachment(self, admin_client, created_file_ids):
        up = _upload(requests, "TEST_brief.pdf", MIN_PDF, "application/pdf")
        path = up.json()["path"]
        created_file_ids.append(up.json()["id"])
        r = requests.post(f"{API}/project-inquiry", json={
            "name": "TEST Client", "email": "TEST_client@example.com", "phone": "9888877777",
            "project_type": "Web App", "budget_range": "50k", "timeline": "1 month",
            "description": "TEST inquiry", "attachment": path,
        }, timeout=30)
        assert r.status_code == 200, r.text
        inq_id = r.json()["id"]
        leads = admin_client.get(f"{API}/admin/leads/project", timeout=30)
        assert leads.status_code == 200, leads.text[:200]
        rows = leads.json()
        rows = rows.get("items", rows) if isinstance(rows, dict) else rows
        row = next((x for x in rows if x["id"] == inq_id), None)
        assert row is not None
        assert row["attachment"] == path
