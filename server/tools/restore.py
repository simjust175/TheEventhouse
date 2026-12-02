"""Restore a backup archive made by tools/backup.py (or the admin's backup download).

Stop the app first. Usage (from server/, with the target TEH_DATABASE / TEH_UPLOADS):
    python tools/restore.py ARCHIVE [--verify-only] [--force]
--verify-only  checks checksums and database integrity without changing anything.
--force        replaces existing data; a safety backup of the current data is written first.
--on-next-start  verifies now and stages the archive; the app applies it when it next starts
                 (use this on hosts such as Render where the running app cannot be stopped from its shell).
"""
import sys, argparse, tempfile, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backup

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('archive', type=Path)
ap.add_argument('--verify-only', action='store_true')
ap.add_argument('--force', action='store_true')
ap.add_argument('--on-next-start', action='store_true')
a = ap.parse_args()
try:
    if a.on_next_start:
        print('Verified and staged:', backup.stage_restore(a.archive), '- restart the service to apply it.')
    elif a.verify_only:
        with tempfile.TemporaryDirectory() as tmp:
            m = backup.verify(a.archive, Path(tmp))
        print('Backup verified:', json.dumps({k: m[k] for k in ('created_at', 'schema_version', 'counts')}))
    else:
        r = backup.restore_backup(a.archive, force=a.force)
        print('Restored backup from', r['manifest']['created_at'], json.dumps(r['manifest']['counts']))
        if r['safety_backup']:
            print('Previous data saved to', r['safety_backup'])
except RuntimeError as e:
    raise SystemExit(f'Restore refused: {e}')
