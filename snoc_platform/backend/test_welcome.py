"""
Dev helper: logs in as the seeded admin and calls the chat welcome endpoint.
"""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
# Login with the seeded default admin credentials
r = client.post("/api/auth/login", json={"email": "admin@snoc.dz", "password": "admin123"})
token = r.json()["token"]

# Welcome summary requires a valid Bearer token
r = client.get("/api/chat/welcome", headers={"Authorization": f"Bearer {token}"})
print(f"Status: {r.status_code}")
if r.status_code != 200:
    print(f"Error: {r.text[:500]}")
else:
    data = r.json()
    print(f"Summary: {data['summary'][:100]}...")
    print(f"Events: {data['events']}")
