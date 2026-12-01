"""Owner alert for each newly saved website enquiry (Resend HTTP API, stdlib only).

Rules
- The alert row is written in the same transaction as the enquiry, so a saved enquiry always has exactly one
  alert record (UNIQUE enquiry_id+kind); retries of the same submission never create a second one.
- Delivery happens after the response, and its real outcome is stored: 'sent' only when the provider accepted
  the message and returned an id. Missing configuration is recorded as 'not_configured', never as sent.
- The email carries the reference, the customer's name, the event date and a link to the admin. No email
  address, phone number or message text is included.
- The provider receives an Idempotency-Key per enquiry, so a retry after a timeout cannot send twice.

Configuration (all required to enable): TEH_RESEND_API_KEY, TEH_NOTIFY_TO, TEH_NOTIFY_FROM.
Optional: TEH_PUBLIC_BASE_URL (for the admin link), TEH_NOTIFY_ENDPOINT (tests / EU endpoint).
"""
from __future__ import annotations
import os, json, urllib.request, urllib.error
from datetime import date
import db
from db import utcnow
from common import is_email

KIND = 'owner_new_enquiry'
ENDPOINT = 'https://api.resend.com/emails'
MAX_ATTEMPTS = 5


def config() -> dict | None:
    key = os.environ.get('TEH_RESEND_API_KEY', '').strip()
    to = os.environ.get('TEH_NOTIFY_TO', '').strip()
    sender = os.environ.get('TEH_NOTIFY_FROM', '').strip()
    if not key or not is_email(to.lower()) or '@' not in sender:
        return None
    return {'key': key, 'to': to, 'from': sender, 'endpoint': os.environ.get('TEH_NOTIFY_ENDPOINT', ENDPOINT),
            'base': os.environ.get('TEH_PUBLIC_BASE_URL', '').rstrip('/')}


def configured() -> bool:
    return config() is not None


def create(c, enquiry_id: int):
    """Inside the intake transaction: record that this enquiry needs an owner alert."""
    now = utcnow()
    c.execute('INSERT OR IGNORE INTO notifications(enquiry_id,kind,status,created_at,updated_at) VALUES(?,?,?,?,?)',
              (enquiry_id, KIND, 'pending' if configured() else 'not_configured', now, now))


def _nice_date(iso):
    if not iso:
        return 'not given yet'
    try:
        d = date.fromisoformat(iso)
        return f'{d.strftime("%A")} {d.day} {d.strftime("%B %Y")}'
    except ValueError:
        return iso


def message(e: dict, cfg: dict, base_url: str = '') -> dict:
    base = cfg['base'] or base_url.rstrip('/')
    link = f'{base}/admin/#/enquiries' if base else '/admin/#/enquiries'
    when = _nice_date(e.get('event_date'))
    occasion = e.get('occasion') or e.get('event_type') or 'Event'
    pieces = e.get('pieces') or 0
    lines = [f'New enquiry {e["reference"]}', '',
             f'Customer: {e["name"]}', f'Occasion: {occasion}', f'Event date: {when}',
             f'Pieces in basket: {pieces}', '', f'Open the admin to review and reply: {link}', '',
             'Contact details and the message are only shown in the admin.']
    return {'from': cfg['from'], 'to': [cfg['to']],
            'subject': f'New enquiry {e["reference"]} · {occasion} · {when}',
            'text': '\n'.join(lines)}


def _post(cfg: dict, payload: dict, idem: str) -> tuple[bool, str, str]:
    """(ok, provider_id, error). Kept tiny so tests replace it; never logs the API key."""
    req = urllib.request.Request(cfg['endpoint'], data=json.dumps(payload).encode(), method='POST', headers={
        'Authorization': f'Bearer {cfg["key"]}', 'Content-Type': 'application/json', 'Idempotency-Key': idem,
        'User-Agent': 'event-house-admin/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read() or b'{}')
            pid = str(body.get('id') or '')
            return (bool(pid), pid, '' if pid else 'Provider accepted the request but returned no message id')
    except urllib.error.HTTPError as err:
        try:
            detail = json.loads(err.read() or b'{}').get('message', '')
        except ValueError:
            detail = ''
        return False, '', f'HTTP {err.code} {detail}'.strip()[:300]
    except Exception as err:  # network, DNS, timeout
        return False, '', f'{type(err).__name__}: {err}'[:300]


transport = _post  # replaced in tests: never send real email while testing


def deliver(enquiry_id: int, base_url: str = '') -> str:
    """Attempt delivery of one enquiry's alert and store the outcome. Returns the resulting status."""
    cfg = config()
    with db.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        n = c.execute('SELECT * FROM notifications WHERE enquiry_id=? AND kind=?', (enquiry_id, KIND)).fetchone()
        if not n or n['status'] in ('sent', 'sending'):
            c.execute('COMMIT')
            return n['status'] if n else 'missing'
        if not cfg:
            c.execute("UPDATE notifications SET status='not_configured', updated_at=? WHERE id=?", (utcnow(), n['id']))
            c.execute('COMMIT')
            return 'not_configured'
        c.execute("UPDATE notifications SET status='sending', attempts=attempts+1, updated_at=? WHERE id=?", (utcnow(), n['id']))
        c.execute('COMMIT')
        e = dict(c.execute('''SELECT e.reference,e.name,e.event_date,e.occasion,e.event_type,
                                     (SELECT COALESCE(SUM(quantity),0) FROM enquiry_items WHERE enquiry_id=e.id) AS pieces
                              FROM enquiries e WHERE e.id=?''', (enquiry_id,)).fetchone())
    ok, pid, err = transport(cfg, message(e, cfg, base_url), f'teh-enquiry-{enquiry_id}-{KIND}')
    with db.connect() as c:
        if ok:
            c.execute("UPDATE notifications SET status='sent', provider_id=?, last_error='', sent_at=?, updated_at=? WHERE id=?",
                      (pid, utcnow(), utcnow(), n['id']))
        else:
            c.execute("UPDATE notifications SET status='failed', last_error=?, updated_at=? WHERE id=?", (err, utcnow(), n['id']))
    return 'sent' if ok else 'failed'


def retry_due(base_url: str = '') -> int:
    """Re-attempt alerts that never completed (e.g. the process restarted mid-send). Used at startup."""
    from datetime import datetime, timedelta, timezone
    recent = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec='seconds')
    with db.connect() as c:
        c.execute("UPDATE notifications SET status='pending' WHERE status='sending'")
        if configured():  # alerts missed while unconfigured, but only recent ones: no backlog flood
            c.execute("UPDATE notifications SET status='pending' WHERE status='not_configured' AND created_at>=?", (recent,))
        ids = [r[0] for r in c.execute("""SELECT enquiry_id FROM notifications
                                          WHERE status IN ('pending','failed') AND attempts<? AND created_at>=?""",
                                       (MAX_ATTEMPTS, recent))]
    for i in ids:
        deliver(i, base_url)
    return len(ids)


def status_for(c, enquiry_id: int) -> dict | None:
    r = c.execute('SELECT status,attempts,last_error,sent_at,updated_at FROM notifications WHERE enquiry_id=? AND kind=?',
                  (enquiry_id, KIND)).fetchone()
    return dict(r) if r else None
