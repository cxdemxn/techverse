"""Operator-only provisioning/password recovery. No demo data required."""
import argparse,getpass
from shared.api.database import *
p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
a=sub.add_parser('create');a.add_argument('--email',required=True);a.add_argument('--name',required=True);a.add_argument('--role',choices=['management_admin','housing_admin','event_creator'],required=True)
r=sub.add_parser('reset-password');r.add_argument('--email',required=True)
args=p.parse_args();init();password=getpass.getpass('New password (at least 12 characters): ')
if len(password)<12:raise SystemExit('Password must contain at least 12 characters')
if password!=getpass.getpass('Confirm password: '):raise SystemExit('Passwords do not match')
with connect() as db:
    if args.command=='create':
        cap={'management_admin':6,'event_creator':5}.get(args.role)
        if cap and db.execute('SELECT count(*) FROM users WHERE role=?',(args.role,)).fetchone()[0]>=cap:raise SystemExit(f'{args.role} is limited to {cap} accounts')
        id=uid('usr');insert(db,'users',dict(id=id,name=args.name,email=args.email.lower(),role=args.role,password_hash=password_hash(password),created_at=now()))
        audit(db,None,'operator.account_created','user',id)
    else:
        user=one(db,'SELECT id FROM users WHERE email=?',(args.email.lower(),))
        if not user:raise SystemExit('Account not found')
        db.execute('UPDATE users SET password_hash=? WHERE id=?',(password_hash(password),user['id']));db.execute('DELETE FROM sessions WHERE user_id=?',(user['id'],));audit(db,None,'operator.password_reset','user',user['id'])
print('Account updated. The operator action was logged; password was not logged.')
