"""
Dev helper: checks how the frontend's axios query-param serialization maps to
FastAPI list query parameters for the escalations status filter.
"""

import requests

# Test how frontend axios would send it
url = 'http://localhost:8000/api/accounts/escalate/'

# This is how axios sends array params by default
print("Test 1: params={'status': ['escalated']}")
r = requests.get(url, params={'status': ['escalated']})
print(f"  URL: {r.url}")
print(f"  Count: {len(r.json())}")

# This is what FastAPI expects for list query params
print("\nTest 2: params={'status': 'escalated'} (single value)")
r = requests.get(url, params={'status': 'escalated'})
print(f"  URL: {r.url}")
print(f"  Count: {len(r.json())}")

# Multiple values
print("\nTest 3: params={'status': ['escalated', 'in_review']}")
r = requests.get(url, params={'status': ['escalated', 'in_review']})
print(f"  URL: {r.url}")
print(f"  Count: {len(r.json())}")