"""Test password protection"""
import sys; sys.path.insert(0, '.')
from fastapi.testclient import TestClient
from backend.api.main import app
client = TestClient(app)

# Wrong password
r = client.post('/api/data/verify-edit-password', data={'password': 'wrong'})
print(f'Wrong password: {r.status_code}')

# Correct password
r2 = client.post('/api/data/verify-edit-password', data={'password': 'admin123'})
d2 = r2.json()
print(f'Correct password: {d2["status"]}, token={d2["token"][:8]}...')

# Check valid token
r3 = client.post('/api/data/check-edit-token', data={'token': d2['token']})
print(f'Token valid: {r3.json()["valid"]}')

# Check invalid token
r4 = client.post('/api/data/check-edit-token', data={'token': 'invalid'})
print(f'Invalid token: {r4.json()["valid"]}')
