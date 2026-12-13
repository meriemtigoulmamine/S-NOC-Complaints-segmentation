"""
Dev helper: calls the accounts list endpoint over HTTP and prints a snippet.
"""

import requests
url = 'http://localhost:8000/api/accounts/'
resp = requests.get(url)
print('Status:', resp.status_code)
print('Response:', resp.text[:500])