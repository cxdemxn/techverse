import os, sqlite3, uuid, hashlib, secrets, hmac
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('TECHVERSE_DATA_DIR', ROOT / 'shared' / 'data'))
def now(): return datetime.now(timezone.utc).isoformat()
def uid(prefix): return prefix + '-' + uuid.uuid4().hex[:12]
def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / 'techverse.sqlite3', timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA journal_mode=WAL')
    return db
def init():
    with connect() as db: db.executescript((Path(__file__).parent / 'schema.sql').read_text())
def password_hash(password):
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return f'scrypt${salt}${digest}'
def verify_password(password, stored):
    try:
        _, salt, digest = stored.split('$')
        return hmac.compare_digest(hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex(), digest)
    except (ValueError, TypeError): return False
def rows(db, sql, args=()): return [dict(r) for r in db.execute(sql,args).fetchall()]
def one(db, sql, args=()):
    row = db.execute(sql,args).fetchone()
    return dict(row) if row else None
def insert(db, table, record):
    db.execute(f"INSERT INTO {table} ({','.join(record)}) VALUES ({','.join('?' for _ in record)})",tuple(record.values()))
def audit(db, actor, action, kind, object_id, details='{}'):
    insert(db,'audit_logs',dict(actor_id=actor, action=action, object_type=kind, object_id=object_id, details=details, created_at=now()))
