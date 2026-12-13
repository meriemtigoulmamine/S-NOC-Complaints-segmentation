"""
One-off script: overwrite the admin user's password hash with a deliberately
invalid value so the stored credentials can no longer be used to log in.
"""
import psycopg2

# Direct connection to the Supabase pooled PostgreSQL endpoint (hardcoded).
conn = psycopg2.connect('postgresql://postgres.vhqgbrrgulivxvpblefo:snoc-inbox23@aws-0-eu-west-1.pooler.supabase.com:6543/postgres')
cur = conn.cursor()
# Replace the bcrypt hash for admin@snoc.dz with an invalid hash.
cur.execute("UPDATE users SET password_hash = '$2b$12$invalidhash' WHERE email = 'admin@snoc.dz'")
# psycopg2 is not in autocommit mode here — commit explicitly.
conn.commit()
print('Updated admin password hash to invalid hash')
cur.close()
conn.close()