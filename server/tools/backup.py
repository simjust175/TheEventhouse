"""Create a verified backup archive of the database and uploads.

Usage (from server/, with the same TEH_DATABASE / TEH_UPLOADS as the app):
    python tools/backup.py [--out DIR] [--keep N]
Default DIR is <database folder>/backups. --keep N deletes this tool's older archives beyond the newest N.
"""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import db, backup

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--out', type=Path, default=None)
ap.add_argument('--keep', type=int, default=0)
a = ap.parse_args()
if not db.DB_PATH.exists():
    raise SystemExit(f'No database at {db.DB_PATH}. Set TEH_DATABASE to the live database path.')
path = backup.create_backup(a.out or db.DB_PATH.parent / 'backups', a.keep)
print(f'Backup written: {path}')
