"""
Single VPN test — sends one email to the ingester.
Run on the VPS:
    python tests/send_test_emails/test_vpn_single.py

Expected: HTTP 200 with {"email_id": "...", "detail": "Email ingested successfully."}
"""

import json
import urllib.request
import urllib.error

# Local ingester endpoint and the (whitelisted) sender used for the test.
INGESTER_URL = "http://localhost:8000/ingest"
SENDER = "missouni23@gmail.com"
POS_CODE = "00000001"
POS_NAME = "GSM Test Boutique"

# Payload mirrors what the ingester expects: requester_email, subject, body.
payload = {
    "requester_email": SENDER,
    "subject": f"Demande de cr\u00e9ation VPN SNOC - POS {POS_CODE}",
    "body": (
        f"Bonjour,\n\n"
        f"Je sollicite la cr\u00e9ation d'un acc\u00e8s VPN SNOC "
        f"pour le point de vente suivant :\n"
        f"Code POS : {POS_CODE}\n"
        f"Nom du POS : {POS_NAME}\n"
        f"R\u00e9gion : Ouest\n\n"
        f"Merci de bien vouloir proc\u00e9der \u00e0 la cr\u00e9ation."
    ),
}

data = json.dumps(payload).encode("utf-8")
# Build a POST request with a JSON content type for the ingester.
req = urllib.request.Request(
    INGESTER_URL,
    data=data,
    headers={"Content-Type": "application/json"},
    method="POST",
)

try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        # On success the ingester returns {"email_id": "...", "detail": "Email ingested successfully."}
        result = json.loads(resp.read().decode("utf-8"))
        print(f"SUCCESS — email_id: {result['email_id']}")
        print(f"Response: {json.dumps(result, indent=2)}")
except urllib.error.HTTPError as e:
    print(f"HTTP {e.code}: {e.read().decode('utf-8')}")
except Exception as e:
    print(f"ERROR: {e}")
