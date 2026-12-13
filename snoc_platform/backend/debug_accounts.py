"""
Dev helper: prints accounts from the service layer (get_accounts_with_details)
with a full traceback on failure.
"""

import traceback
from database import SessionLocal
from services.snoc_service import get_accounts_with_details

db = SessionLocal()
try:
    result = get_accounts_with_details(db)
    print("Success:", len(result))
    for r in result:
        print(f"  {r['pos_code']} - {r['status']}")
except Exception as e:
    # Print the full stack trace so the root cause is visible in the console
    traceback.print_exc()
finally:
    db.close()