"""Utility: delete QA/TEST_ prefixed leads created during UI testing."""
import os
import requests
from dotenv import dotenv_values

BASE = (os.environ.get("REACT_APP_BACKEND_URL")
        or dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]).rstrip("/")
API = f"{BASE}/api"

tok = requests.post(f"{API}/auth/login", json={
    "email": "admin@codevora.com", "password": "Admin@Codevora2026"}).json()["token"]
H = {"Authorization": f"Bearer {tok}"}

MARKERS = ("TEST_", "QA ")

for lead_type in ["applications", "contact", "project", "institution", "corporate"]:
    rows = requests.get(f"{API}/admin/leads/{lead_type}", headers=H).json()
    for r in rows:
        blob = " ".join(str(r.get(k, "")) for k in
                        ("name", "email", "company_name", "institution_name", "contact_person"))
        if any(m in blob for m in MARKERS):
            d = requests.delete(f"{API}/admin/leads/{lead_type}/{r['id']}", headers=H)
            print(lead_type, r["id"], d.status_code)
print("done")
