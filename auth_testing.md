# CreatorPay Auth Testing Playbook

This is the canonical Emergent Auth-Gated app testing playbook applied to CreatorPay.

## Test User & Session (MongoDB)
```bash
mongosh --eval "
use('test_database');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Test Creator',
  picture: 'https://via.placeholder.com/150',
  business_name: 'Test Studio',
  country: 'US',
  kyc_status: 'verified',
  default_currency: 'USD',
  created_at: new Date().toISOString()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000).toISOString(),
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Test API
```bash
API_URL=$(grep REACT_APP_BACKEND_URL /app/frontend/.env | cut -d '=' -f2)
curl -X GET "$API_URL/api/auth/me" -H "Authorization: Bearer $SESSION_TOKEN"
curl -X GET "$API_URL/api/dashboard" -H "Authorization: Bearer $SESSION_TOKEN"
curl -X POST "$API_URL/api/invoices" -H "Content-Type: application/json" -H "Authorization: Bearer $SESSION_TOKEN" -d '{"client_name":"Acme","client_email":"a@b.co","items":[{"description":"Sponsorship","quantity":1,"unit_price":1500}]}'
```

## Browser Testing (Playwright)
```python
await page.context.add_cookies([{
    "name": "session_token",
    "value": SESSION_TOKEN,
    "domain": HOST_DOMAIN,
    "path": "/",
    "httpOnly": True,
    "secure": True,
    "sameSite": "None"
}])
await page.goto(APP_URL + "/dashboard")
```

## Checklist
- user_id is custom UUID (string), MongoDB _id is internal only
- All queries use `{"_id": 0}` projection
- session_token cookie set with secure=true, samesite=none, path=/
- /api/auth/me returns user on valid token, 401 otherwise
