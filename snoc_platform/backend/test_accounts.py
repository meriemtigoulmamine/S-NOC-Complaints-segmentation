"""
Dev helper: prints all accounts from the service layer.
"""

from database import SessionLocal
from services.snoc_service import get_accounts_with_details

db = SessionLocal()
accounts = get_accounts_with_details(db)
print('Accounts:', len(accounts))
for a in accounts:
    print(f'  {a["pos_code"]} - {a["status"]} - {a["pos_name"]}')
db.close()