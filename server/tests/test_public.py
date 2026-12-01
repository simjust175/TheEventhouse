"""Website intake, anti-spam, idempotency, owner workflow and catalogue publishing — tested through real HTTP calls."""
import io, json, time, uuid, threading
from datetime import date, timedelta
import pytest
from conftest import make_client, PASSWORD
import db

ORIGIN = {'Origin': 'http://testserver'}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '1')
    yield from make_client(tmp_path, monkeypatch)


def login(c):
    r = c.post('/api/auth/login', json={'username': 'owner', 'password': PASSWORD})
    assert r.status_code == 200, r.text
    c.headers['x-csrf-token'] = r.json()['csrf']


def token(c):
    r = c.get('/api/public/enquiry-token')
    assert r.status_code == 200 and r.headers['cache-control'] == 'no-store'
    return r.json()['token']


def payload(c, **over):
    d = {'name': 'Anna Muster', 'email': 'Anna.Muster@Example.ch', 'phone': '+41 79 000 00 00', 'type': 'wedding',
         'occasion': 'wedding', 'date': (date.today() + timedelta(days=200)).isoformat(), 'guests': '80-150',
         'place': 'Lucerne', 'services': ['florals', 'lighting-sound', 'tableware'], 'lang': 'Deutsch',
         'message': 'Warm candlelight, <b>white</b> florals.\nSecond line.', 'consent': True, 'privacy_version': 'draft-2026-12',
         'items': [{'id': 'limestone-urn', 'qty': 4, 'name': 'Limestone Urn Vase', 'cat': 'decor'},
                   {'id': 'crystal-stemware', 'qty': 120, 'name': 'Crystal Stemware', 'cat': 'tableware'}],
         'website': '', 'form_token': token(c)}
    d.update(over)
    return d


def submit(c, data, key=None, headers=None):
    h = {**ORIGIN, 'Idempotency-Key': key or str(uuid.uuid4())}
    h.update(headers or {})
    return c.post('/api/public/enquiries', json=data, headers=h)


def test_submission_is_persisted_with_basket_and_visible_to_owner(client):
    r = submit(client, payload(client))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body['ok'] is True and body['reference'].startswith('EH-') and body['items'] == 2
    # anonymous visitors cannot read enquiries
    assert client.get('/api/records/enquiries').status_code == 401
    login(client)
    lst = client.get('/api/records/enquiries').json()['items']
    assert len(lst) == 1 and lst[0]['reference'] == body['reference'] and lst[0]['item_pieces'] == 124
    assert 'idempotency_key' not in lst[0]
    d = client.get(f"/api/enquiries/{lst[0]['id']}/detail").json()
    assert d['email'] == 'anna.muster@example.ch' and d['event_type'] == 'Wedding' and d['guest_range'] == '80 to 150'
    assert d['services'] == ['Florals', 'Lighting & sound', 'Premium disposable tableware']
    assert d['language'] == 'Deutsch' and d['consent_at'] and d['source'] == 'website' and d['privacy_version'] == 'draft-2026-12'
    assert d['message'] == 'Warm candlelight, <b>white</b> florals.\nSecond line.'  # stored verbatim; the admin escapes on output
    assert [(i['product_id'], i['quantity']) for i in d['items']] == [('limestone-urn', 4), ('crystal-stemware', 120)]
    assert client.get('/api/overview').json()['new_count'] == 1
    assert client.get('/api/search?q=' + body['reference']).json()['results'][0]['type'] == 'Enquiry'


def test_validation_returns_field_errors_and_stores_nothing(client):
    bad = payload(client, name='A', email='not-an-email', consent=False, date='2001-01-01', type='party',
                  services=['florals', 'fireworks'], phone='call me')
    r = submit(client, bad)
    assert r.status_code == 422
    errors = r.json()['errors']
    assert set(errors) >= {'name', 'email', 'consent', 'date', 'type', 'services', 'phone'}
    for items in ([{'id': 'x', 'qty': 0}], [{'id': 'BAD ID', 'qty': 1}], [{'id': 'ok', 'qty': True}], 'nope', [{'id': 'ok', 'qty': 1000}]):
        r = submit(client, payload(client, items=items))
        assert r.status_code == 422 and 'items' in r.json()['errors'], items
    login(client)
    assert client.get('/api/records/enquiries').json()['total'] == 0


def test_idempotent_retry_returns_same_reference_once(client):
    data, key = payload(client), str(uuid.uuid4())
    first = submit(client, data, key)
    again = submit(client, data, key)
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()['reference'] == first.json()['reference'] and again.json()['replayed'] is True
    changed = submit(client, {**data, 'message': 'different'}, key)
    assert changed.status_code == 409 and changed.json()['code'] == 'idempotency_conflict'
    login(client)
    assert client.get('/api/records/enquiries').json()['total'] == 1


def test_concurrent_duplicate_submissions_store_one_enquiry(client):
    data, key, results = payload(client), str(uuid.uuid4()), []
    def go():
        results.append(submit(client, data, key))
    threads = [threading.Thread(target=go) for _ in range(5)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert sorted(r.status_code for r in results).count(201) == 1
    assert len({r.json()['reference'] for r in results}) == 1
    login(client)
    assert client.get('/api/records/enquiries').json()['total'] == 1


def test_origin_token_format_and_size_guards(client):
    data = payload(client)
    assert client.post('/api/public/enquiries', json=data, headers={'Idempotency-Key': str(uuid.uuid4())}).status_code == 403
    assert submit(client, data, headers={'Origin': 'https://evil.example'}).status_code == 403
    assert submit(client, {**data, 'form_token': '123.forged'}).json()['code'] == 'token'
    assert submit(client, {**data, 'form_token': None}).status_code == 400
    assert client.post('/api/public/enquiries', content='name=x', headers={**ORIGIN, 'Content-Type': 'application/x-www-form-urlencoded',
                                                                            'Idempotency-Key': str(uuid.uuid4())}).status_code == 415
    assert submit(client, data, key='short').json()['code'] == 'idempotency'
    big = {**data, 'message': 'x' * 70000}
    assert submit(client, big).status_code == 413


def test_configured_cross_origin_site_gets_cors(client, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_ORIGINS', 'https://the-event-house.example')
    pre = client.options('/api/public/enquiries', headers={'Origin': 'https://the-event-house.example',
                                                           'Access-Control-Request-Method': 'POST'})
    assert pre.status_code == 204 and pre.headers['access-control-allow-origin'] == 'https://the-event-house.example'
    r = submit(client, payload(client), headers={'Origin': 'https://the-event-house.example'})
    assert r.status_code == 201 and r.headers['access-control-allow-origin'] == 'https://the-event-house.example'
    other = client.options('/api/public/enquiries', headers={'Origin': 'https://other.example'})
    assert 'access-control-allow-origin' not in other.headers


def test_spam_signals_are_quarantined_not_lost(client, monkeypatch):
    r1 = submit(client, payload(client, website='http://spam.example'))
    monkeypatch.setenv('TEH_MIN_FILL_SECONDS', '30')
    r2 = submit(client, payload(client, email='fast@example.ch'))
    assert r1.status_code == 201 and r2.status_code == 201  # indistinguishable to a bot
    login(client)
    assert client.get('/api/records/enquiries').json()['total'] == 0
    q = client.get('/api/records/enquiries?quarantined=1').json()['items']
    assert {x['quarantine_reason'] for x in q} == {'honeypot', 'submitted too quickly'}
    assert client.get('/api/overview').json()['quarantined_count'] == 2
    released = client.patch(f"/api/enquiries/{q[0]['id']}/triage", json={'quarantined': False, 'internal_notes': 'Real client'})
    assert released.status_code == 200 and released.json()['quarantined'] == 0
    assert client.get('/api/records/enquiries').json()['total'] == 1


def test_rate_limit_per_client(client, monkeypatch):
    monkeypatch.setenv('TEH_INTAKE_LIMIT_10MIN', '2')
    assert submit(client, payload(client, email='a@example.ch')).status_code == 201
    assert submit(client, payload(client, email='b@example.ch')).status_code == 201
    r = submit(client, payload(client, email='c@example.ch'))
    assert r.status_code == 429 and r.json()['ok'] is False


def test_intake_switch(client, monkeypatch):
    monkeypatch.setenv('TEH_PUBLIC_INTAKE', '0')
    r = submit(client, payload(client))
    assert r.status_code == 503 and r.json()['code'] == 'intake_disabled'


def test_quote_prepared_from_basket_with_inventory_prices_and_availability(client):
    login(client)
    assert client.post('/api/catalogue/import-site').json()['added'] == 18
    inv = {x['public_id']: x for x in client.get('/api/records/inventory?limit=250').json()['items']}
    client.patch(f"/api/records/inventory/{inv['limestone-urn']['id']}", json={'price_cents': 4500, 'quantity_owned': 10})
    ev = client.post('/api/records/events', json={'title': 'Other wedding', 'event_date': (date.today() + timedelta(days=200)).isoformat()}).json()
    day = ev['event_date']
    assert client.post('/api/reservations', json={'inventory_id': inv['limestone-urn']['id'], 'event_id': ev['id'], 'start_date': day,
                                                   'end_date': day, 'quantity': 8, 'status': 'confirmed'}).status_code == 201
    ref = submit(client, payload(client)).json()['reference']
    eid = client.get('/api/records/enquiries').json()['items'][0]['id']
    d = client.get(f'/api/enquiries/{eid}/detail').json()
    urn = d['items'][0]
    assert urn['inventory_id'] == inv['limestone-urn']['id']
    assert urn['availability']['available'] == 2 and urn['shortfall'] is True  # 4 requested, 2 left that day
    draft = client.get(f'/api/enquiries/{eid}/quote-draft').json()
    assert draft['lines'][0] == {'description': 'Limestone Urn Vase', 'quantity': 4, 'unit_price_cents': 4500, 'inventory_id': inv['limestone-urn']['id']}
    assert ref in draft['notes']
    q = client.post('/api/quotes', json={**draft, 'vat_bps': 810})
    assert q.status_code == 201, q.text
    q = q.json()
    assert q['subtotal_cents'] == 18000 and q['enquiry_reference'] == ref and q['contact_email'] == 'anna.muster@example.ch'
    assert client.get(f'/api/enquiries/{eid}/detail').json()['status'] == 'quoted'
    pdf = client.get(f"/api/quotes/{q['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')


def test_catalogue_publish_path_feeds_the_website(client):
    # nothing published: the site keeps its built-in catalogue
    js = client.get('/assets/js/catalogue.js')
    assert js.status_code == 200 and 'TEH_PRODUCTS' not in js.text
    assert client.get('/api/public/catalogue').json() == {'live': False}
    login(client)
    assert client.post('/api/catalogue/publish').status_code == 409  # nothing marked for the website yet
    client.post('/api/catalogue/import-site')
    st = client.get('/api/catalogue/status').json()
    # imported design placeholders are never publishable, even when ticked for the website
    assert st['ready_count'] == 0 and st['placeholder_count'] == 18 and st['publishable_count'] == 0
    inv = {x['public_id']: x for x in client.get('/api/records/inventory?limit=250').json()['items']}
    assert all(x['published'] == 0 and x['quantity_owned'] == 0 and x['price_cents'] == 0 for x in inv.values())
    client.patch(f"/api/records/inventory/{inv['menu-card']['id']}", json={'published': 1})
    r = client.post('/api/catalogue/publish')
    assert r.status_code == 409 and 'placeholders' in r.json()['detail']
    st = client.get('/api/catalogue/status').json()
    assert st['excluded'][0]['name'] == 'Deckle-Edge Menu Card' and st['excluded'][0]['state'] == 'placeholder'
    # upload a real photo and use it for one item
    from PIL import Image
    buf = io.BytesIO(); Image.new('RGB', (1600, 1200), (200, 180, 160)).save(buf, format='JPEG'); buf.seek(0)
    m = client.post('/api/media/upload', files={'file': ('urn.jpg', buf, 'image/jpeg')}, data={'alt': 'Urn'}).json()
    opts = client.get('/api/catalogue/image-options').json()
    media_value = opts['media'][0]['value']
    assert media_value.startswith('/media/') and 'vase-plinth' in opts['site']
    stem = media_value.split('/')[-1]
    urn_id = inv['limestone-urn']['id']
    # real name and photo but no stock or price yet: incomplete, still not publishable
    r = client.patch(f"/api/records/inventory/{urn_id}",
                     json={'name': 'Travertine Urn', 'image': media_value, 'placeholder': 0, 'web_category': 'decor', 'published': 1})
    assert r.status_code == 200, r.text
    st = client.get('/api/catalogue/status').json()
    assert st['readiness'][str(urn_id)] == {'state': 'incomplete', 'missing': ['quantity owned', 'price'], 'on_website': True}
    assert client.post('/api/catalogue/publish').status_code == 409
    assert client.patch(f"/api/records/inventory/{urn_id}", json={'quantity_owned': 6, 'price_cents': 4500}).status_code == 200
    assert client.get('/api/catalogue/status').json()['readiness'][str(urn_id)]['state'] == 'ready'
    assert client.patch(f"/api/records/inventory/{inv['amber-candle']['id']}", json={'image': '../../etc/passwd'}).status_code == 422
    assert client.patch(f"/api/records/inventory/{inv['amber-candle']['id']}", json={'public_id': 'limestone-urn'}).status_code == 409
    # unpublished upload is private
    client.cookies.clear()
    assert client.get(f'/media/{stem}-sm.webp').status_code == 404
    login(client)
    pub = client.post('/api/catalogue/publish').json()
    assert pub['live']['version'] == 1 and pub['live']['item_count'] == 1 and pub['unpublished_changes'] is False
    assert [x['name'] for x in pub['excluded']] == ['Deckle-Edge Menu Card']  # the placeholder stayed off the website
    client.cookies.clear()
    js = client.get('/assets/js/catalogue.js').text
    assert 'window.TEH_PRODUCTS' in js and 'Travertine Urn' in js and 'menu-card' not in js
    prods = client.get('/api/public/catalogue').json()['products']
    urn = next(p for p in prods if p['id'] == 'limestone-urn')
    assert urn['img'] == media_value and urn['max'] == 6
    img = client.get(f'/media/{stem}-sm.webp')
    assert img.status_code == 200 and img.headers['content-type'] == 'image/webp'
    assert client.get('/media/../app.py').status_code == 404
    # an enquiry for a published item records the owner's current name for it
    data = payload(client, items=[{'id': 'limestone-urn', 'qty': 2, 'name': 'stale name from browser', 'cat': 'decor'}])
    assert submit(client, data).status_code == 201
    login(client)
    eid = client.get('/api/records/enquiries').json()['items'][0]['id']
    assert client.get(f'/api/enquiries/{eid}/detail').json()['items'][0]['name'] == 'Travertine Urn'
    # the live image cannot be deleted from the library
    assert client.delete(f"/api/media/{m['id']}").status_code == 409
    # stock and catalogue stay consistent: at zero stock the piece leaves the live website at once
    assert client.patch(f"/api/records/inventory/{urn_id}", json={'quantity_owned': 0}).status_code == 200
    assert client.get('/api/public/catalogue').json()['products'] == []
    assert client.get('/api/catalogue/status').json()['live']['showing'] == 0
    # a later quantity change is reflected in the cap without republishing
    client.patch(f"/api/records/inventory/{urn_id}", json={'quantity_owned': 3})
    assert client.get('/api/public/catalogue').json()['products'][0]['max'] == 3
    # roll back to the website's built-in catalogue, and forward again
    assert client.post('/api/catalogue/live', json={'version': 0}).json()['live'] is None
    assert 'TEH_PRODUCTS' not in client.get('/assets/js/catalogue.js').text
    assert client.post('/api/catalogue/live', json={'version': 1}).json()['live']['showing'] == 1
    assert 'Travertine Urn' in client.get('/assets/js/catalogue.js').text


def test_site_and_admin_are_served_with_headers(client):
    home = client.get('/')
    assert home.status_code == 200 and 'One place. Every detail.' in home.text
    assert client.get('/enquiry.html').status_code == 200
    admin = client.get('/admin/')
    assert admin.status_code == 200 and "frame-ancestors 'none'" in admin.headers['content-security-policy']
    assert admin.headers['x-frame-options'] == 'DENY'
    assert client.get('/admin/assets/app.js').status_code == 200
    assert client.get('/api/health').json()['public_intake_enabled'] is True
    assert client.get('/api/does-not-exist').status_code == 404


def test_existing_prototype_database_upgrades_in_place(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / 'old.sqlite3'
    old = sqlite3.connect(path)
    old.executescript(db.SCHEMA)
    old.execute("INSERT INTO enquiries(name,email,created_at) VALUES('Kept','kept@example.test','2026-11-01T10:00:00+00:00')")
    old.commit(); old.close()
    monkeypatch.setattr(db, 'DB_PATH', path)
    monkeypatch.setenv('TEH_ADMIN_PASSWORD', PASSWORD)
    db.init_db(); db.init_db()  # idempotent
    with db.connect() as c:
        assert c.execute('PRAGMA user_version').fetchone()[0] == db.SCHEMA_VERSION
        row = c.execute('SELECT name,quarantined,source FROM enquiries').fetchone()
        assert tuple(row) == ('Kept', 0, 'admin')
        assert c.execute("SELECT name FROM sqlite_master WHERE name='enquiry_items'").fetchone()
