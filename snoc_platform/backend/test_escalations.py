"""
Dev helper: prints all escalations and the escalated-only subset from the
service layer.
"""

from database import SessionLocal
from services.snoc_service import get_escalations

db = SessionLocal()
all_esc = get_escalations(db)
print('All escalations:', len(all_esc))
for e in all_esc:
    print(f'  {e["id"]} - {e["status"]} - {e["pos_code"]}')
print()
filtered = get_escalations(db, status=['escalated'])
print('Filtered escalated:', len(filtered))
for e in filtered:
    print(f'  {e["id"]} - {e["status"]} - {e["pos_code"]}')
db.close()