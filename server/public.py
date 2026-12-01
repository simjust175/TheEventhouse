"""Public, unauthenticated endpoints used by the website: enquiry intake, live catalogue and catalogue media.

Design rules (see docs/07_ACCEPTANCE_BUILD.md):
- A success response is only sent after the enquiry and its basket lines are committed to the database.
- Retries are safe: the browser sends one Idempotency-Key per enquiry; a replay returns the original reference.
- Suspected spam is quarantined (stored, hidden from the main list), never silently discarded.
- No raw IP addresses are stored; rate limiting uses a keyed hash.
- Intake is closed unless TEH_PUBLIC_INTAKE=1 is set explicitly (fail closed).
- Each saved, non-quarantined enquiry gets exactly one owner alert record (see notify.py).
"""
from __future__ import annotations
import os, re, json, time, hmac, hashlib, secrets, sqlite3, unicodedata
from datetime import date, timedelta
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response, FileResponse
from starlette.background import BackgroundTask
import db
import notify, runtime
from db import utcnow
from common import (EVENT_TYPES, OCCASIONS, GUEST_RANGES, SERVICES, LANGUAGES, is_email, same_origin, session_user)

router = APIRouter()
MAX_BODY = 64 * 1024
IDEMPOTENCY_RE = re.compile(r'^[A-Za-z0-9-]{16,80}$')
PRODUCT_ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
PHONE_RE = re.compile(r'^[0-9+()./\s-]{5,40}$')
MEDIA_RE = re.compile(r'^([a-f0-9]{30})(-sm)?\.webp$')
CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
NO_STORE = {'Cache-Control': 'no-store'}


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def allowed_origins():
    return {o.strip().rstrip('/') for o in os.environ.get('TEH_PUBLIC_ORIGINS', '').split(',') if o.strip()}


def origin_allowed(req: Request) -> bool:
    origin = req.headers.get('origin', '')
    return bool(origin) and (same_origin(req, origin) or origin.rstrip('/') in allowed_origins())


def fail(status, code, detail, errors=None):
    body = {'ok': False, 'code': code, 'detail': detail}
    if errors:
        body['errors'] = errors
    return JSONResponse(body, status_code=status, headers=NO_STORE)


def text(value, limit, multiline=False):
    s = unicodedata.normalize('NFC', str(value if value is not None else ''))
    s = CONTROL_RE.sub('', s)
    if not multiline:
        s = re.sub(r'\s+', ' ', s)
    return s.strip()[:limit]


def client_hash(req: Request, key: bytes) -> str:
    ip = runtime.client_ip(req)
    return hmac.new(key, ('ip:' + ip).encode(), hashlib.sha256).hexdigest()[:32]


def sign(key: bytes, ts: int) -> str:
    return hmac.new(key, f'enquiry-form.{ts}'.encode(), hashlib.sha256).hexdigest()[:40]


def token_age(key: bytes, token) -> float | None:
    """Seconds since the form token was issued, or None when it is missing, forged or older than a day."""
    if not isinstance(token, str) or '.' not in token:
        return None
    ts, sig = token.split('.', 1)
    if not ts.isdigit() or not hmac.compare_digest(sig, sign(key, int(ts))):
        return None
    age = time.time() - int(ts)
    return age if -5 <= age <= 86400 else None


@router.get('/api/public/enquiry-token')
def enquiry_token():
    with db.connect() as c:
        key = db.secret_key(c)
    ts = int(time.time())
    return JSONResponse({'token': f'{ts}.{sign(key, ts)}', 'intake_enabled': intake_enabled()}, headers=NO_STORE)


def intake_enabled():
    """Fail closed: only an explicit TEH_PUBLIC_INTAKE=1 opens the public form."""
    return os.environ.get('TEH_PUBLIC_INTAKE', '0').strip() == '1'


def validate(d: dict):
    """Return (clean_data, errors). Field names match the website form."""
    e, out = {}, {}
    out['name'] = text(d.get('name'), 100)
    if len(out['name']) < 2:
        e['name'] = 'Please tell us your name.'
    email = text(d.get('email'), 254).lower()
    if not is_email(email):
        e['email'] = 'Please enter a valid email address.'
    out['email'] = email
    phone = text(d.get('phone'), 40)
    if phone and not PHONE_RE.fullmatch(phone):
        e['phone'] = 'Please enter a valid telephone number, or leave it empty.'
    out['phone'] = phone
    t = text(d.get('type') or 'other', 20)
    if t not in EVENT_TYPES:
        e['type'] = 'Please choose an occasion.'
    out['event_type'] = EVENT_TYPES.get(t, 'Other')
    occ = text(d.get('occasion'), 30)
    if occ and occ not in OCCASIONS:
        e['occasion'] = 'Please choose an occasion from the list.'
    out['occasion'] = OCCASIONS.get(occ, '')
    raw_date = text(d.get('date'), 10)
    out['event_date'] = None
    if raw_date:
        try:
            when = date.fromisoformat(raw_date)
            today = date.today()
            if when < today - timedelta(days=1):
                e['date'] = 'Please choose a date in the future.'
            elif when > today + timedelta(days=366 * 6):
                e['date'] = 'Please choose a date within the next few years.'
            else:
                out['event_date'] = when.isoformat()
        except ValueError:
            e['date'] = 'Please choose a valid date.'
    g = text(d.get('guests'), 20)
    if g and g not in GUEST_RANGES:
        e['guests'] = 'Please choose a guest range.'
    out['guest_range'] = GUEST_RANGES.get(g, '')
    out['location'] = text(d.get('place'), 150)
    services = d.get('services') or []
    if not isinstance(services, list) or any(not isinstance(s, str) or s not in SERVICES for s in services):
        e['services'] = 'Please choose services from the list.'
        services = []
    out['services'] = [SERVICES[s] for s in dict.fromkeys(services)]
    lang = text(d.get('lang') or 'English', 20)
    if lang not in LANGUAGES:
        e['lang'] = 'Please choose a language from the list.'
    out['language'] = lang if lang in LANGUAGES else ''
    out['message'] = text(d.get('message'), 3000, multiline=True)
    if d.get('consent') is not True:
        e['consent'] = 'Please confirm we may use these details to reply to you.'
    out['privacy_version'] = text(d.get('privacy_version'), 40)
    items = d.get('items') or []
    merged = {}
    if not isinstance(items, list) or len(items) > 60:
        e['items'] = 'Your selection could not be read. Please review it and try again.'
        items = []
    for it in items:
        if not isinstance(it, dict):
            e['items'] = 'Your selection could not be read. Please review it and try again.'
            break
        pid = text(it.get('id'), 64)
        qty = it.get('qty')
        if not PRODUCT_ID_RE.fullmatch(pid) or isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 999:
            e['items'] = 'One of the pieces in your selection is not valid. Please review quantities and try again.'
            break
        row = merged.setdefault(pid, {'product_id': pid, 'name': text(it.get('name'), 120) or pid,
                                      'category': text(it.get('cat'), 40), 'note': text(it.get('note'), 120), 'quantity': 0})
        row['quantity'] = min(999, row['quantity'] + qty)
    out['items'] = list(merged.values())
    return out, e


def payload_hash(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def new_reference(c):
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    prefix = 'EH-' + date.today().strftime('%y%m') + '-'
    for _ in range(20):
        ref = prefix + ''.join(secrets.choice(alphabet) for _ in range(5))
        if not c.execute('SELECT 1 FROM enquiries WHERE reference=?', (ref,)).fetchone():
            return ref
    raise RuntimeError('Could not allocate a reference')


def replay(row):
    return JSONResponse({'ok': True, 'reference': row['reference'], 'received_at': row['created_at'], 'replayed': True},
                        status_code=200, headers=NO_STORE)


@router.post('/api/public/enquiries')
async def public_enquiry(req: Request):
    if not intake_enabled():
        return fail(503, 'intake_disabled', 'Online enquiries are temporarily unavailable. Please try again later.')
    if not origin_allowed(req):
        return fail(403, 'origin', 'This form can only be submitted from The Event House website.')
    if 'application/json' not in req.headers.get('content-type', ''):
        return fail(415, 'content_type', 'Unsupported request format.')
    try:
        declared = int(req.headers.get('content-length') or 0)
    except ValueError:
        declared = 0
    if declared > MAX_BODY:
        return fail(413, 'too_large', 'Your enquiry is too long. Please shorten your message.')
    body = await req.body()
    if len(body) > MAX_BODY:
        return fail(413, 'too_large', 'Your enquiry is too long. Please shorten your message.')
    try:
        d = json.loads(body)
        if not isinstance(d, dict):
            raise ValueError()
    except ValueError:
        return fail(400, 'bad_json', 'Your enquiry could not be read. Please try again.')
    key_value = req.headers.get('idempotency-key') or d.get('idempotency_key') or ''
    if not isinstance(key_value, str) or not IDEMPOTENCY_RE.fullmatch(key_value):
        return fail(400, 'idempotency', 'Your enquiry could not be read. Please reload the page and try again.')
    data, errors = validate(d)
    if errors:
        return fail(422, 'validation', 'Please check the highlighted fields.', errors)
    phash = payload_hash(data)

    with db.connect() as c:
        key = db.secret_key(c)
        prior = c.execute('SELECT reference,created_at,payload_hash FROM enquiries WHERE idempotency_key=?', (key_value,)).fetchone()
        if prior:
            if prior['payload_hash'] == phash:
                return replay(prior)
            return fail(409, 'idempotency_conflict', 'This enquiry was already received with different details.')
        age = token_age(key, d.get('form_token'))
        if age is None:
            return fail(400, 'token', 'This form has expired. Please try again.')
        who = client_hash(req, key)
        now = time.time()
        recent = c.execute("""SELECT
                                SUM(CASE WHEN created_at>=? THEN 1 ELSE 0 END) AS short,
                                COUNT(*) AS day FROM intake_events
                              WHERE client_hash=? AND created_at>=? AND outcome IN ('accepted','quarantined')""",
                           (_iso(now - 600), who, _iso(now - 86400))).fetchone()
        if (recent['short'] or 0) >= _env_int('TEH_INTAKE_LIMIT_10MIN', 5) or (recent['day'] or 0) >= _env_int('TEH_INTAKE_LIMIT_DAY', 20):
            c.execute('INSERT INTO intake_events(client_hash,outcome,created_at) VALUES(?,?,?)', (who, 'rate_limited', utcnow()))
            return fail(429, 'rate_limited', 'We have received several enquiries from you in a short time. Please wait a few minutes and try again.')

        reasons = []
        if text(d.get('website'), 200):
            reasons.append('honeypot')
        if age < _env_int('TEH_MIN_FILL_SECONDS', 3):
            reasons.append('submitted too quickly')
        if len(re.findall(r'https?://|www\.', data['message'], re.I)) > 3:
            reasons.append('many links')
        quarantined = 1 if reasons else 0

        c.execute('BEGIN IMMEDIATE')
        try:
            ref = new_reference(c)
            created = utcnow()
            contact = c.execute('SELECT id,phone FROM contacts WHERE email=? ORDER BY id LIMIT 1', (data['email'],)).fetchone()
            if contact:
                cid = contact['id']
                if data['phone'] and not contact['phone']:
                    c.execute('UPDATE contacts SET phone=? WHERE id=?', (data['phone'], cid))
            else:
                cid = c.execute('INSERT INTO contacts(name,email,phone,created_at) VALUES(?,?,?,?)',
                                (data['name'], data['email'], data['phone'], created)).lastrowid
            eid = c.execute('''INSERT INTO enquiries(contact_id,name,email,phone,event_type,occasion,event_date,location,guest_range,
                                 services_json,message,language,status,created_at,reference,consent_at,privacy_version,source,
                                 idempotency_key,payload_hash,quarantined,quarantine_reason)
                               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'new',?,?,?,?,'website',?,?,?,?)''',
                            (cid, data['name'], data['email'], data['phone'], data['event_type'], data['occasion'], data['event_date'],
                             data['location'], data['guest_range'], json.dumps(data['services'], ensure_ascii=False), data['message'],
                             data['language'], created, ref, created, data['privacy_version'], key_value, phash,
                             quarantined, ', '.join(reasons))).lastrowid
            for pos, it in enumerate(data['items']):
                inv = c.execute("SELECT id,name,fulfilment_type FROM inventory WHERE public_id=? AND status='active'", (it['product_id'],)).fetchone()
                c.execute('''INSERT INTO enquiry_items(enquiry_id,product_id,name,category,quantity,note,inventory_id,fulfilment_type,position)
                             VALUES(?,?,?,?,?,?,?,?,?)''',
                          (eid, it['product_id'], inv['name'] if inv else it['name'], it['category'], it['quantity'], it['note'],
                           inv['id'] if inv else None, inv['fulfilment_type'] if inv else 'in_house', pos))
            if not quarantined:  # suspected spam never alerts the owner
                notify.create(c, eid)
            c.execute('INSERT INTO intake_events(client_hash,outcome,created_at) VALUES(?,?,?)',
                      (who, 'quarantined' if quarantined else 'accepted', created))
            c.execute('INSERT INTO audit(actor_user_id,action,entity,entity_id,details,created_at) VALUES(NULL,?,?,?,?,?)',
                      ('website submission', 'enquiries', eid, json.dumps({'reference': ref, 'items': len(data['items']),
                                                                             'quarantined': bool(quarantined)}), created))
            c.execute("DELETE FROM intake_events WHERE created_at<?", (_iso(now - 2 * 86400),))
            c.execute('COMMIT')
        except sqlite3.IntegrityError:
            c.execute('ROLLBACK')
            prior = c.execute('SELECT reference,created_at,payload_hash FROM enquiries WHERE idempotency_key=?', (key_value,)).fetchone()
            if prior and prior['payload_hash'] == phash:
                return replay(prior)
            raise
        except Exception:
            c.execute('ROLLBACK')
            raise
    alert = None if quarantined else BackgroundTask(notify.deliver, eid, str(req.base_url))
    return JSONResponse({'ok': True, 'reference': ref, 'received_at': created, 'items': len(data['items'])},
                        status_code=201, headers=NO_STORE, background=alert)


def _iso(ts: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec='seconds')


# ---------------------------------------------------------------------------
# Live catalogue (published from the admin) and its images
# ---------------------------------------------------------------------------
def live_catalogue(c):
    from catalogue import live_publication
    return live_publication(c)


def live_snapshot(c, pub):
    from catalogue import live_products
    return live_products(c, json.loads(pub['snapshot_json']))


@router.get('/api/public/catalogue')
def public_catalogue():
    with db.connect() as c:
        pub = live_catalogue(c)
    if not pub:
        return JSONResponse({'live': False}, headers={'Cache-Control': 'no-cache'})
    with db.connect() as c:
        snap = live_snapshot(c, pub)
    return JSONResponse({'live': True, 'version': pub['version'], 'published_at': pub['published_at'], **snap},
                        headers={'Cache-Control': 'no-cache'})


@router.get('/assets/js/catalogue.js')
def catalogue_script():
    """Overrides the static placeholder file of the same path when the backend serves the website."""
    with db.connect() as c:
        pub = live_catalogue(c)
        snap = live_snapshot(c, pub) if pub else None
    if not pub:
        js = '/* No catalogue has been published from the admin yet: the built-in catalogue in products.js is shown. */\n'
    else:
        dump = lambda v: json.dumps(v, ensure_ascii=False).replace('</', '<\\/')
        js = (f'/* Live catalogue v{pub["version"]}, published {pub["published_at"]} from The Event House admin. */\n'
              f'window.TEH_CATEGORIES = {dump(snap["categories"])};\n'
              f'window.TEH_PRODUCTS = {dump(snap["products"])};\n'
              f'window.TEH_CATALOGUE_VERSION = {pub["version"]};\n')
    return Response(js, media_type='text/javascript; charset=utf-8', headers={'Cache-Control': 'no-cache'})


@router.get('/media/{name}')
def public_media(name: str, req: Request):
    m = MEDIA_RE.fullmatch(name)
    if not m:
        return Response(status_code=404)
    path = db.uploads_dir() / name
    if not path.is_file():
        return Response(status_code=404)
    with db.connect() as c:
        pub = live_catalogue(c)
    referenced = bool(pub) and f'"/media/{m.group(1)}"' in pub['snapshot_json']
    if not referenced and not session_user(req):
        return Response(status_code=404)
    return FileResponse(path, media_type='image/webp',
                        headers={'Cache-Control': 'public, max-age=3600' if referenced else 'private, no-store'})
