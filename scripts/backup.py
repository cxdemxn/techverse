"""Consistent SQLite online backup plus private files. Run from repository root."""
import argparse, json, sqlite3, tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from shared.api.database import connect, DATA, now
parser=argparse.ArgumentParser(); parser.add_argument('destination',type=Path);args=parser.parse_args()
args.destination.parent.mkdir(parents=True,exist_ok=True)
with TemporaryDirectory() as temp:
    temp=Path(temp)
    with connect() as source, sqlite3.connect(temp/'techverse.sqlite3') as target: source.backup(target)
    (temp/'manifest.json').write_text(json.dumps({'created_at':now(),'format':1}))
    with tarfile.open(args.destination,'w:gz') as archive:
        archive.add(temp/'techverse.sqlite3',arcname='techverse.sqlite3');archive.add(temp/'manifest.json',arcname='manifest.json')
        if (DATA/'files').exists():archive.add(DATA/'files',arcname='files')
args.destination.chmod(0o600)
print(f'Backup written to {args.destination}')
