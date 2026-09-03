from fastapi import FastAPI, APIRouter, HTTPException, Depends, Query, Request, Response, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.concurrency import run_in_threadpool
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os, re, logging, uuid, jwt, bcrypt, requests, secrets, json
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import List, Optional, Any, Dict
from datetime import datetime, timezone, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

client = AsyncIOMotorClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]

JWT_SECRET = os.environ.get('JWT_SECRET', 'codevora-dev-secret-change-me')
JWT_ALGO = 'HS256'
JWT_EXPIRY_HOURS = 24 * 7

RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '')
RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '')
RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '')
rzp_client = None
if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
    import razorpay
    rzp_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

app = FastAPI(title="Codevora API")
api_router = APIRouter(prefix="/api")
bearer_scheme = HTTPBearer(auto_error=False)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# ---------------- helpers ----------------
def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()

def slugify(text: str) -> str:
    text = (text or '').lower().strip()
    text = re.sub(r'[^a-z0-9\s_-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text.strip('-') or str(uuid.uuid4())[:8]

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False

def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {'sub': user_id, 'email': email, 'role': role, 'type': 'access',
               'exp': datetime.now(timezone.utc) + timedelta(minutes=15)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)

def create_refresh_token(user_id: str) -> str:
    payload = {'sub': user_id, 'type': 'refresh',
               'exp': datetime.now(timezone.utc) + timedelta(days=7)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)

def set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    response.set_cookie("access_token", access_token, httponly=True, secure=True, samesite="none", max_age=900, path="/")
    response.set_cookie("refresh_token", refresh_token, httponly=True, secure=True, samesite="none", max_age=604800, path="/")
    response.set_cookie("has_session", "1", httponly=False, secure=True, samesite="none", max_age=604800, path="/")

async def _user_from_session_token(token: str):
    session = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not session:
        return None
    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        return None
    return await db.users.find_one(
        {"$or": [{"user_id": session["user_id"]}, {"id": session["user_id"]}]},
        {"_id": 0, "password": 0},
    )

async def _user_from_jwt(token: str):
    payload = None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.PyJWTError:
        return None
    if payload.get('type') not in (None, 'access'):
        return None
    return await db.users.find_one({"id": payload['sub']}, {"_id": 0, "password": 0})

async def get_current_user(request: Request):
    token = request.cookies.get("session_token")
    if token:
        user = await _user_from_session_token(token)
        if user:
            return user
    access = request.cookies.get("access_token")
    if access:
        user = await _user_from_jwt(access)
        if user:
            return user
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        tok = auth[7:]
        user = await _user_from_session_token(tok)
        if user:
            return user
        user = await _user_from_jwt(tok)
        if user:
            return user
    raise HTTPException(status_code=401, detail="Not authenticated")

async def require_admin(user=Depends(get_current_user)):
    if user.get('role') != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

def clean(d):
    if d is None: return None
    d.pop('_id', None); d.pop('password', None)
    return d


# ---------------- OBJECT STORAGE (Emergent objstore) ----------------
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
APP_NAME = "codevora"
storage_key = None

def init_storage(force: bool = False):
    global storage_key
    if storage_key and not force:
        return storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key

def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                        headers={"X-Storage-Key": key, "Content-Type": content_type},
                        data=data, timeout=120)
    if resp.status_code == 404:
        key = init_storage(force=True)
        resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                            headers={"X-Storage-Key": key, "Content-Type": content_type},
                            data=data, timeout=120)
    resp.raise_for_status()
    return resp.json()

def get_object(path: str):
    key = init_storage()
    resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    if resp.status_code == 404:
        key = init_storage(force=True)
        resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


# ---------------- models ----------------
class Login(BaseModel):
    email: EmailStr
    password: str

class RegisterStudent(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    phone: Optional[str] = None
    college: Optional[str] = None

class ApplicationCreate(BaseModel):
    name: str
    email: EmailStr
    phone: str
    college: Optional[str] = None
    course: Optional[str] = None
    branch: Optional[str] = None
    graduation_year: Optional[str] = None
    github: Optional[str] = None
    linkedin: Optional[str] = None
    message: Optional[str] = None
    attachment: Optional[str] = None
    payment_id: Optional[str] = None

class ContactCreate(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    subject: Optional[str] = None
    message: str

class ProjectInquiryCreate(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    company: Optional[str] = None
    project_type: str
    budget_range: Optional[str] = None
    timeline: Optional[str] = None
    description: str
    attachment: Optional[str] = None

class InstitutionInquiryCreate(BaseModel):
    institution_name: str
    contact_person: str
    designation: Optional[str] = None
    email: EmailStr
    phone: str
    institution_type: Optional[str] = None
    students_count: Optional[str] = None
    program_required: Optional[str] = None
    preferred_date: Optional[str] = None
    message: Optional[str] = None

class CorporateInquiryCreate(BaseModel):
    company_name: str
    contact_person: str
    email: EmailStr
    phone: str
    company_size: Optional[str] = None
    training_type: Optional[str] = None
    participants: Optional[str] = None
    message: Optional[str] = None

class ResourcePayload(BaseModel):
    model_config = ConfigDict(extra="allow")

class LeadStatusUpdate(BaseModel):
    status: str

class CertificateIssue(BaseModel):
    student_name: str
    student_email: EmailStr
    program_name: str
    program_type: str = "Internship"
    duration: Optional[str] = None
    grade: Optional[str] = None

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(min_length=8)

class PaymentOrderRequest(BaseModel):
    program_type: str
    slug: str
    name: str
    email: EmailStr
    phone: str

class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

class AnnouncementUpdate(BaseModel):
    message: str
    link: Optional[str] = None
    active: bool = True


# ---------------- AUTH ----------------
@api_router.post("/auth/register")
async def register(data: RegisterStudent, response: Response):
    email = data.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = {"id": str(uuid.uuid4()), "name": data.name, "email": email,
            "password": hash_password(data.password), "phone": data.phone,
            "college": data.college, "role": "student", "auth_provider": "email", "created_at": now_utc()}
    await db.users.insert_one(user)
    access = create_access_token(user['id'], email, 'student')
    refresh = create_refresh_token(user['id'])
    set_auth_cookies(response, access, refresh)
    return {"token": access, "user": clean(dict(user))}

def _parse_dt(value):
    if not value:
        return None
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

def _client_ip(request: Request) -> str:
    return (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown"))

async def _check_login_lockout(identifier: str):
    attempt = await db.login_attempts.find_one({"identifier": identifier}, {"_id": 0})
    if not attempt:
        return
    lu = _parse_dt(attempt.get("locked_until"))
    if attempt.get("count", 0) >= 5 and lu and lu > datetime.now(timezone.utc):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 15 minutes.")
    if lu and lu <= datetime.now(timezone.utc):
        await db.login_attempts.delete_one({"identifier": identifier})

async def _record_failed_attempt(identifier: str):
    lock_until = datetime.now(timezone.utc) + timedelta(minutes=15)
    await db.login_attempts.update_one(
        {"identifier": identifier},
        {"$inc": {"count": 1},
         "$set": {"locked_until": lock_until.isoformat(), "ttl_at": lock_until, "updated_at": now_utc()}},
        upsert=True)

@api_router.post("/auth/login")
async def login(data: Login, request: Request, response: Response):
    email = data.email.lower()
    identifier = f"{_client_ip(request)}:{email}"
    await _check_login_lockout(identifier)
    user = await db.users.find_one({"email": email})
    if not user or not user.get('password') or not verify_password(data.password, user.get('password', '')):
        await _record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    await db.login_attempts.delete_one({"identifier": identifier})
    role = user.get('role', 'student')
    access = create_access_token(user['id'], email, role)
    refresh = create_refresh_token(user['id'])
    set_auth_cookies(response, access, refresh)
    return {"token": access, "user": clean(dict(user))}

@api_router.get("/auth/me")
async def me(user=Depends(get_current_user)):
    return user

class GoogleSessionRequest(BaseModel):
    session_id: str

@api_router.post("/auth/google/session")
async def google_session(data: GoogleSessionRequest, response: Response):
    def _fetch():
        return requests.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": data.session_id}, timeout=10)
    resp = await run_in_threadpool(_fetch)
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired session_id")
    g = resp.json()
    email = g.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="No email in Google session")
    owner_email = os.environ.get("OWNER_EMAIL", "")
    user = await db.users.find_one({"email": email})
    if user:
        user_id = user.get("user_id") or user.get("id")
        updates = {"name": g.get("name", user.get("name")), "picture": g.get("picture", "")}
        if owner_email and email == owner_email and user.get("role") != "admin":
            updates["role"] = "admin"
        await db.users.update_one({"email": email}, {"$set": updates})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "id": user_id, "user_id": user_id, "email": email,
            "name": g.get("name", ""), "picture": g.get("picture", ""),
            "role": "admin" if owner_email and email == owner_email else "student",
            "auth_provider": "google", "created_at": now_utc(),
        })
    session_token = g["session_token"]
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    await db.user_sessions.update_one(
        {"session_token": session_token},
        {"$set": {"user_id": user_id, "session_token": session_token,
                  "expires_at": expires, "created_at": now_utc()}},
        upsert=True)
    response.set_cookie("session_token", session_token, path="/", secure=True,
                        samesite="none", httponly=True, max_age=7 * 24 * 3600)
    response.set_cookie("has_session", "1", path="/", secure=True,
                        samesite="none", httponly=False, max_age=7 * 24 * 3600)
    return await db.users.find_one(
        {"$or": [{"user_id": user_id}, {"id": user_id}]}, {"_id": 0, "password": 0})

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get("session_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("session_token", path="/", secure=True, samesite="none", httponly=True)
    response.delete_cookie("access_token", path="/", secure=True, samesite="none", httponly=True)
    response.delete_cookie("refresh_token", path="/", secure=True, samesite="none", httponly=True)
    response.delete_cookie("has_session", path="/", secure=True, samesite="none", httponly=False)
    return {"ok": True}

@api_router.post("/auth/refresh")
async def refresh_access_token(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
    user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    access = create_access_token(user["id"], user["email"], user.get("role", "student"))
    response.set_cookie("access_token", access, httponly=True, secure=True, samesite="none", max_age=900, path="/")
    response.set_cookie("has_session", "1", httponly=False, secure=True, samesite="none", max_age=604800, path="/")
    return {"token": access}

@api_router.post("/auth/forgot-password")
async def forgot_password(data: ForgotPasswordRequest):
    email = data.email.lower()
    user = await db.users.find_one({"email": email})
    if user:
        token = secrets.token_urlsafe(32)
        await db.password_reset_tokens.insert_one({
            "token": token, "user_id": user["id"], "email": email,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "created_dt": datetime.now(timezone.utc),
            "used": False, "created_at": now_utc(),
        })
        # EMAIL INTEGRATION POINT: send this link via an email provider (e.g. Resend) once configured
        logger.info(f"PASSWORD RESET LINK for {email}: /reset-password?token={token}")
    return {"ok": True, "message": "If the email exists, a reset link has been sent."}

@api_router.post("/auth/reset-password")
async def reset_password(data: ResetPasswordRequest):
    doc = await db.password_reset_tokens.find_one({"token": data.token, "used": False}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=400, detail="Invalid or already-used reset token")
    exp = datetime.fromisoformat(doc["expires_at"]) if isinstance(doc["expires_at"], str) else doc["expires_at"]
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token expired")
    await db.users.update_one({"id": doc["user_id"]}, {"$set": {"password": hash_password(data.password)}})
    await db.password_reset_tokens.update_one({"token": data.token}, {"$set": {"used": True}})
    return {"ok": True, "message": "Password updated. You can now sign in."}


# ---------------- PUBLIC LISTS/DETAILS ----------------
async def _list_pub(coll, filters=None, sort_key="created_at"):
    q = {"published": True}
    if filters: q.update(filters)
    direction = 1 if sort_key == "order" else -1
    return await db[coll].find(q, {"_id": 0}).sort(sort_key, direction).to_list(500)

async def _detail_pub(coll, slug):
    doc = await db[coll].find_one({"slug": slug, "published": True}, {"_id": 0})
    if not doc: raise HTTPException(status_code=404, detail="Not found")
    return doc

@api_router.get("/internships")
async def li_internships(category: Optional[str] = None):
    return await _list_pub("internships", {"category": category} if category else None)

@api_router.get("/internships/{slug}")
async def d_internship(slug: str): return await _detail_pub("internships", slug)

@api_router.get("/courses")
async def li_courses(category: Optional[str] = None, level: Optional[str] = None):
    f = {}
    if category: f["category"] = category
    if level: f["level"] = level
    return await _list_pub("courses", f or None)

@api_router.get("/courses/{slug}")
async def d_course(slug: str): return await _detail_pub("courses", slug)

@api_router.get("/workshops")
async def li_workshops(): return await _list_pub("workshops")

@api_router.get("/workshops/{slug}")
async def d_workshop(slug: str): return await _detail_pub("workshops", slug)

@api_router.get("/webinars")
async def li_webinars(): return await _list_pub("webinars")

@api_router.get("/webinars/{slug}")
async def d_webinar(slug: str): return await _detail_pub("webinars", slug)

@api_router.get("/bootcamps")
async def li_bootcamps(): return await _list_pub("bootcamps")

@api_router.get("/bootcamps/{slug}")
async def d_bootcamp(slug: str): return await _detail_pub("bootcamps", slug)

@api_router.get("/services")
async def li_services(): return await _list_pub("services", sort_key="order")

@api_router.get("/services/{slug}")
async def d_service(slug: str): return await _detail_pub("services", slug)

@api_router.get("/technologies")
async def li_tech():
    return await db.technologies.find({}, {"_id": 0}).sort("order", 1).to_list(200)

@api_router.get("/technologies/{slug}")
async def d_tech(slug: str):
    doc = await db.technologies.find_one({"slug": slug}, {"_id": 0})
    if not doc: raise HTTPException(status_code=404, detail="Not found")
    return doc

@api_router.get("/blog")
async def li_blog(category: Optional[str] = None):
    return await _list_pub("blog_posts", {"category": category} if category else None)

@api_router.get("/blog/{slug}")
async def d_blog(slug: str): return await _detail_pub("blog_posts", slug)

@api_router.get("/faqs")
async def li_faqs(category: Optional[str] = None):
    q = {"category": category} if category else {}
    return await db.faqs.find(q, {"_id": 0}).sort("order", 1).to_list(500)

@api_router.get("/testimonials")
async def li_test():
    return await db.testimonials.find({"approved": True}, {"_id": 0}).to_list(200)

@api_router.get("/announcement")
async def get_announcement():
    doc = await db.announcements.find_one({"active": True}, {"_id": 0}, sort=[("created_at", -1)])
    return doc

@api_router.get("/stats")
async def public_stats():
    return {
        "internships": await db.internships.count_documents({"published": True}),
        "courses": await db.courses.count_documents({"published": True}),
        "workshops": await db.workshops.count_documents({"published": True}),
        "webinars": await db.webinars.count_documents({"published": True}),
        "blog_posts": await db.blog_posts.count_documents({"published": True}),
        "services": await db.services.count_documents({"published": True}),
    }

@api_router.get("/search")
async def search(q: str = Query(..., min_length=1)):
    rx = {"$regex": q, "$options": "i"}
    results = {}
    for label, coll in [("internships","internships"),("courses","courses"),("workshops","workshops"),
                        ("webinars","webinars"),("blog","blog_posts"),("services","services")]:
        docs = await db[coll].find(
            {"published": True, "$or": [{"title": rx}, {"description": rx}, {"category": rx}]},
            {"_id": 0, "slug": 1, "title": 1, "category": 1, "description": 1}
        ).limit(10).to_list(10)
        results[label] = docs
    return results

@api_router.get("/verify/{cert_id}")
async def verify_certificate(cert_id: str):
    doc = await db.certificates.find_one({"certificate_id": cert_id.upper()}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Certificate not found")
    if doc.get("status") == "revoked":
        raise HTTPException(status_code=410, detail="This certificate has been revoked and is no longer valid.")
    return doc


# ---------------- FILE UPLOADS ----------------
ALLOWED_DOC_TYPES = {
    "pdf": "application/pdf", "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
}
ALLOWED_IMAGE_TYPES = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "webp": "image/webp", "gif": "image/gif",
}
GENERIC_MIMES = {"application/octet-stream", "binary/octet-stream"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

UPLOAD_RATE_LIMIT = 100  # successful uploads per hour per IP

async def _check_upload_quota(ip: str):
    # Only successful uploads consume quota (files rows are written after a successful put)
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    count = await db.files.count_documents({"ip": ip, "created_at": {"$gte": since}})
    if count >= UPLOAD_RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many uploads. Try again later.")

def _validate_upload_meta(filename: str, content_type: str, allowed: dict):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"File type '.{ext}' is not allowed")
    ct = content_type or allowed[ext]
    if ct in GENERIC_MIMES:
        ct = allowed[ext]
    if ct != allowed[ext]:
        raise HTTPException(status_code=400, detail="File content type does not match its extension")
    return ext, ct

async def _put_object_or_502(path: str, data: bytes, content_type: str) -> dict:
    try:
        return await run_in_threadpool(put_object, path, data, content_type)
    except Exception as e:
        logger.error(f"Storage upload failed: {e}")
        raise HTTPException(status_code=502, detail="Storage upload failed")

async def _store_upload(file: UploadFile, allowed: dict, visibility: str, uploaded_by: str, ip: str = "unknown"):
    await _check_upload_quota(ip)
    filename = file.filename or "file"
    ext, content_type = _validate_upload_meta(filename, file.content_type, allowed)
    if getattr(file, "size", None) and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 5MB)")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 5MB)")
    path = f"{APP_NAME}/uploads/{uploaded_by}/{uuid.uuid4()}.{ext}"
    result = await _put_object_or_502(path, data, content_type)
    doc = {
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": filename,
        "content_type": content_type,
        "size": result["size"],
        "visibility": visibility,
        "uploaded_by": uploaded_by,
        "ip": ip,
        "is_deleted": False,
        "created_at": now_utc(),
    }
    await db.files.insert_one(dict(doc))
    return {"id": doc["id"], "path": result["path"], "url": f"/api/files/{result['path']}",
            "size": result["size"], "original_filename": filename}

async def _optional_user(request: Request):
    try:
        return await get_current_user(request)
    except HTTPException:
        return None

@api_router.post("/uploads")
async def upload_attachment(request: Request, file: UploadFile = File(...)):
    ip = _client_ip(request)
    user = await _optional_user(request)
    uploaded_by = user["id"] if user else "anonymous"
    return await _store_upload(file, ALLOWED_DOC_TYPES, "private", uploaded_by, ip)

@api_router.post("/admin/uploads")
async def admin_upload_media(request: Request, file: UploadFile = File(...), user=Depends(require_admin)):
    return await _store_upload(file, ALLOWED_IMAGE_TYPES, "public", user["id"], _client_ip(request))

@api_router.get("/files/{path:path}")
async def download_file(path: str, request: Request):
    record = await db.files.find_one({"storage_path": path, "is_deleted": False}, {"_id": 0})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")
    if record.get("visibility") != "public":
        user = await _optional_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required")
        if user.get("role") != "admin" and user.get("id") != record.get("uploaded_by"):
            raise HTTPException(status_code=403, detail="Not authorized to access this file")
    try:
        data, content_type = await run_in_threadpool(get_object, path)
    except Exception as e:
        logger.error(f"Storage download failed for {path}: {e}")
        raise HTTPException(status_code=404, detail="File not found in storage")
    return Response(content=data, media_type=record.get("content_type", content_type))

@api_router.get("/admin/files")
async def admin_list_files(_=Depends(require_admin)):
    return await db.files.find({"is_deleted": False}, {"_id": 0}).sort("created_at", -1).to_list(1000)

@api_router.delete("/admin/files/{file_id}")
async def admin_delete_file(file_id: str, _=Depends(require_admin)):
    res = await db.files.update_one({"id": file_id}, {"$set": {"is_deleted": True}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="File not found")
    return {"ok": True}

@api_router.get("/admin/payments")
async def admin_list_payments(_=Depends(require_admin)):
    return await db.payments.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)


# ---------------- PAYMENTS (Razorpay) ----------------
PAID_PROGRAM_TYPES = {"course": "courses", "workshop": "workshops", "bootcamp": "bootcamps"}

@api_router.get("/payments/config")
async def payments_config():
    return {"enabled": bool(rzp_client), "key_id": RAZORPAY_KEY_ID if rzp_client else None}

@api_router.post("/payments/order")
async def create_payment_order(data: PaymentOrderRequest, request: Request):
    if not rzp_client:
        raise HTTPException(status_code=503, detail="Payments are not configured yet. Razorpay keys are required.")
    coll = PAID_PROGRAM_TYPES.get(data.program_type)
    if not coll:
        raise HTTPException(status_code=400, detail="Invalid program type")
    prog = await db[coll].find_one({"slug": data.slug}, {"_id": 0})
    if not prog:
        raise HTTPException(status_code=404, detail="Program not found")
    price = float(prog.get("price") or 0)
    if price <= 0:
        raise HTTPException(status_code=400, detail="This program is free — no payment required")
    amount_paise = int(round(price * 100))
    user = await _optional_user(request)
    receipt = f"cdv_{uuid.uuid4().hex[:12]}"
    try:
        order = await run_in_threadpool(
            rzp_client.order.create,
            {"amount": amount_paise, "currency": "INR", "payment_capture": 1, "receipt": receipt})
    except Exception as e:
        logger.error(f"Razorpay order creation failed: {e}")
        raise HTTPException(status_code=502, detail="Could not create payment order")
    doc = {
        "id": str(uuid.uuid4()),
        "order_id": order["id"],
        "amount": amount_paise,
        "currency": "INR",
        "program_type": data.program_type,
        "program_slug": data.slug,
        "program_title": prog.get("title"),
        "customer": {"name": data.name, "email": data.email.lower(), "phone": data.phone},
        "user_id": user["id"] if user else None,
        "status": "created",
        "created_at": now_utc(),
    }
    await db.payments.insert_one(dict(doc))
    return {"order_id": order["id"], "amount": amount_paise, "currency": "INR", "key_id": RAZORPAY_KEY_ID}

@api_router.post("/payments/verify")
async def verify_payment(data: PaymentVerifyRequest):
    if not rzp_client:
        raise HTTPException(status_code=503, detail="Payments are not configured")
    try:
        await run_in_threadpool(rzp_client.utility.verify_payment_signature, {
            "razorpay_order_id": data.razorpay_order_id,
            "razorpay_payment_id": data.razorpay_payment_id,
            "razorpay_signature": data.razorpay_signature,
        })
    except Exception:
        await db.payments.update_one({"order_id": data.razorpay_order_id},
                                     {"$set": {"status": "failed", "updated_at": now_utc()}})
        raise HTTPException(status_code=400, detail="Payment verification failed")
    res = await db.payments.update_one(
        {"order_id": data.razorpay_order_id},
        {"$set": {"status": "paid", "payment_id": data.razorpay_payment_id, "updated_at": now_utc()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"ok": True, "payment_id": data.razorpay_payment_id}

@api_router.post("/payments/webhook")
async def razorpay_webhook(request: Request):
    if not (rzp_client and RAZORPAY_WEBHOOK_SECRET):
        raise HTTPException(status_code=503, detail="Webhook not configured")
    payload = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    try:
        await run_in_threadpool(
            rzp_client.utility.verify_webhook_signature,
            payload.decode(), signature, RAZORPAY_WEBHOOK_SECRET)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")
    event = json.loads(payload)
    entity = event.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = entity.get("order_id")
    if order_id:
        status = "paid" if event.get("event") == "payment.captured" else event.get("event")
        await db.payments.update_one(
            {"order_id": order_id},
            {"$set": {"status": status, "payment_id": entity.get("id"),
                      "webhook_event": event.get("event"), "updated_at": now_utc()}})
    return {"status": "processed"}


# ---------------- LEADS ----------------
async def _submit_registration(coll: str, slug: str, kind: str, data: ApplicationCreate):
    prog = await db[coll].find_one({"slug": slug}, {"_id": 0})
    if not prog:
        raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
    price = float(prog.get("price") or 0)
    if kind in PAID_PROGRAM_TYPES and price > 0:
        if not data.payment_id:
            raise HTTPException(status_code=402, detail="Payment required for this program")
        pay = await db.payments.find_one(
            {"payment_id": data.payment_id, "status": "paid", "program_slug": slug}, {"_id": 0})
        if not pay:
            raise HTTPException(status_code=402, detail="Valid payment not found for this program")
        await db.payments.update_one({"payment_id": data.payment_id}, {"$set": {"enrolled": True}})
    doc = data.model_dump()
    doc.update({"id": str(uuid.uuid4()), "type": kind, "program_slug": slug,
                "program_title": prog.get("title"), "status": "new", "created_at": now_utc()})
    if data.payment_id:
        doc["payment_id"] = data.payment_id
        doc["paid"] = True
    await db.applications.insert_one(dict(doc))
    doc.pop('_id', None)
    return {"ok": True, "id": doc["id"], "message": "Submitted successfully"}

@api_router.post("/internships/{slug}/apply")
async def apply_internship(slug: str, data: ApplicationCreate):
    return await _submit_registration("internships", slug, "internship", data)

@api_router.post("/courses/{slug}/enroll")
async def enroll_course(slug: str, data: ApplicationCreate):
    return await _submit_registration("courses", slug, "course", data)

@api_router.post("/workshops/{slug}/register")
async def register_workshop(slug: str, data: ApplicationCreate):
    return await _submit_registration("workshops", slug, "workshop", data)

@api_router.post("/webinars/{slug}/register")
async def register_webinar(slug: str, data: ApplicationCreate):
    return await _submit_registration("webinars", slug, "webinar", data)

@api_router.post("/bootcamps/{slug}/register")
async def register_bootcamp(slug: str, data: ApplicationCreate):
    return await _submit_registration("bootcamps", slug, "bootcamp", data)

@api_router.post("/contact")
async def contact(data: ContactCreate):
    doc = data.model_dump()
    doc.update({"id": str(uuid.uuid4()), "status": "new", "created_at": now_utc()})
    await db.contact_messages.insert_one(dict(doc))
    return {"ok": True, "id": doc["id"], "message": "Message received. We'll respond within 1-2 business days."}

@api_router.post("/project-inquiry")
async def project_inquiry(data: ProjectInquiryCreate):
    doc = data.model_dump()
    doc.update({"id": str(uuid.uuid4()), "status": "new", "created_at": now_utc()})
    await db.project_inquiries.insert_one(dict(doc))
    return {"ok": True, "id": doc["id"], "message": "Project inquiry received"}

@api_router.post("/institution-inquiry")
async def institution_inquiry(data: InstitutionInquiryCreate):
    doc = data.model_dump()
    doc.update({"id": str(uuid.uuid4()), "status": "new", "created_at": now_utc()})
    await db.institution_inquiries.insert_one(dict(doc))
    return {"ok": True, "id": doc["id"], "message": "Institution inquiry received"}

@api_router.post("/corporate-inquiry")
async def corporate_inquiry(data: CorporateInquiryCreate):
    doc = data.model_dump()
    doc.update({"id": str(uuid.uuid4()), "status": "new", "created_at": now_utc()})
    await db.corporate_inquiries.insert_one(dict(doc))
    return {"ok": True, "id": doc["id"], "message": "Corporate training inquiry received"}


# ---------------- ADMIN CRUD ----------------
ADMIN_RESOURCES = {
    "internships": "internships",
    "courses": "courses",
    "workshops": "workshops",
    "webinars": "webinars",
    "bootcamps": "bootcamps",
    "services": "services",
    "technologies": "technologies",
    "blog": "blog_posts",
    "faqs": "faqs",
    "testimonials": "testimonials",
}

@api_router.get("/admin/stats")
async def admin_stats(_=Depends(require_admin)):
    return {
        "leads": {
            "applications": await db.applications.count_documents({}),
            "contact": await db.contact_messages.count_documents({}),
            "project": await db.project_inquiries.count_documents({}),
            "institution": await db.institution_inquiries.count_documents({}),
            "corporate": await db.corporate_inquiries.count_documents({}),
            "new_applications": await db.applications.count_documents({"status": "new"}),
        },
        "content": {
            "internships": await db.internships.count_documents({}),
            "courses": await db.courses.count_documents({}),
            "workshops": await db.workshops.count_documents({}),
            "webinars": await db.webinars.count_documents({}),
            "blog_posts": await db.blog_posts.count_documents({}),
            "certificates": await db.certificates.count_documents({}),
        },
        "users": await db.users.count_documents({"role": "student"}),
    }

@api_router.get("/admin/resources/{resource}")
async def admin_list(resource: str, _=Depends(require_admin)):
    if resource not in ADMIN_RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    coll = ADMIN_RESOURCES[resource]
    return await db[coll].find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)

@api_router.get("/admin/resources/{resource}/{item_id}")
async def admin_get(resource: str, item_id: str, _=Depends(require_admin)):
    if resource not in ADMIN_RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    doc = await db[ADMIN_RESOURCES[resource]].find_one({"id": item_id}, {"_id": 0})
    if not doc: raise HTTPException(status_code=404, detail="Not found")
    return doc

@api_router.post("/admin/resources/{resource}")
async def admin_create(resource: str, payload: ResourcePayload, _=Depends(require_admin)):
    if resource not in ADMIN_RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    data = payload.model_dump()
    data["id"] = str(uuid.uuid4())
    if "title" in data and "slug" not in data:
        data["slug"] = slugify(data["title"])
    if "slug" in data:
        data["slug"] = slugify(data["slug"])
    data.setdefault("published", True)
    data.setdefault("created_at", now_utc())
    data["updated_at"] = now_utc()
    await db[ADMIN_RESOURCES[resource]].insert_one(dict(data))
    data.pop('_id', None)
    return data

@api_router.put("/admin/resources/{resource}/{item_id}")
async def admin_update(resource: str, item_id: str, payload: ResourcePayload, _=Depends(require_admin)):
    if resource not in ADMIN_RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    data = payload.model_dump()
    data.pop("id", None)
    if "slug" in data and data["slug"]:
        data["slug"] = slugify(data["slug"])
    data["updated_at"] = now_utc()
    res = await db[ADMIN_RESOURCES[resource]].update_one({"id": item_id}, {"$set": data})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}

@api_router.delete("/admin/resources/{resource}/{item_id}")
async def admin_delete(resource: str, item_id: str, _=Depends(require_admin)):
    if resource not in ADMIN_RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    res = await db[ADMIN_RESOURCES[resource]].delete_one({"id": item_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}

# Leads admin
LEAD_COLLECTIONS = {
    "applications": "applications",
    "contact": "contact_messages",
    "project": "project_inquiries",
    "institution": "institution_inquiries",
    "corporate": "corporate_inquiries",
}

@api_router.get("/admin/leads/{lead_type}")
async def admin_list_leads(lead_type: str, _=Depends(require_admin)):
    if lead_type not in LEAD_COLLECTIONS:
        raise HTTPException(status_code=404, detail="Unknown lead type")
    return await db[LEAD_COLLECTIONS[lead_type]].find({}, {"_id": 0}).sort("created_at", -1).to_list(2000)

@api_router.patch("/admin/leads/{lead_type}/{lead_id}")
async def admin_update_lead(lead_type: str, lead_id: str, upd: LeadStatusUpdate, _=Depends(require_admin)):
    if lead_type not in LEAD_COLLECTIONS:
        raise HTTPException(status_code=404, detail="Unknown lead type")
    res = await db[LEAD_COLLECTIONS[lead_type]].update_one({"id": lead_id}, {"$set": {"status": upd.status, "updated_at": now_utc()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"ok": True}

@api_router.delete("/admin/leads/{lead_type}/{lead_id}")
async def admin_delete_lead(lead_type: str, lead_id: str, _=Depends(require_admin)):
    if lead_type not in LEAD_COLLECTIONS:
        raise HTTPException(status_code=404, detail="Unknown lead type")
    res = await db[LEAD_COLLECTIONS[lead_type]].delete_one({"id": lead_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"ok": True}

# Certificates
@api_router.get("/admin/certificates")
async def admin_certs(_=Depends(require_admin)):
    return await db.certificates.find({}, {"_id": 0}).sort("issued_at", -1).to_list(2000)

@api_router.post("/admin/certificates")
async def admin_issue_cert(data: CertificateIssue, _=Depends(require_admin)):
    cert_id = f"CDVR-{datetime.now(timezone.utc).year}-{str(uuid.uuid4())[:8].upper()}"
    doc = {
        "id": str(uuid.uuid4()),
        "certificate_id": cert_id,
        "student_name": data.student_name,
        "student_email": data.student_email,
        "program_name": data.program_name,
        "program_type": data.program_type,
        "duration": data.duration,
        "grade": data.grade,
        "status": "issued",
        "issued_at": now_utc(),
        "issuing_organization": "Codevora",
    }
    await db.certificates.insert_one(dict(doc))
    doc.pop('_id', None)
    return doc

@api_router.delete("/admin/certificates/{cert_id}")
async def admin_revoke_cert(cert_id: str, _=Depends(require_admin)):
    res = await db.certificates.update_one({"id": cert_id}, {"$set": {"status": "revoked", "updated_at": now_utc()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return {"ok": True}

# Announcement
@api_router.get("/admin/announcement")
async def admin_get_announcement(_=Depends(require_admin)):
    doc = await db.announcements.find_one({}, {"_id": 0}, sort=[("created_at", -1)])
    return doc

@api_router.post("/admin/announcement")
async def admin_set_announcement(data: AnnouncementUpdate, _=Depends(require_admin)):
    await db.announcements.update_many({}, {"$set": {"active": False}})
    doc = {"id": str(uuid.uuid4()), "message": data.message, "link": data.link,
           "active": data.active, "created_at": now_utc()}
    await db.announcements.insert_one(dict(doc))
    doc.pop('_id', None)
    return doc


# ---------------- SEED ----------------
async def _seed_users():
    # Indexes
    try:
        await db.users.create_index("email", unique=True)
        await db.login_attempts.create_index("identifier")
        await db.login_attempts.create_index("ttl_at", expireAfterSeconds=0)
        await db.password_reset_tokens.create_index("created_dt", expireAfterSeconds=7200)
    except Exception as e:
        logger.warning(f"Index creation warning: {e}")

    # Admin user (owner account)
    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@codevora.com')
    admin_pw = os.environ.get('ADMIN_PASSWORD', 'Admin@Codevora2026')
    existing_admin = await db.users.find_one({"email": admin_email})
    if existing_admin is None:
        await db.users.insert_one({
            "id": str(uuid.uuid4()), "name": "Codevora Admin", "email": admin_email,
            "password": hash_password(admin_pw), "role": "admin",
            "auth_provider": "email", "created_at": now_utc(),
        })
        logger.info(f"Seeded admin: {admin_email}")
    else:
        updates = {}
        if not existing_admin.get("password") or not verify_password(admin_pw, existing_admin["password"]):
            updates["password"] = hash_password(admin_pw)
        if existing_admin.get("role") != "admin":
            updates["role"] = "admin"
        if updates:
            await db.users.update_one({"email": admin_email}, {"$set": updates})


async def seed_data():
    await _seed_users()

    def _bundle(coll, items, key_field="slug"):
        return coll, items, key_field

    # Internships
    internships = [
        {"title": "AI & Machine Learning Internship", "category": "Artificial Intelligence", "duration": "4-8 weeks", "mode": "Online", "level": "Beginner to Intermediate", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "description": "Learn the foundations of Artificial Intelligence and Machine Learning through structured hands-on projects.", "objectives": ["Understand supervised and unsupervised learning", "Build practical ML models with Python", "Work on real-world datasets", "Deploy a mini ML application"], "technologies": ["Python", "NumPy", "Pandas", "Scikit-learn", "TensorFlow"], "projects": ["Handwritten digit classifier", "Movie recommendation system", "Sentiment analysis model"], "eligibility": "Open to students, graduates and self-learners with basic programming familiarity.", "certificate": True},
        {"title": "Full Stack Web Development Internship", "category": "Web Development", "duration": "6-8 weeks", "mode": "Online", "level": "Beginner to Advanced", "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85", "description": "Build modern, production-grade web applications end to end.", "objectives": ["Master HTML, CSS, JavaScript fundamentals", "Build APIs with Node/Python", "Work with databases", "Ship a full-stack project"], "technologies": ["React", "Node.js", "MongoDB", "Tailwind"], "projects": ["Personal portfolio", "Task management app", "E-commerce mini-store"], "eligibility": "Anyone comfortable with basic programming.", "certificate": True},
        {"title": "Data Analytics Internship", "category": "Data Analytics", "duration": "4-6 weeks", "mode": "Online", "level": "Beginner", "cover_image": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MjJ8MHwxfHNlYXJjaHwyfHxhYnN0cmFjdCUyMGRhdGElMjB2aXN1YWxpemF0aW9ufGVufDB8fHx8MTc4ODE1NzQyOHww&ixlib=rb-4.1.0&q=85", "description": "Learn to clean, analyze and visualize data to drive real decisions.", "objectives": ["Data cleaning with Pandas", "Exploratory data analysis", "Dashboards with visualization tools"], "technologies": ["Python", "Pandas", "SQL", "Power BI"], "projects": ["Sales analytics dashboard", "Customer segmentation study"], "eligibility": "Open to all students and early-career professionals.", "certificate": True},
        {"title": "Python Programming Internship", "category": "Programming", "duration": "4 weeks", "mode": "Online", "level": "Beginner", "cover_image": "https://images.unsplash.com/photo-1632910121591-29e2484c0259?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwzfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85", "description": "Master Python from fundamentals to real projects.", "objectives": ["Core Python", "OOP concepts", "Automation scripts"], "technologies": ["Python 3", "Requests", "Flask"], "projects": ["Automation script", "REST API service", "CLI tool"], "eligibility": "Open to beginners.", "certificate": True},
        {"title": "Cybersecurity Internship", "category": "Cybersecurity", "duration": "6 weeks", "mode": "Online", "level": "Intermediate", "cover_image": "https://images.unsplash.com/photo-1510915228340-29c85a43dcfe?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzMzN8MHwxfHNlYXJjaHwyfHxjeWJlcnNlY3VyaXR5JTIwdGVjaG5vbG9neXxlbnwwfHx8fDE3ODgxNTc0MzV8MA&ixlib=rb-4.1.0&q=85", "description": "Practical introduction to security fundamentals, network security and secure coding.", "objectives": ["Security fundamentals", "Threat modeling", "Secure coding practices"], "technologies": ["Linux", "Wireshark", "Burp Suite"], "projects": ["Vulnerability assessment lab", "Security awareness kit"], "eligibility": "Basic networking knowledge recommended.", "certificate": True},
        {"title": "Cloud Computing Internship", "category": "Cloud", "duration": "5 weeks", "mode": "Online", "level": "Intermediate", "cover_image": "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85", "description": "Hands-on introduction to cloud services, deployment and DevOps essentials.", "objectives": ["Cloud fundamentals", "Deploy apps to cloud", "CI/CD pipelines"], "technologies": ["AWS", "Docker", "GitHub Actions"], "projects": ["Deploy a full-stack app to cloud", "CI/CD pipeline setup"], "eligibility": "Basic programming and Linux familiarity.", "certificate": True},
    ]
    # Courses
    courses = [
        {"title": "Generative AI for Developers", "category": "Artificial Intelligence", "level": "Intermediate", "duration": "6 hours", "instructor": "Codevora Faculty", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "description": "Practical course on building applications with LLMs.", "modules": ["LLM fundamentals", "Prompt engineering", "RAG pipelines", "Deploying AI apps"], "price": 0, "certificate": True},
        {"title": "Modern Web Development with React", "category": "Web Development", "level": "Beginner", "duration": "10 hours", "instructor": "Codevora Faculty", "cover_image": "https://images.unsplash.com/photo-1514996937319-344454492b37?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwyfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Build responsive, modern SPAs with React and Tailwind.", "modules": ["React fundamentals", "State management", "Routing", "Deploying to production"], "price": 0, "certificate": True},
        {"title": "Data Analytics with Python", "category": "Data Analytics", "level": "Beginner", "duration": "8 hours", "instructor": "Codevora Faculty", "cover_image": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MjJ8MHwxfHNlYXJjaHwyfHxhYnN0cmFjdCUyMGRhdGElMjB2aXN1YWxpemF0aW9ufGVufDB8fHx8MTc4ODE1NzQyOHww&ixlib=rb-4.1.0&q=85", "description": "From data cleaning to insights.", "modules": ["Pandas foundations", "EDA", "Visualization", "Reporting"], "price": 0, "certificate": True},
        {"title": "Introduction to Cybersecurity", "category": "Cybersecurity", "level": "Beginner", "duration": "5 hours", "instructor": "Codevora Faculty", "cover_image": "https://images.unsplash.com/photo-1510915228340-29c85a43dcfe?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzMzN8MHwxfHNlYXJjaHwyfHxjeWJlcnNlY3VyaXR5JTIwdGVjaG5vbG9neXxlbnwwfHx8fDE3ODgxNTc0MzV8MA&ixlib=rb-4.1.0&q=85", "description": "Security fundamentals for developers and IT teams.", "modules": ["Threat landscape", "Security fundamentals", "Secure development", "Awareness"], "price": 0, "certificate": True},
    ]
    workshops = [
        {"title": "Building AI Chatbots with LLMs", "category": "Artificial Intelligence", "duration": "3 hours", "mode": "Online", "date": "2026-03-15", "instructor": "Codevora Faculty", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "description": "Live hands-on workshop on building conversational AI applications.", "outcomes": ["Understand LLM architecture", "Build a functional chatbot", "Deploy to the web"], "certificate": True},
        {"title": "Frontend Design Systems with Tailwind", "category": "Web Development", "duration": "2 hours", "mode": "Online", "date": "2026-03-22", "instructor": "Codevora Faculty", "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85", "description": "Craft consistent, scalable design systems for modern web apps.", "outcomes": ["Token-based theming", "Reusable components", "Accessible UI patterns"], "certificate": True},
    ]
    webinars = [
        {"title": "The Future of AI Careers in 2026", "speaker": "Industry Panel", "speaker_bio": "A panel of Codevora mentors and industry practitioners.", "date": "2026-03-10", "time": "18:00 IST", "duration": "60 min", "cover_image": "https://images.unsplash.com/photo-1626125345510-4603468eedfb?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAxODF8MHwxfHNlYXJjaHwyfHxzcGVha2VyJTIwc3RhZ2UlMjB3b3Jrc2hvcHxlbnwwfHx8fDE3ODgxNTc0MzV8MA&ixlib=rb-4.1.0&q=85", "description": "Where the AI job market is going and how to prepare.", "agenda": ["Market landscape", "In-demand skills", "Portfolio strategies", "Live Q&A"], "status": "upcoming"},
        {"title": "Getting Started with Cloud Computing", "speaker": "Codevora Faculty", "speaker_bio": "Cloud engineers who ship for a living.", "date": "2026-02-28", "time": "17:00 IST", "duration": "45 min", "cover_image": "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85", "description": "Cloud fundamentals for beginners.", "agenda": ["What is cloud", "Key services", "Career roles"], "status": "upcoming"},
    ]
    bootcamps = [
        {"title": "AI/ML Intensive Bootcamp", "category": "Artificial Intelligence", "duration": "8 weeks", "mode": "Online", "level": "Intermediate", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "description": "A structured, mentor-guided AI/ML bootcamp with capstone project.", "curriculum": ["Foundations", "Deep Learning", "MLOps", "Capstone"], "certificate": True},
        {"title": "Full Stack Development Bootcamp", "category": "Web Development", "duration": "12 weeks", "mode": "Online", "level": "Beginner to Advanced", "cover_image": "https://images.unsplash.com/photo-1663507898277-e4f94adc9333?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwzfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Zero to production-ready full stack engineer.", "curriculum": ["HTML/CSS/JS", "React", "Backend APIs", "Databases", "Deployment"], "certificate": True},
    ]
    services = [
        {"title": "Software Development", "slug": "software-development", "order": 1, "icon": "Code", "cover_image": "https://images.unsplash.com/photo-1663507898277-e4f94adc9333?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwzfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Custom software, SaaS platforms, internal tools and enterprise applications built to fit your workflow.", "capabilities": ["Custom software", "SaaS platforms", "Internal tools", "Enterprise apps"], "process": ["Discovery", "Architecture", "Build & test", "Ship & iterate"], "technologies": ["Python", "Node.js", "React", "PostgreSQL", "MongoDB"]},
        {"title": "Website Development", "slug": "web-development", "order": 2, "icon": "Globe", "cover_image": "https://images.unsplash.com/photo-1514996937319-344454492b37?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwyfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Marketing sites, corporate portals, e-commerce and web applications.", "capabilities": ["Marketing websites", "Corporate portals", "E-commerce", "Web apps"], "process": ["Discovery", "Design", "Build", "Launch"], "technologies": ["React", "Next.js", "Tailwind", "Node.js"]},
        {"title": "Mobile App Development", "slug": "mobile-development", "order": 3, "icon": "Smartphone", "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85", "description": "Native and cross-platform mobile applications for iOS and Android.", "capabilities": ["iOS apps", "Android apps", "Cross-platform", "Mobile APIs"], "process": ["Discovery", "Design", "Build", "Publish"], "technologies": ["React Native", "Flutter", "Swift", "Kotlin"]},
        {"title": "AI Solutions", "slug": "ai", "order": 4, "icon": "Brain", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "description": "AI applications, chatbots, assistants and intelligent automation.", "capabilities": ["AI applications", "Chatbots", "AI assistants", "LLM integrations", "Document intelligence"], "process": ["Use case study", "Data prep", "Model build/integrate", "Deploy & monitor"], "technologies": ["OpenAI", "LangChain", "Vector DBs", "Python"]},
        {"title": "Data Analytics", "slug": "data-analytics", "order": 5, "icon": "BarChart3", "cover_image": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MjJ8MHwxfHNlYXJjaHwyfHxhYnN0cmFjdCUyMGRhdGElMjB2aXN1YWxpemF0aW9ufGVufDB8fHx8MTc4ODE1NzQyOHww&ixlib=rb-4.1.0&q=85", "description": "Dashboards, business intelligence and predictive analytics.", "capabilities": ["Data dashboards", "BI", "Predictive analytics", "Data pipelines"], "process": ["Data audit", "Modeling", "Visualize", "Automate"], "technologies": ["Python", "SQL", "Power BI", "Tableau"]},
        {"title": "Cloud Solutions", "slug": "cloud", "order": 6, "icon": "Cloud", "cover_image": "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85", "description": "Cloud architecture, deployment, migration and optimization.", "capabilities": ["Architecture", "Migration", "Serverless", "Optimization"], "process": ["Assess", "Design", "Migrate", "Optimize"], "technologies": ["AWS", "GCP", "Azure", "Docker", "Kubernetes"]},
        {"title": "Cybersecurity", "slug": "cybersecurity", "order": 7, "icon": "Shield", "cover_image": "https://images.unsplash.com/photo-1510915228340-29c85a43dcfe?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzMzN8MHwxfHNlYXJjaHwyfHxjeWJlcnNlY3VyaXR5JTIwdGVjaG5vbG9neXxlbnwwfHx8fDE3ODgxNTc0MzV8MA&ixlib=rb-4.1.0&q=85", "description": "Security assessments, secure development and awareness programs.", "capabilities": ["Security assessment", "Secure development", "Awareness training", "Consulting"], "process": ["Assess", "Recommend", "Implement", "Train"], "technologies": ["OWASP", "SAST/DAST", "Cloud security tooling"]},
        {"title": "Automation", "slug": "automation", "order": 8, "icon": "Workflow", "cover_image": "https://images.unsplash.com/photo-1514996937319-344454492b37?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwyfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Workflow, business process and AI-powered automation.", "capabilities": ["Workflow automation", "BPA", "AI automation", "API integrations"], "process": ["Map processes", "Design", "Automate", "Monitor"], "technologies": ["Python", "Zapier", "n8n", "APIs"]},
        {"title": "IT Consulting", "slug": "consulting", "order": 9, "icon": "Lightbulb", "cover_image": "https://images.unsplash.com/photo-1663507898277-e4f94adc9333?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwzfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85", "description": "Technology strategy, architecture and digital transformation.", "capabilities": ["Tech strategy", "Architecture", "Digital transformation", "AI adoption"], "process": ["Discover", "Assess", "Roadmap", "Enable"], "technologies": ["Enterprise stacks", "Cloud", "AI"]},
    ]
    technologies = [
        {"slug": "ai", "title": "Artificial Intelligence", "order": 1, "icon": "Brain", "summary": "Generative AI, applications, automation, integrations.", "tags": ["Generative AI", "AI applications", "AI automation", "Integrations"], "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940"},
        {"slug": "machine-learning", "title": "Machine Learning", "order": 2, "icon": "Cpu", "summary": "Supervised, unsupervised, predictive modeling.", "tags": ["Supervised", "Unsupervised", "Predictive", "MLOps"], "cover_image": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MjJ8MHwxfHNlYXJjaHwyfHxhYnN0cmFjdCUyMGRhdGElMjB2aXN1YWxpemF0aW9ufGVufDB8fHx8MTc4ODE1NzQyOHww&ixlib=rb-4.1.0&q=85"},
        {"slug": "data-analytics", "title": "Data Analytics", "order": 3, "icon": "BarChart3", "summary": "Analytics, BI, visualization, decision support.", "tags": ["Analytics", "BI", "Visualization", "Reporting"], "cover_image": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MjJ8MHwxfHNlYXJjaHwyfHxhYnN0cmFjdCUyMGRhdGElMjB2aXN1YWxpemF0aW9ufGVufDB8fHx8MTc4ODE1NzQyOHww&ixlib=rb-4.1.0&q=85"},
        {"slug": "web-development", "title": "Web Development", "order": 4, "icon": "Globe", "summary": "Modern web experiences, dashboards, portals.", "tags": ["React", "Next.js", "APIs", "SaaS"], "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85"},
        {"slug": "mobile-development", "title": "Mobile App Development", "order": 5, "icon": "Smartphone", "summary": "iOS, Android and cross-platform apps.", "tags": ["iOS", "Android", "Cross-platform"], "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85"},
        {"slug": "cloud", "title": "Cloud Computing", "order": 6, "icon": "Cloud", "summary": "Architecture, deployment, migration, cloud-native apps.", "tags": ["AWS", "GCP", "Azure", "Serverless"], "cover_image": "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85"},
        {"slug": "cybersecurity", "title": "Cybersecurity", "order": 7, "icon": "Shield", "summary": "Security assessments, awareness and secure development.", "tags": ["OWASP", "Assessment", "Awareness", "Secure dev"], "cover_image": "https://images.unsplash.com/photo-1510915228340-29c85a43dcfe?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzMzN8MHwxfHNlYXJjaHwyfHxjeWJlcnNlY3VyaXR5JTIwdGVjaG5vbG9neXxlbnwwfHx8fDE3ODgxNTc0MzV8MA&ixlib=rb-4.1.0&q=85"},
        {"slug": "automation", "title": "Automation", "order": 8, "icon": "Workflow", "summary": "Workflow, business process and AI-driven automation.", "tags": ["Workflow", "BPA", "AI automation", "APIs"], "cover_image": "https://images.unsplash.com/photo-1514996937319-344454492b37?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwyfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85"},
        {"slug": "software-development", "title": "Software Development", "order": 9, "icon": "Code", "summary": "Custom software, SaaS, APIs, enterprise systems.", "tags": ["Custom", "SaaS", "APIs", "Enterprise"], "cover_image": "https://images.unsplash.com/photo-1663507898277-e4f94adc9333?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2ODl8MHwxfHNlYXJjaHwzfHxkZXZlbG9wZXIlMjB0ZWFtJTIwbW9kZXJufGVufDB8fHx8MTc4ODE1NzQyOXww&ixlib=rb-4.1.0&q=85"},
    ]
    blog_posts = [
        {"title": "How to Build a Career in Artificial Intelligence in 2026", "category": "AI", "author": "Codevora Editorial", "reading_time": "7 min", "cover_image": "https://images.pexels.com/photos/10325707/pexels-photo-10325707.png?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940", "excerpt": "A practical roadmap for aspiring AI engineers.", "content": "Artificial Intelligence continues to reshape how modern businesses build products. This guide walks through the practical skills, projects and habits you need to build a serious AI career: foundations in mathematics and Python, working with data, building models, understanding LLM-based systems, and shipping projects end to end. Focus less on courses, more on real outputs."},
        {"title": "Why Practical Internships Matter More Than Certificates", "category": "Career", "author": "Codevora Editorial", "reading_time": "5 min", "cover_image": "https://images.unsplash.com/photo-1531482615713-2afd69097998?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjY2NzV8MHwxfHNlYXJjaHwyfHxzdHVkZW50cyUyMGNvZGluZyUyMGxhcHRvcHxlbnwwfHx8fDE3ODgxNTc0Mjl8MA&ixlib=rb-4.1.0&q=85", "excerpt": "Certificates get you noticed. Projects get you hired.", "content": "The gap between the classroom and the workplace is closed with real work. In this post we explore how to design your own project pipeline, treat internships as production experience, and build a portfolio that speaks louder than a certificate."},
        {"title": "The Cloud-First Startup: A Practical Guide", "category": "Cloud", "author": "Codevora Editorial", "reading_time": "6 min", "cover_image": "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85", "excerpt": "How to architect a modern startup on the cloud.", "content": "Startups today live on the cloud. This piece covers architecture choices, when to go serverless, cost strategies, and how to keep operations lean without sacrificing scale."},
    ]
    faqs = [
        {"category": "Internships", "question": "How do I apply for an internship?", "answer": "Choose an internship, click 'Apply Now', and complete the short application form.", "order": 1},
        {"category": "Internships", "question": "Are internships paid?", "answer": "Internships are learning-focused. Any stipend or paid opportunity will be clearly stated on the internship page.", "order": 2},
        {"category": "Certificates", "question": "How can I verify my certificate?", "answer": "Enter your Certificate ID on the /verify page to see live verification.", "order": 1},
        {"category": "Certificates", "question": "Is the certificate government approved?", "answer": "Certificates are issued by Codevora and are not equivalent to a university degree or government accreditation.", "order": 2},
        {"category": "Courses", "question": "Do courses include projects?", "answer": "Yes. Every Codevora course is project-based with practical outcomes.", "order": 1},
        {"category": "Payments", "question": "Do you offer refunds?", "answer": "Refer to our Refund Policy for full details.", "order": 1},
    ]
    testimonials = [
        {"name": "Placeholder Student", "designation": "B.Tech Student", "institution": "College", "photo": "", "quote": "The internship helped me build real projects for my portfolio.", "program": "AI & ML Internship", "approved": True},
        {"name": "Placeholder Learner", "designation": "Software Developer", "institution": "Startup", "photo": "", "quote": "Structured, practical and honest about what learning actually takes.", "program": "Full Stack Bootcamp", "approved": True},
    ]

    async def seed_collection(name, items, has_slug=True):
        for item in items:
            slug = item.get("slug") or slugify(item["title"])
            existing = await db[name].find_one({"slug": slug} if has_slug else {"title": item["title"]})
            if existing: continue
            item["id"] = str(uuid.uuid4())
            if has_slug: item["slug"] = slug
            item.setdefault("published", True)
            item.setdefault("created_at", now_utc())
            await db[name].insert_one(dict(item))

    await seed_collection("internships", internships)
    await seed_collection("courses", courses)
    await seed_collection("workshops", workshops)
    await seed_collection("webinars", webinars)
    await seed_collection("bootcamps", bootcamps)
    await seed_collection("services", services)
    await seed_collection("technologies", technologies)
    await seed_collection("blog_posts", blog_posts)

    await _seed_extras(faqs, testimonials)
    logger.info("Seed complete")


async def _seed_extras(faqs, testimonials):
    for f in faqs:
        if not await db.faqs.find_one({"question": f["question"]}):
            f["id"] = str(uuid.uuid4()); f["created_at"] = now_utc()
            await db.faqs.insert_one(dict(f))
    for t in testimonials:
        if not await db.testimonials.find_one({"quote": t["quote"]}):
            t["id"] = str(uuid.uuid4()); t["created_at"] = now_utc()
            await db.testimonials.insert_one(dict(t))
    if not await db.announcements.find_one({}):
        await db.announcements.insert_one({
            "id": str(uuid.uuid4()),
            "message": "Applications Open — AI & Machine Learning Internship. Limited seats.",
            "link": "/internships",
            "active": True,
            "created_at": now_utc(),
        })
    # Sample certificate
    if not await db.certificates.find_one({}):
        await db.certificates.insert_one({
            "id": str(uuid.uuid4()),
            "certificate_id": "CDVR-2026-DEMO0001",
            "student_name": "Sample Student",
            "student_email": "student@example.com",
            "program_name": "AI & Machine Learning Internship",
            "program_type": "Internship",
            "duration": "6 weeks",
            "grade": "A",
            "status": "issued",
            "issuing_organization": "Codevora",
            "issued_at": now_utc(),
        })


@app.on_event("startup")
async def on_startup():
    try:
        await run_in_threadpool(init_storage)
        logger.info("Storage initialized")
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
    try:
        await seed_data()
    except Exception as e:
        logger.exception(f"Seed error: {e}")

@app.on_event("shutdown")
async def on_shutdown():
    client.close()


app.include_router(api_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
