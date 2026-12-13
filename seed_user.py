"""
Seed the SNOC backend database with an initial admin user (admin@snoc.dz).

Idempotent: skips creation if the user already exists.  Run from the repo
root so the backend package is importable.
"""
import sys, bcrypt, uuid
# Make the backend package importable from the repository root.
sys.path.insert(0, 'snoc_platform/backend')
from database import SessionLocal, engine, Base
from models import User
from datetime import datetime, timezone

# Create any missing tables before querying (idempotent).
Base.metadata.create_all(bind=engine)
# One session for the whole script; released in the finally block.
db = SessionLocal()
try:
    # Bail out early if the admin user was already seeded.
    existing = db.query(User).filter(User.email == 'admin@snoc.dz').first()
    if existing:
        print(f'User already exists: {existing.email} ({existing.role})')
    else:
        # Hash the plaintext password with bcrypt — only the hash is stored.
        pw_hash = bcrypt.hashpw(b'admin123', bcrypt.gensalt()).decode()
        user = User(
            id=uuid.uuid4(),
            email='admin@snoc.dz',
            password_hash=pw_hash,
            name='Admin SNOC',
            role='admin',
            created_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.commit()
        print('Created user: admin@snoc.dz / admin123')
    # Confirm the resulting user count in the database.
    print(f'Total users: {db.query(User).count()}')
finally:
    # Always release the session, even on error.
    db.close()
