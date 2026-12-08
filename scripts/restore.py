"""Restore a backup into a NEW empty data directory. Never overwrite live records."""
import argparse, sqlite3, tarfile
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('backup',type=Path);parser.add_argument('destination',type=Path);args=parser.parse_args()
if args.destination.exists() and any(args.destination.iterdir()):raise SystemExit('Destination must be empty. Stop the app and restore to a new directory.')
args.destination.mkdir(parents=True,exist_ok=True)
with tarfile.open(args.backup) as archive:
    for member in archive.getmembers():
        if member.issym() or member.islnk() or not (args.destination/member.name).resolve().is_relative_to(args.destination.resolve()):raise SystemExit('Unsafe archive entry')
    archive.extractall(args.destination,filter='data')
with sqlite3.connect(args.destination/'techverse.sqlite3') as db:
    result=db.execute('PRAGMA integrity_check').fetchone()[0]
    if result!='ok':raise SystemExit(f'Database integrity check failed: {result}')
    if db.execute('PRAGMA foreign_key_check').fetchall():raise SystemExit('Foreign key integrity check failed')
print(f'Restore verified: {args.destination}. Point TECHVERSE_DATA_DIR to this directory after stopping the app.')
