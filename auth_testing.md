# Auth Testing Playbook (Emergent Google OAuth)

## Step 1: Create Test User & Session
```bash
mongosh --eval "
use('codevora_db');
var userId = 'user_test' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  id: userId,
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Test User',
  picture: 'https://via.placeholder.com/150',
  role: 'student',
  auth_provider: 'google',
  created_at: new Date().toISOString()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000).toISOString(),
  created_at: new Date().toISOString()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Step 2: Test Backend API
```bash
curl -X GET "$API/api/auth/me" -H "Authorization: Bearer YOUR_SESSION_TOKEN"
# cookie variant
curl -X GET "$API/api/auth/me" -H "Cookie: session_token=YOUR_SESSION_TOKEN"
```

## Step 3: Browser Testing (Playwright)
```python
await page.context.add_cookies([{
    "name": "session_token",
    "value": "YOUR_SESSION_TOKEN",
    "domain": "tech-learning-hub-108.preview.emergentagent.com",
    "path": "/",
    "httpOnly": True,
    "secure": True,
    "sameSite": "None"
}])
await page.goto("https://tech-learning-hub-108.preview.emergentagent.com/")
```

## Quick Debug
```bash
mongosh --eval "
use('codevora_db');
db.users.find().limit(2).pretty();
db.user_sessions.find().limit(2).pretty();
"

# Clean test data
mongosh --eval "
use('codevora_db');
db.users.deleteMany({email: /test\.user\./});
db.user_sessions.deleteMany({session_token: /test_session/});
"
```

## Checklist
- User document has user_id field (custom, MongoDB _id never exposed)
- Session user_id matches user's user_id exactly
- All queries use {"_id": 0} projection
- API returns user data (not 401/404)
- Callback detection uses useLocation().hash, not window.location.hash
- /auth/me checks cookie session_token FIRST, then Authorization Bearer (session token or JWT)

## Success Indicators
- /api/auth/me returns user data with session_token cookie or Bearer session token
- Site loads with user authenticated (no redirect to login)
- Logout endpoint clears session + cookie

---

# Email & Password Auth Testing (JWT)

## Step 1: MongoDB Verification
```bash
mongosh --eval "
use('codevora_db');
db.users.find({role: 'admin'}).pretty();
db.users.findOne({role: 'admin'}, {password: 1});
db.users.getIndexes();
db.login_attempts.getIndexes();
"
```
Verify: bcrypt hash starts with `$2b$`, unique index on users.email, index on login_attempts.identifier.

## Step 2: API Testing
```bash
API=https://tech-learning-hub-108.preview.emergentagent.com
# Login -> sets access_token + refresh_token httpOnly cookies, returns {token, user}
curl -c /tmp/cj.txt -X POST $API/api/auth/login -H "Content-Type: application/json" -d '{"email":"javedjunaid357@gmail.com","password":"Admin@Codevora2026"}'
cat /tmp/cj.txt
# /me via cookie
curl -b /tmp/cj.txt $API/api/auth/me
# /me via Bearer access token
curl $API/api/auth/me -H "Authorization: Bearer <access token from login response>"
# Refresh (uses refresh_token cookie) -> new access token
curl -b /tmp/cj.txt -c /tmp/cj.txt -X POST $API/api/auth/refresh
# Forgot password (link logged to backend console; check: tail -n 50 /var/log/supervisor/backend.*.log | grep 'PASSWORD RESET')
curl -X POST $API/api/auth/forgot-password -H "Content-Type: application/json" -d '{"email":"javedjunaid357@gmail.com"}'
# Get token from DB then reset
mongosh --eval "use('codevora_db'); print(db.password_reset_tokens.findOne({used:false}, {sort:{created_at:-1}}).token)"
curl -X POST $API/api/auth/reset-password -H "Content-Type: application/json" -d '{"token":"<token>","password":"Admin@Codevora2026"}'
# Lockout: 5 failed logins -> 6th returns 429 (note: ingress may split source IPs, test via localhost:8001 for deterministic behavior)
for i in 1 2 3 4 5 6; do curl -s -o /dev/null -w "%{http_code} " -X POST http://localhost:8001/api/auth/login -H "Content-Type: application/json" -d '{"email":"lockout-test@example.com","password":"wrong"}'; done
# Cleanup
mongosh --eval "use('codevora_db'); db.login_attempts.deleteMany({identifier: /lockout-test/})"
```

## Frontend
- /login: email+password form, "Forgot password?" link, Google button
- /forgot-password: email input -> success state (forgot-success testid)
- /reset-password?token=...: new password form (reset-submit) -> success (reset-success)
- After login, header shows avatar/name/logout (header-user-menu)
- api.js response interceptor silently refreshes expired access tokens via /auth/refresh
