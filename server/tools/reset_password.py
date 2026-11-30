"""Change an existing owner's password and revoke all their active sessions."""
import sys, getpass
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from db import connect, hash_password

name=input('Existing username [owner]: ').strip() or 'owner'
first=getpass.getpass('New password (at least 12 characters): ')
confirm=getpass.getpass('Repeat new password: ')
if len(first)<12 or first!=confirm:raise SystemExit('Password is too short or does not match.')
salt,digest=hash_password(first)
with connect() as c:
    row=c.execute('SELECT id FROM users WHERE username=?',(name,)).fetchone()
    if not row:raise SystemExit('User not found.')
    c.execute('BEGIN IMMEDIATE')
    c.execute('UPDATE users SET password_salt=?,password_hash=? WHERE id=?',(salt,digest,row['id']))
    c.execute('DELETE FROM sessions WHERE user_id=?',(row['id'],))
    c.execute('COMMIT')
print('Password changed and existing sessions revoked.')
