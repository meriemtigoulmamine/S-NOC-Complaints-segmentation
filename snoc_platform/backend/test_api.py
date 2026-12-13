"""
Dev helper: exercises the escalations list API with and without status filters
over HTTP against a running backend.
"""

import requests

# Test the API
try:
    # Test without filter
    r = requests.get('http://localhost:8000/api/accounts/escalate/')
    print('No filter:', len(r.json()), 'items')
    for e in r.json():
        print(f'  {e["status"]}')
    print()
    # Test with filter
    r = requests.get('http://localhost:8000/api/accounts/escalate/', params={'status': 'escalated'})
    print('Filter escalated:', len(r.json()), 'items')
    for e in r.json():
        print(f'  {e["status"]}')
    print()
    # Test with multiple
    r = requests.get('http://localhost:8000/api/accounts/escalate/', params={'status': ['escalated', 'in_review']})
    print('Filter escalated+in_review:', len(r.json()), 'items')
    for e in r.json():
        print(f'  {e["status"]}')
except Exception as ex:
    print('Error:', ex)