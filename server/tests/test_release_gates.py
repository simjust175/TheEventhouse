"""Release gates: fail-closed intake, owner alerts (mocked provider only), proxy/cookie security, production startup
checks, persistence across restarts, and backup/restore — all against disposable temporary databases."""
import io, json, tarfile, uuid
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from conftest import make_client, PASSWORD
import db, notify

ORIGIN = {'Origin': 'http://testserver'}


def login(c, headers=None):
    r = c.post('/api/auth/login', json={'username': 'owner', 'password': PASSWORD}, headers=headers or {})
    assert r.status_code == 200, r.text
    c.headers['x-csrf-token'] = r.json()['csrf']
    return r


def enquiry(c, **over):
    d = {'name': 'Anna Muster', 'email': 'anna.private@example.ch', 'phone': '+41 79 000 00 00', 'type': 'wedding',
         'date': (date.today() + timedelta(days=200)).isoformat(), 'guests': '80-150', 'consent': True,
         'message': 'Private message text that must stay in the admin.', 'privacy_version': 'draft-2026-12',
         'items': [{'id': 'limestone-urn', 'qty': 3, 'name': 'Limestone Urn Vase', 'cat': 'decor'}], 'website': '',
         'form_token': c.get('/api/public/enquiry-token').json()['token']}
    d.update(over)
    return d


def submit(c, data, key=None, headers=None):
    return c.post('/api/public/enquiries', json=data,
                  headers={**ORIGIN, 'Idempotency-Key': key or str(uuid.uuid4()), **(headers or {})})


class FakeProvider:
    """Stands in for the email API. Records what would have been sent; never touches the network."""
    def __init__(self, ok=True):
        self.ok, self.calls = ok, []

    def __call__(self, cfg, payload, idem):
        self.calls.append({'cfg': cfg, 'payload': payload, 'idem': idem})
        return (True, f'msg_{len(self.calls)}', '') if self.ok else (False, '', 'HTTP 503 provider unavailable')


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Intake switch deliberately NOT set: the default must be closed."""
    monkeypatch.delenv('TEH_PUBLIC_INTAKE', raising=False)
    for k in ('TEH_RESEND_API_KEY', 'TEH_NOTIFY_TO', 'TEH_NOTIFY_FROM', 'TEH_PUBLIC_BASE_URL', 'TEH_TRUST_PROXY',
              'TEH_CLIENT_IP_HEADER', 'TEH_ENV', 'TEH_SECURE_COOKIES', 'TEH_DATABASE', 'TEH_ALLOWED_HOSTS',
              'RENDER_EXTERNAL_HOSTNAME'):
        monkeypatch.delenv(k, raising=False)
    yield from make_client(tmp_path, monkeypatch)


@pytest.fixture
def provider(monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(notify, 'transport', fake)
    monkeypatch.setenv('TEH_RESEND_API_KEY', 're_test_not_a_real_key')
    monkeypatch.setenv('TEH_NOTIFY_TO', 'studio@example.test')
    monkeypatch.setenv('TEH_NOTIFY_FROM', 'The Event House <alerts@example.test>')
    monkeypatch.setenv('TEH_PUBLIC_BASE_URL', 'https://staging.example.test')
    return fake


# ---------------------------------------------------------------- A. intake fails closed
def test_intake_is_closed_when_the_setting_is_missing(base, monkeypatch):
    assert base.get('/api/health').json()['public_intake_enabled'] is False
    assert base.get('/api/public/enquiry-token').json()['intake_enabled'] is False
    r = submit(base, enquiry(base))
    assert r.status_code == 503 and r.json()['code'] == 'intake_disabled'
    for value in ('0', '', 'true', 'yes', 'on', ' 2'):
        monkeypatch.setenv('TEH_PUBLIC_INTAKE', value)
        assert submit(base, enquiry(base)).status_code == 503, value
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    assert submit(base, enquiry(base)).status_code == 201
    login(base)
    assert len(base.get('/api/records/enquiries').json()['items']) == 1  # only the explicitly enabled one was stored


# ---------------------------------------------------------------- C. owner alerts
def test_without_credentials_alerts_are_recorded_as_not_sent(base, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    calls = []
    monkeypatch.setattr(notify, 'transport', lambda *a: calls.append(a) or (True, 'x', ''))
    assert submit(base, enquiry(base)).status_code == 201
    login(base)
    eid = base.get('/api/records/enquiries').json()['items'][0]['id']
    n = base.get(f'/api/enquiries/{eid}/detail').json()['notification']
    assert n['status'] == 'not_configured' and n['sent_at'] is None and calls == []
    assert base.get('/api/health').json()['owner_alerts_configured'] is False
    r = base.post(f'/api/enquiries/{eid}/notify')
    assert r.json()['status'] == 'not_configured' and calls == []  # a retry never fakes success either


def test_alert_sent_once_with_minimal_details_and_no_duplicate_on_retry(base, monkeypatch, provider):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    data, key = enquiry(base), str(uuid.uuid4())
    first = submit(base, data, key)
    assert first.status_code == 201
    ref = first.json()['reference']
    assert len(provider.calls) == 1
    sent = provider.calls[0]
    p = sent['payload']
    assert p['to'] == ['studio@example.test'] and ref in p['subject']
    assert 'Anna Muster' in p['text'] and ref in p['text'] and 'https://staging.example.test/admin/' in p['text']
    when = date.fromisoformat(data['date'])
    assert f'{when.day} {when.strftime("%B %Y")}' in p['text'] and 'Pieces in basket: 3' in p['text']
    blob = json.dumps(p)
    assert 'anna.private@example.ch' not in blob and '+41 79' not in blob and 'Private message' not in blob
    assert sent['idem'].startswith('teh-enquiry-')
    # the browser retries the same submission: same reference, no second alert
    again = submit(base, data, key)
    assert again.status_code == 200 and again.json()['reference'] == ref and len(provider.calls) == 1
    login(base)
    eid = base.get('/api/records/enquiries').json()['items'][0]['id']
    n = base.get(f'/api/enquiries/{eid}/detail').json()['notification']
    assert n['status'] == 'sent' and n['attempts'] == 1
    assert base.post(f'/api/enquiries/{eid}/notify').status_code == 409  # never re-sent once delivered
    assert base.get('/api/health').json()['owner_alerts_configured'] is True


def test_provider_failure_is_recorded_and_can_be_retried(base, monkeypatch, provider):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    provider.ok = False
    r = submit(base, enquiry(base))
    assert r.status_code == 201  # the enquiry itself is safely stored regardless
    login(base)
    eid = base.get('/api/records/enquiries').json()['items'][0]['id']
    n = base.get(f'/api/enquiries/{eid}/detail').json()['notification']
    assert n['status'] == 'failed' and '503' in n['last_error'] and n['sent_at'] is None
    provider.ok = True
    r = base.post(f'/api/enquiries/{eid}/notify')
    assert r.status_code == 200 and r.json()['status'] == 'sent' and len(provider.calls) == 2
    # both attempts used the same provider idempotency key, so the provider can de-duplicate too
    assert provider.calls[0]['idem'] == provider.calls[1]['idem']


def test_spam_never_alerts_and_interrupted_alerts_resume_at_startup(base, monkeypatch, provider):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    assert submit(base, enquiry(base, website='http://spam.example')).status_code == 201  # honeypot -> quarantined
    assert provider.calls == []
    login(base)
    held = base.get('/api/records/enquiries?quarantined=1').json()['items'][0]
    assert base.get(f"/api/enquiries/{held['id']}/detail").json()['notification'] is None
    assert base.post(f"/api/enquiries/{held['id']}/notify").status_code == 409
    # simulate a crash between saving an enquiry and sending its alert
    provider.ok = False
    submit(base, enquiry(base, email='second@example.ch'))
    with db.connect() as c:
        c.execute("UPDATE notifications SET status='sending'")
    provider.ok = True
    assert notify.retry_due() == 1
    with db.connect() as c:
        assert c.execute("SELECT status FROM notifications").fetchone()[0] == 'sent'


# ---------------------------------------------------------------- D. security
def test_forwarded_ip_cannot_be_spoofed_to_dodge_limits(base, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    monkeypatch.setenv('TEH_TRUST_PROXY', '1')
    monkeypatch.setenv('TEH_INTAKE_LIMIT_10MIN', '2')
    for i in range(2):  # attacker rotates the left-most (client-written) entry; the proxy appends the real address
        assert submit(base, enquiry(base), headers={'X-Forwarded-For': f'10.0.0.{i}, 203.0.113.9'}).status_code == 201
    r = submit(base, enquiry(base), headers={'X-Forwarded-For': '10.9.9.9, 203.0.113.9'})
    assert r.status_code == 429
    # a different real visitor behind the same proxy is unaffected
    assert submit(base, enquiry(base), headers={'X-Forwarded-For': '198.51.100.7'}).status_code == 201


def test_failed_logins_lock_out_the_guesser_not_the_owner(base, monkeypatch):
    monkeypatch.setenv('TEH_TRUST_PROXY', '1')
    bad = {'X-Forwarded-For': '203.0.113.50'}
    for _ in range(8):
        assert base.post('/api/auth/login', json={'username': 'owner', 'password': 'wrong-guess'}, headers=bad).status_code == 401
    assert base.post('/api/auth/login', json={'username': 'owner', 'password': PASSWORD}, headers=bad).status_code == 429
    assert login(base, headers={'X-Forwarded-For': '198.51.100.20'}).status_code == 200


def test_protected_routes_csrf_and_origin(base):
    for path in ('/api/records/enquiries', '/api/catalogue/status', '/api/system/check', '/api/system/backup',
                 '/api/enquiries/1/detail', '/api/overview', '/api/settings'):
        assert base.get(path).status_code == 401, path
    login(base)
    token = base.headers.pop('x-csrf-token')
    assert base.patch('/api/settings', json={'business_name': 'X'}).status_code == 403  # no CSRF token
    base.headers['x-csrf-token'] = token
    r = base.patch('/api/settings', json={'business_name': 'X'}, headers={'Origin': 'https://evil.example'})
    assert r.status_code == 403
    assert base.patch('/api/settings', json={'business_name': 'X'}, headers=ORIGIN).status_code == 200
    check = base.get('/api/system/check').json()
    blob = json.dumps(check)
    assert 'secret' not in blob.replace('secret_key_from_env', '') and PASSWORD not in blob
    assert check['public_intake_enabled'] is False and check['production_mode'] is False


def test_cookie_is_secure_in_production_and_https(base, monkeypatch):
    r = login(base)
    assert 'secure' not in r.headers['set-cookie'].lower()  # plain local http
    assert 'httponly' in r.headers['set-cookie'].lower() and 'samesite=strict' in r.headers['set-cookie'].lower()
    monkeypatch.setenv('TEH_ENV', 'production')
    assert 'secure' in login(base).headers['set-cookie'].lower()


def test_uploads_reject_non_images(base):
    login(base)
    fake = io.BytesIO(b'<?php system($_GET[1]); ?>')
    assert base.post('/api/media/upload', files={'file': ('x.jpg', fake, 'image/jpeg')}).status_code == 422
    svg = io.BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>')
    assert base.post('/api/media/upload', files={'file': ('x.svg', svg, 'image/svg+xml')}).status_code == 415


def _boot(tmp_path, monkeypatch, **env):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'prod.sqlite3')
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    from app import app
    return TestClient(app)


def test_production_refuses_unsafe_configuration(tmp_path, monkeypatch):
    for k in ('TEH_SECRET_KEY', 'TEH_DATABASE', 'TEH_ALLOW_UNMOUNTED_DATA', 'TEH_ALLOWED_HOSTS', 'RENDER_EXTERNAL_HOSTNAME',
              'TEH_TRUST_PROXY', 'TEH_CLIENT_IP_HEADER'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv('TEH_ADMIN_PASSWORD', PASSWORD)
    monkeypatch.setenv('TEH_SEED_DEMO', '0')
    with pytest.raises(RuntimeError, match='TEH_SECRET_KEY'):
        with _boot(tmp_path, monkeypatch, TEH_ENV='production'):
            pass
    # a database folder that is not a separate mounted disk is refused (data would vanish on redeploy)
    with pytest.raises(RuntimeError, match='persistent disk'):
        with _boot(tmp_path, monkeypatch, TEH_ENV='production', TEH_SECRET_KEY='k' * 40,
                   TEH_DATABASE=str(tmp_path / 'prod.sqlite3')):
            pass
    # no known public host name: refused (Render supplies its own hostname, so this only trips elsewhere)
    with pytest.raises(RuntimeError, match='TEH_ALLOWED_HOSTS'):
        with _boot(tmp_path, monkeypatch, TEH_ENV='production', TEH_SECRET_KEY='k' * 40,
                   TEH_DATABASE=str(tmp_path / 'prod.sqlite3'), TEH_ALLOW_UNMOUNTED_DATA='1', TEH_TRUST_PROXY='1'):
            pass
    # behind Render's proxy the client address must come from the proxy, never from visitor-written headers
    monkeypatch.delenv('TEH_TRUST_PROXY')
    with pytest.raises(RuntimeError, match='TEH_TRUST_PROXY'):
        with _boot(tmp_path, monkeypatch, TEH_ENV='production', TEH_SECRET_KEY='k' * 40, TEH_DATABASE=str(tmp_path / 'prod.sqlite3'),
                   TEH_ALLOW_UNMOUNTED_DATA='1', RENDER_EXTERNAL_HOSTNAME='testserver'):
            pass
    with _boot(tmp_path, monkeypatch, TEH_ENV='production', TEH_SECRET_KEY='k' * 40, TEH_DATABASE=str(tmp_path / 'prod.sqlite3'),
               TEH_ALLOW_UNMOUNTED_DATA='1', RENDER_EXTERNAL_HOSTNAME='testserver', TEH_TRUST_PROXY='1') as c:
        assert c.get('/api/health').json()['status'] == 'ok'


def test_unknown_host_headers_are_refused_but_the_health_probe_is_not(base, monkeypatch):
    monkeypatch.setenv('TEH_ALLOWED_HOSTS', 'the-event-house.ch, www.the-event-house.ch')
    monkeypatch.setenv('RENDER_EXTERNAL_HOSTNAME', 'testserver')
    assert base.get('/').status_code == 200                        # Render's own hostname
    for host in ('the-event-house.ch', 'WWW.the-event-house.ch:443', 'the-event-house.ch.'):
        assert base.get('/', headers={'Host': host}).status_code == 200, host
    for host in ('evil.example', 'the-event-house.ch.evil.example', '', 'testserver:80:80'):
        r = base.get('/admin/', headers={'Host': host})
        assert r.status_code == 400 and r.text == 'Unknown host', host
    # a forged host cannot reach the API either, and so cannot steer absolute links built from the request
    assert base.post('/api/auth/login', json={'username': 'owner', 'password': PASSWORD}, headers={'Host': 'evil.example'}).status_code == 400
    assert base.get('/api/health', headers={'Host': '10.0.0.7:10000'}).status_code == 200  # platform health probe


def test_weak_or_example_passwords_are_refused_on_first_start(tmp_path, monkeypatch):
    monkeypatch.delenv('TEH_ENV', raising=False)
    for weak in ('short1!', 'alllowercaseletters', 'USE_A_STRONG_UNIQUE_PASSWORD_MINIMUM_12_CHARACTERS'):
        monkeypatch.setattr(db, 'DB_PATH', tmp_path / f'{abs(hash(weak))}.sqlite3')
        monkeypatch.setenv('TEH_ADMIN_PASSWORD', weak)
        with pytest.raises(RuntimeError, match='strong'):
            db.init_db()
    assert db.password_problem('correct horse battery staple again') is None  # long passphrase is fine


def test_data_survives_a_restart(tmp_path, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    gen = make_client(tmp_path, monkeypatch)
    c = next(gen)
    ref = submit(c, enquiry(c)).json()['reference']
    gen.close()  # app shut down
    gen = make_client(tmp_path, monkeypatch)
    c = next(gen)
    login(c)
    assert c.get('/api/records/enquiries').json()['items'][0]['reference'] == ref
    gen.close()


# ---------------------------------------------------------------- backup and restore
def test_backup_and_restore_round_trip(base, tmp_path, monkeypatch):
    import backup
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    ref = submit(base, enquiry(base)).json()['reference']
    login(base)
    from PIL import Image
    buf = io.BytesIO(); Image.new('RGB', (300, 200), (90, 60, 40)).save(buf, format='PNG'); buf.seek(0)
    assert base.post('/api/media/upload', files={'file': ('p.png', buf, 'image/png')}).status_code == 201
    # owner download from the admin is a valid archive
    dl = base.get('/api/system/backup')
    assert dl.status_code == 200 and dl.headers['content-type'] == 'application/gzip'
    with tarfile.open(fileobj=io.BytesIO(dl.content), mode='r:gz') as tar:
        names = tar.getnames()
    assert 'manifest.json' in names and 'admin.sqlite3' in names and sum(n.startswith('uploads/') for n in names) == 3
    archive = backup.create_backup(tmp_path / 'backups')
    # disaster: data changed after the backup
    with db.connect() as c:
        c.execute('DELETE FROM enquiry_items'); c.execute('DELETE FROM enquiries')
    with pytest.raises(RuntimeError, match='--force'):
        backup.restore_backup(archive)
    result = backup.restore_backup(archive, force=True, safety_dir=tmp_path / 'safety')
    assert result['safety_backup'] and result['manifest']['counts']['enquiries'] == 1
    with db.connect() as c:
        assert c.execute('SELECT reference FROM enquiries').fetchone()[0] == ref
    assert len(list(db.uploads_dir().glob('*.webp'))) == 2
    # a tampered archive is refused before anything is touched
    bad = tmp_path / 'tampered.tar.gz'
    with tarfile.open(archive, 'r:gz') as src, tarfile.open(bad, 'w:gz') as dst:
        for m in src.getmembers():
            data = src.extractfile(m).read() if m.isfile() else None
            if m.name == 'admin.sqlite3':
                data = data[:-10] + b'0123456789'; m.size = len(data)
            dst.addfile(m, io.BytesIO(data) if data is not None else None)
    with pytest.raises(RuntimeError, match='Checksum'):
        backup.restore_backup(bad, force=True, safety_dir=tmp_path / 'safety')
    with db.connect() as c:
        assert c.execute('SELECT COUNT(*) FROM enquiries').fetchone()[0] == 1


def test_staged_restore_is_applied_at_next_start_and_cli_tools_work(tmp_path, monkeypatch):
    import subprocess, sys, os
    import backup
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    gen = make_client(tmp_path, monkeypatch)
    c = next(gen)
    ref = submit(c, enquiry(c)).json()['reference']
    gen.close()
    env = {**os.environ, 'TEH_DATABASE': str(tmp_path / 'test.sqlite3'), 'TEH_UPLOADS': str(tmp_path / 'uploads')}
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, 'tools/backup.py', '--out', str(tmp_path / 'b'), '--keep', '3'], cwd=here, env=env,
                         capture_output=True, text=True, check=True).stdout
    archive = out.strip().split('Backup written: ')[1]
    ver = subprocess.run([sys.executable, 'tools/restore.py', archive, '--verify-only'], cwd=here, env=env,
                         capture_output=True, text=True, check=True).stdout
    assert '"enquiries": 1' in ver
    refused = subprocess.run([sys.executable, 'tools/restore.py', archive], cwd=here, env=env, capture_output=True, text=True)
    assert refused.returncode != 0 and '--force' in refused.stderr  # never overwrites existing data silently
    # data is lost after the backup, then the verified archive is staged and applied on the next start
    with db.connect() as conn:
        conn.execute('DELETE FROM enquiry_items'); conn.execute('DELETE FROM enquiries')
    staged = subprocess.run([sys.executable, 'tools/restore.py', archive, '--on-next-start'], cwd=here, env=env,
                            capture_output=True, text=True, check=True).stdout
    assert 'staged' in staged.lower()
    gen = make_client(tmp_path, monkeypatch)
    c = next(gen)
    login(c)
    assert c.get('/api/records/enquiries').json()['items'][0]['reference'] == ref
    gen.close()
    assert not (tmp_path / backup.PENDING).exists() and list(tmp_path.glob('restore-applied-*.tar.gz'))


# ---------------------------------------------------------------- B2. made-to-order vs out-of-stock rental pieces
def test_made_to_order_pieces_publish_without_stock_and_are_never_hidden_by_it(base, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    login(base)
    base.post('/api/catalogue/import-site')
    inv = {x['public_id']: x for x in base.get('/api/records/inventory?limit=250').json()['items']}
    card, urn = inv['menu-card']['id'], inv['limestone-urn']['id']
    photo = next(iter(base.get('/api/catalogue/image-options').json()['site']))
    # a personalised piece made per order: no stock count and no fixed price, still a real, requestable listing
    assert base.patch(f'/api/records/inventory/{card}', json={'placeholder': 0, 'published': 1, 'made_to_order': 1, 'image': photo}).status_code == 200
    # a rental piece with no stock recorded is incomplete, so the gate still applies to counted stock
    base.patch(f'/api/records/inventory/{urn}', json={'placeholder': 0, 'published': 1})
    st = base.get('/api/catalogue/status').json()
    assert st['readiness'][str(card)]['state'] == 'ready'
    assert st['readiness'][str(urn)]['missing'] == ['quantity owned', 'price']
    assert base.post('/api/catalogue/publish').json()['live']['item_count'] == 1
    live = base.get('/api/public/catalogue').json()['products']
    assert [p['id'] for p in live] == ['menu-card'] and 'max' not in live[0]  # requestable, never capped by a stock count
    # requesting more than any stock count is fine for a made-to-order piece, and the admin does not show a stock warning
    r = submit(base, enquiry(base, items=[{'id': 'menu-card', 'qty': 120, 'name': 'Menu card', 'cat': 'personalised'}]))
    assert r.status_code == 201, r.text
    eid = base.get('/api/records/enquiries').json()['items'][0]['id']
    item = base.get(f'/api/enquiries/{eid}/detail').json()['items'][0]
    assert item['quantity'] == 120 and item['availability'] is None and item['shortfall'] is False
    assert base.get(f'/api/enquiries/{eid}/quote-draft').json()['lines'][0]['unit_price_cents'] == 0  # priced by the owner
    # switched back to counted stock with none recorded, it leaves the website at once (out of stock)
    assert base.patch(f'/api/records/inventory/{card}', json={'made_to_order': 0}).status_code == 200
    assert base.get('/api/public/catalogue').json()['products'] == []


# ---------------------------------------------------------------- PII / private files never public
def test_public_surface_never_exposes_customer_data_or_server_files(base, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    r = submit(base, enquiry(base))
    assert r.status_code == 201 and set(r.json()) <= {'ok', 'reference', 'received_at', 'items', 'replayed'}, r.json()
    public = [base.get(u) for u in ('/api/health', '/api/public/catalogue', '/api/public/enquiry-token',
                                    '/assets/js/catalogue.js', '/', '/enquiry.html')]
    for res in public:
        assert res.status_code == 200
        for secret in ('anna.private@example.ch', '+41 79 000 00 00', 'Anna Muster', 'Private message text'):
            assert secret not in res.text
    for url in ('/api/records/enquiries', '/api/records/contacts', '/api/system/check', '/api/system/backup',
                '/api/settings', f"/api/enquiries/1/detail"):
        assert base.get(url).status_code in (401, 403), url
    for url in ('/data/admin.sqlite3', '/server/app.py', '/app.py', '/.env', '/test.sqlite3', '/uploads/', '/../server/db.py',
                '/admin/../app.py', '/media/..%2fapp.py'):
        res = base.get(url)
        assert res.status_code in (400, 401, 403, 404) or 'sqlite' not in res.text.lower(), url
        assert 'SQLite format' not in res.text and 'def ' not in res.text and 'TEH_SECRET_KEY' not in res.text, url


# ---------------------------------------------------------------- quotes never assume a VAT rate
def _pdf_text(raw: bytes) -> str:
    import re, zlib
    out = [raw.decode('latin-1')]
    for m in re.finditer(rb'stream\r?\n(.*?)\s*endstream', raw, re.S):
        data = m.group(1).strip()
        if data.endswith(b'~>'):  # ReportLab wraps page streams in ASCII85
            import base64
            data = base64.a85decode(data[2 if data.startswith(b'<~') else 0:-2])
        try:
            out.append(zlib.decompress(data).decode('latin-1'))
        except zlib.error:
            pass
    return '\n'.join(out)


def test_quotes_never_assume_vat_and_unregistered_quotes_show_no_vat(base):
    login(base)
    assert base.get('/api/settings').json()['vat_rate'] == ''  # a new install does not assume 8.1 %
    line = {'description': 'Design and installation', 'quantity': 1, 'unit_price_cents': 100000}
    r = base.post('/api/quotes', json={'lines': [line]})
    assert r.status_code == 422 and 'VAT' in r.json()['detail']
    assert base.post('/api/quotes', json={'lines': [line], 'vat_bps': ''}).status_code == 422
    # not VAT-registered: 0 % -> total equals the subtotal and the PDF shows no VAT line
    q0 = base.post('/api/quotes', json={'lines': [line], 'vat_bps': 0}).json()
    assert q0['tax_cents'] == 0 and q0['total_cents'] == 100000
    text0 = _pdf_text(base.get(f"/api/quotes/{q0['id']}/pdf").content)
    assert 'Subtotal' in text0 and 'VAT' not in text0
    # registered (confirmed by the owner): 8.1 % is charged and shown
    q1 = base.post('/api/quotes', json={'lines': [line], 'vat_bps': 810}).json()
    assert q1['tax_cents'] == 8100 and q1['total_cents'] == 108100
    assert 'VAT 8.1%' in _pdf_text(base.get(f"/api/quotes/{q1['id']}/pdf").content)
    # the owner can record the rate in Settings, or clear it again
    assert base.patch('/api/settings', json={'vat_rate': '0'}).json()['vat_rate'] == '0'
    assert base.patch('/api/settings', json={'vat_rate': ''}).json()['vat_rate'] == ''
    assert base.patch('/api/settings', json={'vat_rate': '120'}).status_code == 422


def test_health_reports_the_deployed_commit(base, monkeypatch):
    for k in ('RENDER_GIT_COMMIT', 'TEH_COMMIT'):
        monkeypatch.delenv(k, raising=False)
    assert base.get('/api/health').json()['commit'] is None
    monkeypatch.setenv('RENDER_GIT_COMMIT', '2bafb74c0ffee1234567890abcdef1234567890a')
    assert base.get('/api/health').json()['commit'] == '2bafb74c0ffe'
