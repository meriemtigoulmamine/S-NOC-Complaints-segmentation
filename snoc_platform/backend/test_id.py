"""
Dev helper: prints escalation ids and related fields from the API.
"""

import requests
url = 'http://localhost:8000/api/accounts/escalate/'
resp = requests.get(url)
print('Status:', resp.status_code)
for e in resp.json():
    print(f'  id={e["id"]} status={e["status"]} email_id={e["email_id"]} pos_code={e["pos_code"]}')