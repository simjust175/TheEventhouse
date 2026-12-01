"""Deployment-sensitive behaviour in one place: production mode, client IPs behind proxies, cookies and storage.

Production mode (TEH_ENV=production) refuses to start with a configuration that would silently lose data or
weaken the admin: no explicit secret key, demo data switched on, or a database that is not on a mounted
persistent disk. See docs/09_DEPLOYMENT_RENDER.md.
"""
from __future__ import annotations
import os
from pathlib import Path
from fastapi import Request
import db


def is_production() -> bool:
    return os.environ.get('TEH_ENV', '').strip().lower() == 'production'


def secure_cookies(req: Request) -> bool:
    return is_production() or req.url.scheme == 'https' or os.environ.get('TEH_SECURE_COOKIES', '0') == '1'


def proxy_hops() -> int:
    """How many trusted proxies append to X-Forwarded-For in front of the app (0 = use the socket address).

    TEH_TRUST_PROXY=1 means exactly one proxy (e.g. Render's edge) appends the address it saw. The client's own
    X-Forwarded-For value is never trusted: the address is read that many entries from the *right*."""
    v = os.environ.get('TEH_TRUST_PROXY', '0').strip()
    return int(v) if v.isdigit() and int(v) <= 5 else 0


def client_ip(req: Request) -> str:
    header = os.environ.get('TEH_CLIENT_IP_HEADER', '').strip().lower()
    if header:  # a single-value header set by the edge, e.g. CF-Connecting-IP
        v = req.headers.get(header, '').strip()
        if v:
            return v[:64]
    ip = req.client.host if req.client else 'unknown'
    hops = proxy_hops()
    if hops:
        parts = [p.strip() for p in req.headers.get('x-forwarded-for', '').split(',') if p.strip()]
        if len(parts) >= hops:
            ip = parts[-hops]
    return ip[:64]


def _mount_point(path: Path) -> Path:
    p = path.resolve()
    while not os.path.ismount(p) and p.parent != p:
        p = p.parent
    return p


def storage_status() -> dict:
    """Where data lives and whether it sits on its own mounted volume (a persistent disk) rather than the app's disk."""
    data = db.DB_PATH.resolve()
    uploads = Path(os.environ.get('TEH_UPLOADS', str(data.parent / 'uploads'))).resolve()
    data_mount, app_mount = _mount_point(data.parent), _mount_point(db.ROOT)
    return {'database': str(data), 'uploads': str(uploads),
            'separate_volume': data_mount != app_mount and data_mount != Path(data_mount.anchor),
            'mount_point': str(data_mount)}


def configuration_problems() -> list[str]:
    """Release gates checked at startup in production. An empty list means the configuration is acceptable."""
    if not is_production():
        return []
    problems = []
    if len(os.environ.get('TEH_SECRET_KEY', '')) < 32:
        problems.append('TEH_SECRET_KEY must be set to at least 32 random characters.')
    if os.environ.get('TEH_SEED_DEMO', '0') == '1':
        problems.append('TEH_SEED_DEMO must be 0 in production.')
    if not os.environ.get('TEH_DATABASE'):
        problems.append('TEH_DATABASE must point at the persistent disk (e.g. /var/data/admin.sqlite3).')
    elif os.environ.get('TEH_ALLOW_UNMOUNTED_DATA', '0') != '1' and not storage_status()['separate_volume']:
        problems.append('The database folder is not on a mounted persistent disk; data would be lost on redeploy. '
                        'Attach a disk at its folder or set TEH_ALLOW_UNMOUNTED_DATA=1 for a throwaway staging copy.')
    return problems


def check_startup():
    problems = configuration_problems()
    if problems:
        raise RuntimeError('Refusing to start in production:\n- ' + '\n- '.join(problems))
