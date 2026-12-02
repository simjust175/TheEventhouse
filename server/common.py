"""Shared helpers: validation, authentication, audit logging and the website taxonomy."""
from __future__ import annotations
import re, json, hmac, hashlib
from datetime import date
from fastapi import Request, HTTPException
import db
from db import utcnow

# ---------------------------------------------------------------------------
# Website taxonomy. Values are the stable identifiers the public site sends;
# labels are what the owner sees. Keep in step with src/pages/enquiry.html.
# ---------------------------------------------------------------------------
EVENT_TYPES = {  # homepage bar + enquiry form, backward compatible GET values
    'wedding': 'Wedding', 'private': 'Private celebration', 'corporate': 'Corporate or gala', 'other': 'Other',
}
OCCASIONS = {  # optional, more specific occasion inside the full enquiry form
    'wedding': 'Wedding', 'engagement': 'Engagement or proposal', 'birthday': 'Birthday',
    'anniversary': 'Anniversary', 'dinner': 'Private dinner', 'baby-shower': 'Baby shower',
    'mitzvah': 'Bar or Bat Mitzvah', 'corporate': 'Corporate gathering', 'gala': 'Gala',
    'other': 'Something else',
}
GUEST_RANGES = {'under-30': 'Up to 30', '30-80': '30 to 80', '80-150': '80 to 150', '150-plus': '150+'}
SERVICES = {  # labels exactly as approved on the enquiry form
    'planning': 'Event planning', 'design': 'Event design', 'styling': 'Styling & décor',
    'rentals': 'Rentals', 'florals': 'Florals', 'balloons': 'Balloon arrangements',
    'lighting-sound': 'Lighting & sound', 'personalised': 'Personalised items',
    'tableware': 'Premium disposable tableware',
}
LANGUAGES = {'English', 'Deutsch', 'Français', 'Italiano'}
# Catalogue categories shown on collection.html (ids are stable; tabs only appear when items exist).
WEB_CATEGORIES = [
    ('decor', 'Décor'), ('florals', 'Florals'), ('balloons', 'Balloons'), ('tableware', 'Tableware'),
    ('candles', 'Candles & lighting'), ('rentals', 'Rentals'), ('paper', 'Personalised items'),
]
WEB_CATEGORY_IDS = {k for k, _ in WEB_CATEGORIES}


def rows(cursor):
    return [dict(x) for x in cursor.fetchall()]


def one(c, table, id):
    r = c.execute(f'SELECT * FROM {table} WHERE id=?', (id,)).fetchone()
    if not r:
        raise HTTPException(404, f'{table[:-1].title()} not found')
    return dict(r)


def clean(value, limit=250):
    return str(value if value is not None else '').strip()[:limit]


def int_in(value, low=0, high=10 ** 9):
    try:
        if isinstance(value, bool):
            raise ValueError()
        n = int(value)
        if n < low or n > high:
            raise ValueError()
        return n
    except (TypeError, ValueError):
        raise HTTPException(422, 'Invalid numeric value')


def valid_date(value, required=False):
    if not value:
        if required:
            raise HTTPException(422, 'A date is required')
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise HTTPException(422, 'Invalid ISO date')


EMAIL_RE = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+")


def is_email(v: str) -> bool:
    return bool(v) and len(v) <= 254 and bool(EMAIL_RE.fullmatch(v)) and '..' not in v and '.' in v.rsplit('@', 1)[-1]


def email_addr(s):
    v = clean(s, 254).lower()
    if not is_email(v):
        raise HTTPException(422, 'Valid email is required')
    return v


def json_obj(data):
    return data if isinstance(data, dict) else {}


def log(c, user, action, entity, id=None, details=None):
    c.execute('INSERT INTO audit(actor_user_id,action,entity,entity_id,details,created_at) VALUES(?,?,?,?,?,?)',
              (user['id'] if user else None, action, entity, id, json.dumps(details or {}), utcnow()))


def session_user(req: Request):
    """The signed-in user for this request, or None. Does not enforce CSRF."""
    token = req.cookies.get('teh_session', '')
    if not token:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db.connect() as c:
        row = c.execute('''SELECT u.id,u.username,u.role,s.csrf FROM sessions s
                           JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?''',
                        (digest, utcnow())).fetchone()
    return dict(row) if row else None


def same_origin(req: Request, origin: str) -> bool:
    """Compare an Origin header with the host the request was addressed to (scheme-insensitive behind TLS proxies)."""
    host = req.headers.get('host', '')
    return bool(origin) and bool(host) and re.sub(r'^https?://', '', origin.rstrip('/')).lower() == host.lower()


def current_user(req: Request):
    user = session_user(req)
    if not user:
        raise HTTPException(401, 'Sign in required')
    if req.method not in ('GET', 'HEAD', 'OPTIONS'):
        csrf = req.headers.get('x-csrf-token', '')
        if not hmac.compare_digest(csrf, user['csrf']):
            raise HTTPException(403, 'Invalid CSRF token')
        origin = req.headers.get('origin')
        if origin and not same_origin(req, origin):
            raise HTTPException(403, 'Cross-origin writes are not allowed')
    return user
