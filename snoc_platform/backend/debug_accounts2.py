"""
Dev helper: prints accounts by calling the router's list_accounts endpoint
function directly (no HTTP server needed).
"""

from database import SessionLocal
from routers.accounts import list_accounts

db = SessionLocal()
try:
    result = list_accounts(db)
    print("Success:", len(result))
    for r in result:
        print(f"  {r.pos_code} - {r.status}")
except Exception as e:
    import traceback
    traceback.print_exc()
finally:
    db.close()