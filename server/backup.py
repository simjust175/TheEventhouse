"""Consistent backups and verified restores of the database and uploaded images.

A backup is one .tar.gz holding
  admin.sqlite3   made with SQLite's online backup API (safe while the app is running, WAL included)
  uploads/...     every uploaded original and website copy
  manifest.json   creation time, schema version, record counts and a SHA-256 per file

Restores verify the manifest and run PRAGMA integrity_check before touching live data, and always take a
safety backup of the current data first. Stop the app (or use a fresh path) before restoring.
CLI: tools/backup.py and tools/restore.py.
"""
from __future__ import annotations
import io, os, json, shutil, sqlite3, tarfile, hashlib, tempfile
from datetime import datetime, timezone
from pathlib import Path
import db

PREFIX = 'event-house-backup-'
COUNTED = ('enquiries', 'enquiry_items', 'contacts', 'quotes', 'inventory', 'media', 'catalogue_publications')


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def _snapshot_db(dest: Path):
    src = sqlite3.connect(str(db.DB_PATH))
    out = sqlite3.connect(str(dest))
    try:
        src.backup(out)
    finally:
        out.close(); src.close()
    chk = sqlite3.connect(str(dest))
    try:
        ok = chk.execute('PRAGMA integrity_check').fetchone()[0]
        counts = {t: chk.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in COUNTED
                  if chk.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()}
        version = chk.execute('PRAGMA user_version').fetchone()[0]
    finally:
        chk.close()
    if ok != 'ok':
        raise RuntimeError(f'Integrity check failed on the backup copy: {ok}')
    return counts, version


def write_backup(fileobj) -> dict:
    """Write a backup archive to an open binary file object; returns the manifest."""
    uploads = db.uploads_dir()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'admin.sqlite3'
        counts, version = _snapshot_db(copy)
        files = {'admin.sqlite3': _sha(copy)}
        upload_files = sorted(p for p in uploads.rglob('*') if p.is_file())
        for p in upload_files:
            files['uploads/' + p.relative_to(uploads).as_posix()] = _sha(p)
        manifest = {'app': 'event-house', 'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    'schema_version': version, 'counts': counts, 'files': files}
        with tarfile.open(fileobj=fileobj, mode='w:gz') as tar:
            data = json.dumps(manifest, indent=2).encode()
            info = tarfile.TarInfo('manifest.json'); info.size = len(data); info.mtime = int(datetime.now().timestamp())
            tar.addfile(info, io.BytesIO(data))
            tar.add(copy, arcname='admin.sqlite3')
            for p in upload_files:
                tar.add(p, arcname='uploads/' + p.relative_to(uploads).as_posix())
    return manifest


def create_backup(out_dir: Path, keep: int = 0) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    name = PREFIX + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '.tar.gz'
    path = out_dir / name
    tmp = path.with_suffix('.partial')
    with open(tmp, 'wb') as f:
        write_backup(f)
    tmp.replace(path)
    if keep > 0:  # rotate only this tool's own archives
        mine = sorted(out_dir.glob(PREFIX + '*.tar.gz'))
        for old in mine[:-keep]:
            old.unlink()
    return path


def verify(archive: Path, workdir: Path) -> dict:
    """Extract into workdir, check every file against the manifest and the database integrity. Returns the manifest."""
    with tarfile.open(archive, 'r:gz') as tar:
        for m in tar.getmembers():
            name = m.name
            if not (m.isfile() or m.isdir()) or name.startswith(('/', '\\')) or '..' in Path(name).parts:
                raise RuntimeError(f'Unsafe entry in archive: {name}')
        tar.extractall(workdir, filter='data')
    manifest = json.loads((workdir / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('app') != 'event-house':
        raise RuntimeError('Not an Event House backup')
    for rel, digest in manifest['files'].items():
        p = workdir / rel
        if not p.is_file() or _sha(p) != digest:
            raise RuntimeError(f'Checksum mismatch or missing file: {rel}')
    chk = sqlite3.connect(str(workdir / 'admin.sqlite3'))
    try:
        if chk.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Database in the backup failed its integrity check')
    finally:
        chk.close()
    return manifest


def restore_backup(archive: Path, force: bool = False, safety_dir: Path | None = None) -> dict:
    """Replace the current database and uploads with a verified backup. Returns {'manifest', 'safety_backup'}."""
    target, uploads = db.DB_PATH, Path(os.environ.get('TEH_UPLOADS', str(db.DB_PATH.parent / 'uploads')))
    has_data = target.exists() and target.stat().st_size > 0
    if has_data and not force:
        raise RuntimeError(f'{target} already exists. Re-run with --force to replace it (a safety backup is taken first).')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        manifest = verify(archive, work)
        safety = create_backup(safety_dir or target.parent / 'backups') if has_data else None
        target.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ('-wal', '-shm'):
            side = Path(str(target) + suffix)
            if side.exists():
                side.unlink()
        shutil.copyfile(work / 'admin.sqlite3', target)
        if uploads.exists():
            shutil.rmtree(uploads)
        if (work / 'uploads').is_dir():
            shutil.copytree(work / 'uploads', uploads)
        else:
            uploads.mkdir(parents=True, exist_ok=True)
    return {'manifest': manifest, 'safety_backup': str(safety) if safety else None}


PENDING = 'restore-pending.tar.gz'


def stage_restore(archive: Path) -> Path:
    """Verify an archive now and place it next to the database; the app applies it at its next start (before the
    database is opened), taking a safety backup first. For hosts where the app cannot be stopped from a shell."""
    with tempfile.TemporaryDirectory() as tmp:
        verify(archive, Path(tmp))
    dest = db.DB_PATH.parent / PENDING
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(archive, dest)
    return dest


def apply_pending_restore() -> dict | None:
    """Called at startup. Applies and then archives a staged restore; a bad archive is set aside, never half-applied."""
    pending = db.DB_PATH.parent / PENDING
    if not pending.is_file():
        return None
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    try:
        result = restore_backup(pending, force=True)
    except Exception:
        pending.replace(pending.with_name(f'restore-rejected-{stamp}.tar.gz'))
        raise
    pending.replace(pending.with_name(f'restore-applied-{stamp}.tar.gz'))
    return result
