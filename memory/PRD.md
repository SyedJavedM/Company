# Codevora — Education & Technology Platform

## Original Problem Statement
Build a premium, modern, production-ready education + technology company website (inspired by codevoedu.in, not a copy). Company spans: EdTech, online internships, technical training, workshops, webinars, certification programs, software development, web/mobile dev, IT consulting, AI/ML, data analytics, cloud, cybersecurity, automation. Serves B2C (students, professionals) and B2B (colleges, companies). Must include: homepage, internships/courses/workshops/webinars/bootcamps with detail pages + applications, technology & services pages, For Institutions + Corporate Training + Start a Project forms, certificate verification system, blog, FAQ, about, legal pages, global search, JWT auth, admin CMS panel with lead management, announcement bar, testimonials. Every button must work with the database. No fake stats/testimonials; placeholders for unprovided company data.

## Architecture
- **Frontend**: React 19 + Tailwind CSS (craco), React Router, axios, sonner toasts. Design: "Editorial Tech" — bone off-white (#F9F9F7), signal orange brand (#E85D04), Cabinet Grotesk headings, IBM Plex Sans body, JetBrains Mono accents.
- **Backend**: FastAPI (server.py, /api prefix), JWT auth (bcrypt), MongoDB via motor.
- **DB**: `codevora_db` — users, internships, courses, workshops, webinars, bootcamps, services, technologies, blog_posts, faqs, testimonials, announcements, certificates, applications, contact_messages, project_inquiries, institution_inquiries, corporate_inquiries.

## User Personas
- Student/learner: browses programs, applies, verifies certificates
- Professional: courses, corporate training
- Business client: services, project inquiry
- Institution: partnership inquiry
- Admin: full CMS + lead CRM (status pipeline: new→contacted→qualified→proposal→won→lost)

## Implemented (2026-08-31)
- Full public site: Home, Internships/Courses/Workshops/Webinars/Bootcamps (list + detail + apply/enroll/register forms → DB), Services (9, ordered), Technology (bento grid), Institutions, Corporate Training, Start a Project, Contact, Verify Certificate (revoked = 410 + amber UI state), Blog, FAQ, About, 5 legal pages, global search, announcement bar (admin-controlled)
- Student auth: /login, /register (JWT, bcrypt)
- Admin panel /admin: login, dashboard stats, CRUD for 10 content resources (incl. array fields one-per-line editor), leads inbox with 5 tabs + status pipeline, certificate issue + revoke, announcement editor (guarded until loaded)
- Seed data: 6 internships, 4 courses, 2 workshops, 2 webinars, 2 bootcamps, 9 services, 9 technologies, 3 blog posts, 6 FAQs, 2 placeholder testimonials, 1 announcement, 1 demo certificate (CDVR-2026-DEMO0001)
- Tests: 81/81 backend pytest pass; Playwright e2e pass. Test report: /app/test_reports/iteration_1.json

## Implemented (2026-08-31, iteration 2)
- Emergent-managed Google sign-in: "Continue with Google" on /login + /register, dynamic-origin redirect to auth.emergentagent.com, AuthCallback session exchange via POST /api/auth/google/session, httpOnly session_token cookie (7 days), user_sessions collection, logout endpoint (cookie + Bearer revocation), session-aware get_current_user (cookie → Bearer session → JWT fallback)
- Owner account: javedjunaid357@gmail.com auto-granted admin on Google sign-in (OWNER_EMAIL env in backend/.env)
- Header: signed-in indicator (avatar/name/logout), admin shortcut for admins, Sign in button when logged out
- Tests: 92/92 backend pytest pass (11 new Google auth tests in /app/backend/tests/test_google_auth.py); auth Playwright flows 100%. Report: /app/test_reports/iteration_2.json

## Implemented (2026-08-31, iteration 3)
- Email/password auth hardened to playbook spec: access token (15 min, type=access) + refresh token (7 days) as httpOnly cookies (Bearer token still returned for compat), POST /api/auth/refresh, silent frontend refresh via axios response interceptor
- Brute-force protection: login_attempts collection, 5 failures per ip:email → 15-min lockout (HTTP 429), cleared on success
- Forgot/reset password: POST /api/auth/forgot-password (secrets.token_urlsafe token, 1-hr expiry, password_reset_tokens collection, reset link logged to backend console — email provider is the integration point) + POST /api/auth/reset-password; frontend /forgot-password and /reset-password pages + "Forgot password?" link on /login
- Email normalization to lowercase on register/login; unique index on users.email; admin seed now updates password hash if ADMIN_PASSWORD changes
- Owner admin: ADMIN_EMAIL=javedjunaid357@gmail.com (password in test_credentials.md)
- 422 error-detail mapping helper (formatApiErrorDetail) used in auth forms
- Post-review fixes (iteration 4): register min 8-char password (client + server), lockout window reset + X-Forwarded-For first hop + TTL indexes (login_attempts.ttl_at, password_reset_tokens.created_dt), silent-refresh exclusion narrowed to login/register/refresh/logout/google only, has_session hint cookie so anonymous visitors skip the auth bootstrap
- Tests: 126/126 pytest pass across test_email_auth.py (25), test_auth_hardening.py (9), test_google_auth.py (11), backend_test.py (81). Reports: iteration_3.json, iteration_4.json

## Implemented (2026-08-31, iteration 5)
- Emergent object storage integration: init_storage/put_object/get_object helpers (INTEGRATION_PROXY_URL env fallback, session-scoped storage_key, 404 force-reinit), db.files registry (soft-delete only)
- Endpoints: POST /api/uploads (public, pdf/doc/docx/jpg/png, 5MB, MIME+extension validated, private visibility), POST /api/admin/uploads (admin-only, images only, public), GET /api/files/{path} (public anon-accessible; private = owner or admin only), GET /api/admin/files, DELETE /api/admin/files/{id} (soft delete)
- Frontend: resume upload on internship apply form (apply-file), attachment on Start-a-Project form (project-attachment), admin CMS "Upload image" for cover_image/photo fields (admin-upload-*), attachment download links in admin leads
- Verified via curl: anon upload, private 401 anon / 200 admin, public 200 anon, .sh rejected 400
- Post-review fixes: CMS uploads store relative /api/files/<path> (deploy-portable), Content-Length pre-check before buffering, storage download errors logged, force-reinit uses returned key, anonymous uploads rate-limited (20/hour/IP, sliding window)
- Tests: 149/149 pytest pass (23 new storage tests in test_storage_uploads.py); storage Playwright flows 5/5. Report: iteration_5.json
- Deferred (noted): magic-byte sniffing for defence-in-depth, server.py router split (>1000 lines)

## Implemented (2026-08-31, iteration 6)
- Razorpay payments architecture: order creation (POST /api/payments/order, server-side pricing from DB, amounts in paise), signature verification (POST /api/payments/verify), webhook (POST /api/payments/webhook, signature-verified), GET /api/payments/config, admin payments list (/admin/payments)
- Paid enrollment gate: courses/workshops/bootcamps with price > 0 require a verified payment_id (402 otherwise); free programs enroll as before; price field added to workshop/bootcamp admin schemas; detail pages show price and "Pay ₹X & Enroll" CTA; checkout.js loaded dynamically with prefilled customer details
- payments collection tracks order → paid/failed → enrolled lifecycle
- KEYS PENDING: user chose test mode but did not paste key values; endpoints fail fast with 503 "Payments are not configured" until RAZORPAY_KEY_ID/RAZORPAY_KEY_SECRET are set in backend/.env
- Verified: 149/149 pytest; config/order/verify/webhook 503-without-keys behavior; free enrollment regression

## Implemented (2026-08-31, iteration 7 — code review fixes)
- Backend refactors: login() → _check_login_lockout/_record_failed_attempt/_parse_dt/_client_ip helpers; _store_upload() → _validate_upload_meta/_put_object_or_502; seed_data() split into _seed_users + seed_data + _seed_extras; payload initialized in _user_from_jwt
- Security: ALL localStorage token storage removed — auth is purely httpOnly cookies; logout delete_cookie now mirrors set attributes (secure/samesite/httponly); AuthContext bootstrap does a single silent /auth/me (no has_session hard-coupling)
- Upload quota rework: Mongo-backed, only successful uploads count, 100/hour/IP (was in-memory 20/hr counted pre-validation) — back-to-back pytest runs now stable
- Frontend refactors: Home.jsx → 8 section components; Header.jsx → AnnouncementBar/DesktopNav/SearchBar/UserMenu/MobileMenu; ResourceDetail → DetailContent/DetailSidebar/processPayment; FormPage → FormField; Admin loads wrapped in useCallback with proper deps; empty catches now console.warn; marquee composite keys; unique nav testids (nav-<group>-sub-*); singular admin modal labels
- NOT applied (incorrect advice in report): 'is None → == None' — those were correct None identity checks
- Tests: 149/149 pytest twice back-to-back; refactor regression 24/24 frontend flows (report: iteration_6.json)

## Test Credentials
See /app/memory/test_credentials.md (admin@codevora.com / Admin@Codevora2026)

## Prioritized Backlog
- **P0**: None outstanding — core platform functional end to end
- **P1**: Replace footer placeholders ([PHONE NUMBER], [REGISTERED ADDRESS]) with real company details; student dashboard (my internships/courses/certificates); email notifications (Resend); Razorpay payments; shadcn Select/Calendar in inquiry forms
- **P2**: LMS features (modules/lessons/progress/tasks/submissions), forgot/reset password email flow, sitemap.xml + robots.txt + structured data, unique index on slugs, split server.py into routers, lifespan API migration, admin audit logs, hard-delete for certificates

## Next Tasks
1. Collect real company details (name confirmation, contact info, address) and update Footer/legal pages
2. Wire Resend for transactional emails on all form submissions
3. Student dashboard with enrollment progress
