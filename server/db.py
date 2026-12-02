"""The Event House backend: SQLite persistence, additive migrations and opt-in, clearly labelled demo data."""
from __future__ import annotations
import os, sqlite3, json, hashlib, secrets
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
DB_PATH = Path(os.environ.get('TEH_DATABASE', str(ROOT / 'data' / 'admin.sqlite3')))
SCHEMA_VERSION = 4


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


class _Conn(sqlite3.Connection):
    """A connection that also closes when its `with` block ends (sqlite3's default only commits)."""
    def __exit__(self, *exc):
        try:
            return super().__exit__(*exc)
        finally:
            self.close()


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_PATH), timeout=20, isolation_level=None, check_same_thread=False, factory=_Conn)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('PRAGMA busy_timeout=10000')
    return c


def uploads_dir() -> Path:
    p = Path(os.environ.get('TEH_UPLOADS', str(DB_PATH.parent / 'uploads')))
    p.mkdir(parents=True, exist_ok=True)
    return p


SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_salt TEXT NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'owner', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf TEXT NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
 company TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS contacts_email ON contacts(email);
CREATE TABLE IF NOT EXISTS enquiries (
 id INTEGER PRIMARY KEY, contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
 name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', event_type TEXT NOT NULL DEFAULT 'other',
 event_date TEXT, location TEXT NOT NULL DEFAULT '', guest_range TEXT NOT NULL DEFAULT '',
 services_json TEXT NOT NULL DEFAULT '[]', message TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','reviewing','quoted','accepted','declined','closed')),
 created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS enquiries_date ON enquiries(created_at);
CREATE TABLE IF NOT EXISTS inventory (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, sku TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT 'Decor',
 description TEXT NOT NULL DEFAULT '', quantity_owned INTEGER NOT NULL DEFAULT 0 CHECK(quantity_owned>=0),
 price_cents INTEGER NOT NULL DEFAULT 0 CHECK(price_cents>=0), status TEXT NOT NULL DEFAULT 'active',
 image TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS quotes (
 id INTEGER PRIMARY KEY, ref TEXT NOT NULL UNIQUE, enquiry_id INTEGER REFERENCES enquiries(id) ON DELETE SET NULL,
 contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','sent','accepted','declined','expired')),
 notes TEXT NOT NULL DEFAULT '', valid_until TEXT,
 vat_bps INTEGER NOT NULL DEFAULT 810, discount_cents INTEGER NOT NULL DEFAULT 0 CHECK(discount_cents>=0),
 subtotal_cents INTEGER NOT NULL DEFAULT 0, tax_cents INTEGER NOT NULL DEFAULT 0,
 total_cents INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS quote_lines (
 id INTEGER PRIMARY KEY, quote_id INTEGER NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
 inventory_id INTEGER REFERENCES inventory(id) ON DELETE SET NULL,
 description TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
 unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents>=0), amount_cents INTEGER NOT NULL CHECK(amount_cents>=0)
);
CREATE TABLE IF NOT EXISTS quote_revisions (
 id INTEGER PRIMARY KEY, quote_id INTEGER NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
 version INTEGER NOT NULL, snapshot_json TEXT NOT NULL, actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT NOT NULL, UNIQUE(quote_id,version)
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'Event', city TEXT NOT NULL DEFAULT '',
 event_date TEXT NOT NULL, start_time TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'preparing' CHECK(status IN ('preparing','confirmed','completed','cancelled')),
 contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
 quote_id INTEGER REFERENCES quotes(id) ON DELETE SET NULL,
 image TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS events_date ON events(event_date);
CREATE TABLE IF NOT EXISTS reservations (
 id INTEGER PRIMARY KEY, inventory_id INTEGER NOT NULL REFERENCES inventory(id) ON DELETE RESTRICT,
 event_id INTEGER REFERENCES events(id) ON DELETE SET NULL,
 start_date TEXT NOT NULL, end_date TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
 status TEXT NOT NULL DEFAULT 'requested' CHECK(status IN ('requested','quoted','held','confirmed','cancelled')),
 created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0, CHECK(end_date>=start_date)
);
CREATE INDEX IF NOT EXISTS rental_overlap ON reservations(inventory_id,start_date,end_date,status);
CREATE TABLE IF NOT EXISTS collections (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, slug TEXT NOT NULL UNIQUE, description TEXT NOT NULL DEFAULT '',
 cover TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published')),
 display_order INTEGER NOT NULL DEFAULT 0, demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS collection_items (
 collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
 inventory_id INTEGER NOT NULL REFERENCES inventory(id) ON DELETE CASCADE,
 display_order INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(collection_id,inventory_id)
);
CREATE TABLE IF NOT EXISTS media (
 id INTEGER PRIMARY KEY, filename TEXT NOT NULL, path TEXT NOT NULL DEFAULT '', type TEXT NOT NULL DEFAULT 'image',
 alt TEXT NOT NULL DEFAULT '', external_url TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS site_content (
 key TEXT PRIMARY KEY, draft_json TEXT NOT NULL DEFAULT '{}', published_json TEXT NOT NULL DEFAULT '{}',
 updated_at TEXT, published_at TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 action TEXT NOT NULL, entity TEXT NOT NULL, entity_id INTEGER, details TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);
'''

# Version 2: real website intake (basket lines, consent, idempotency, quarantine) and website catalogue publishing.
# Every step is additive, so an existing prototype database upgrades in place without data loss.
V2_COLUMNS = {
    'enquiries': [
        ('reference', "TEXT"),
        ('occasion', "TEXT NOT NULL DEFAULT ''"),
        ('language', "TEXT NOT NULL DEFAULT ''"),
        ('consent_at', "TEXT"),
        ('privacy_version', "TEXT NOT NULL DEFAULT ''"),
        ('source', "TEXT NOT NULL DEFAULT 'admin'"),
        ('idempotency_key', "TEXT"),
        ('payload_hash', "TEXT NOT NULL DEFAULT ''"),
        ('quarantined', "INTEGER NOT NULL DEFAULT 0"),
        ('quarantine_reason', "TEXT NOT NULL DEFAULT ''"),
        ('internal_notes', "TEXT NOT NULL DEFAULT ''"),
    ],
    'inventory': [
        ('public_id', "TEXT"),
        ('web_category', "TEXT NOT NULL DEFAULT ''"),
        ('blurb', "TEXT NOT NULL DEFAULT ''"),
        ('details_json', "TEXT NOT NULL DEFAULT '[]'"),
        ('published', "INTEGER NOT NULL DEFAULT 0"),
        ('featured', "INTEGER NOT NULL DEFAULT 0"),
        ('display_order', "INTEGER NOT NULL DEFAULT 0"),
        # Partner-referral boundary (Phase 1B, not active): always 'in_house' today; 'partner' is reserved.
        ('fulfilment_type', "TEXT NOT NULL DEFAULT 'in_house'"),
        ('placeholder', "INTEGER NOT NULL DEFAULT 0"),
        # v4: made to order / on request (florals, balloon pieces, personalised items): no stock count, never capped
        ('made_to_order', "INTEGER NOT NULL DEFAULT 0"),
    ],
}
V2_SQL = '''
CREATE UNIQUE INDEX IF NOT EXISTS enquiries_reference ON enquiries(reference) WHERE reference IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS enquiries_idempotency ON enquiries(idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS inventory_public_id ON inventory(public_id) WHERE public_id IS NOT NULL AND public_id!='';
CREATE TABLE IF NOT EXISTS enquiry_items (
 id INTEGER PRIMARY KEY, enquiry_id INTEGER NOT NULL REFERENCES enquiries(id) ON DELETE CASCADE,
 product_id TEXT NOT NULL, name TEXT NOT NULL, category TEXT NOT NULL DEFAULT '',
 quantity INTEGER NOT NULL CHECK(quantity>0 AND quantity<=9999), note TEXT NOT NULL DEFAULT '',
 inventory_id INTEGER REFERENCES inventory(id) ON DELETE SET NULL,
 fulfilment_type TEXT NOT NULL DEFAULT 'in_house', position INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS enquiry_items_enquiry ON enquiry_items(enquiry_id);
CREATE TABLE IF NOT EXISTS catalogue_publications (
 id INTEGER PRIMARY KEY, version INTEGER NOT NULL UNIQUE, snapshot_json TEXT NOT NULL, item_count INTEGER NOT NULL,
 actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, published_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS intake_events (
 id INTEGER PRIMARY KEY, client_hash TEXT NOT NULL, outcome TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS intake_events_client ON intake_events(client_hash,created_at);
'''
# v3: one owner alert per enquiry, with its real delivery outcome (never assumed).
V3_SQL = '''
CREATE TABLE IF NOT EXISTS notifications (
 id INTEGER PRIMARY KEY, enquiry_id INTEGER NOT NULL REFERENCES enquiries(id) ON DELETE CASCADE,
 kind TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','sending','sent','failed','not_configured')),
 attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT NOT NULL DEFAULT '', provider_id TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, sent_at TEXT,
 UNIQUE(enquiry_id, kind)
);
CREATE INDEX IF NOT EXISTS notifications_status ON notifications(status);
'''


def _columns(c, table):
    return {r[1] for r in c.execute(f'PRAGMA table_info({table})')}


def migrate(c):
    if c.execute('PRAGMA user_version').fetchone()[0] >= SCHEMA_VERSION:
        return
    c.execute('BEGIN IMMEDIATE')
    try:
        for table, cols in V2_COLUMNS.items():
            have = _columns(c, table)
            for name, decl in cols:
                if name not in have:
                    c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {decl}')
        for stmt in [s.strip() for s in (V2_SQL + ';' + V3_SQL).split(';') if s.strip()]:
            c.execute(stmt)
        c.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
        c.execute('COMMIT')
    except Exception:
        c.execute('ROLLBACK')
        raise


PLACEHOLDER_PASSWORDS = ('USE_A_STRONG', 'CHOOSE_YOUR_OWN', 'YOUR_OWN_LONG', 'CHANGE_ME', 'PASSWORD')


def password_problem(pw: str) -> str | None:
    """None when acceptable: 12+ characters mixing three character types, or a 20+ character passphrase."""
    if len(pw) < 12:
        return 'Use at least 12 characters.'
    if any(pw.upper().startswith(x) for x in PLACEHOLDER_PASSWORDS):
        return 'Replace the example password from the documentation with your own.'
    kinds = sum(any(f(ch) for ch in pw) for f in (str.islower, str.isupper, str.isdigit, lambda ch: not ch.isalnum()))
    if len(pw) < 20 and kinds < 3:
        return 'Mix upper and lower case, digits or symbols, or use a passphrase of 20+ characters.'
    if len(set(pw)) < 6:
        return 'Use a less repetitive password.'
    return None


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600_000).hex()
    return salt, hashed


def secret_key(c) -> bytes:
    """HMAC key for form tokens and client hashing. TEH_SECRET_KEY wins; otherwise one is generated once and persisted."""
    env = os.environ.get('TEH_SECRET_KEY', '')
    if len(env) >= 32:
        return env.encode()
    row = c.execute("SELECT value FROM settings WHERE key='secret_key'").fetchone()
    if row:
        return row[0].encode()
    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('secret_key',?)", (secrets.token_hex(32),))
    return c.execute("SELECT value FROM settings WHERE key='secret_key'").fetchone()[0].encode()


def init_db():
    with connect() as c:
        c.executescript(SCHEMA)
        migrate(c)
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            pwd = os.environ.get('TEH_ADMIN_PASSWORD', '')
            problem = password_problem(pwd)
            if problem:
                raise RuntimeError('Set TEH_ADMIN_PASSWORD to a strong, unique password on first startup. ' + problem)
            salt, hashed = hash_password(pwd)
            c.execute('INSERT INTO users(username,password_salt,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                      (os.environ.get('TEH_ADMIN_USERNAME', 'owner'), salt, hashed, 'owner', utcnow()))
        for k, v in {'business_name': 'The Event House', 'business_email': '', 'business_phone': '',
                     'vat_rate': '', 'service_regions': 'Switzerland',  # VAT: not assumed until the owner confirms registration 'currency': 'CHF',
                     'site_integration_connected': 'false'}.items():
            c.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)', (k, v))
        secret_key(c)
        for k, v in {'hero': {'headline': 'One place. Every detail. Beautifully considered.', 'subheading': 'Planning, design, florals, décor and more, coordinated in one place', 'media_url': '', 'media_type': 'image'},
                     'services': {'heading': 'Every detail, considered'},
                     'footer': {'contact_text': 'Get in touch to begin planning'},
                     'gallery': {'intro': 'A collection of moments'},
                     'collections': {'intro': 'The art of gathering'}}.items():
            c.execute('INSERT OR IGNORE INTO site_content(key,draft_json,published_json,updated_at,published_at) VALUES(?,?,?,?,?)',
                      (k, json.dumps(v), json.dumps(v), utcnow(), None))
        if os.environ.get('TEH_SEED_DEMO', '0') == '1' and not c.execute('SELECT 1 FROM contacts LIMIT 1').fetchone():
            seed_demo(c)


def seed_demo(c):
    """Fictional records solely for visual/functional preview, never enabled in production."""
    now = datetime.now(timezone.utc)
    def dt(minutes): return (now - timedelta(minutes=minutes)).isoformat(timespec='seconds')
    people = [('Esther Rosen', 'esther@example.test'), ('Miriam Blum', 'miriam@example.test'),
              ('Daniel Levy', 'daniel@example.test'), ('Rachel & David', 'rachel@example.test'),
              ('Andrea Keller', 'andrea@example.test'), ('Sophie Martin', 'sophie@example.test')]
    for name, email in people:
        c.execute('INSERT INTO contacts(name,email,created_at,demo) VALUES(?,?,?,1)', (name, email, dt(120)))
    types = ['Wedding', 'Private celebration', 'Corporate or gala', 'Wedding', 'Corporate or gala', 'Other',
             'Private celebration', 'Corporate or gala', 'Wedding', 'Wedding', 'Corporate or gala', 'Other']
    statuses = ['new', 'new', 'reviewing', 'quoted', 'accepted', 'quoted', 'new', 'reviewing', 'accepted', 'quoted', 'closed', 'closed']
    for i in range(12):
        p = people[i % len(people)]
        c.execute('''INSERT INTO enquiries(contact_id,name,email,event_type,event_date,location,guest_range,status,created_at,demo,reference)
                     VALUES(?,?,?,?,?,?,?,?,?,1,?)''',
                  (i % 6 + 1, p[0], p[1], types[i], str((now + timedelta(days=i * 8 + 10)).date()),
                   ['Zurich', 'Geneva', 'Lucerne'][i % 3], '30 to 80', statuses[i],
                   dt([10, 42, 60, 220, 740, 2320, 4730, 7200, 10400, 17600, 24200, 36000][i]), f'EH-DEMO-{i + 1:02d}'))
    items = [('Crystal candle holders', 'Candles', 40, 2500, 'candles-01'), ('Ivory linen runner', 'Tablescapes', 30, 3800, 'linen-01'),
             ('Gold rim charger plates', 'Tableware', 180, 1200, 'plate-01'), ('Bud vase assortment', 'Florals', 80, 900, 'vase-01'),
             ('Velvet lounge chairs', 'Furniture', 25, 12000, 'chair-01'), ('Antique brass lantern', 'Lighting', 60, 2600, 'lantern-01')]
    for name, cat, qty, price, sku in items:
        c.execute('INSERT INTO inventory(name,category,quantity_owned,price_cents,sku,created_at,demo) VALUES(?,?,?,?,?,?,1)',
                  (name, cat, qty, price, sku, dt(10000)))
    events = [('Wedding – Rachel & David', 'Wedding', 'Zurich', 3, 'confirmed', '/admin/assets/event-wedding.webp'),
              ('Corporate Gala', 'Corporate', 'Geneva', 10, 'preparing', '/admin/assets/event-gala.webp'),
              ('Celebration – 50th Birthday', 'Private celebration', 'Lucerne', 18, 'confirmed', '/admin/assets/event-birthday.webp'),
              ('Autumn Reception', 'Corporate', 'Zurich', 21, 'confirmed', '/admin/assets/event-gala.webp'),
              ('Garden Wedding', 'Wedding', 'Geneva', 27, 'confirmed', '/admin/assets/event-wedding.webp'),
              ('Private Supper', 'Private celebration', 'Basel', 36, 'confirmed', '/admin/assets/event-birthday.webp'),
              ('Winter Wedding', 'Wedding', 'Lausanne', 50, 'confirmed', '/admin/assets/event-wedding.webp')]
    for title, category, city, days, status, image in events:
        d = str((now + timedelta(days=days)).date())
        c.execute('''INSERT INTO events(title,category,city,event_date,status,image,created_at,demo)
                     VALUES(?,?,?,?,?,?,?,1)''', (title, category, city, d, status, image, dt(3000)))
    for i in range(8):
        ref = f'TEH-2026-{i + 1:03d}'
        amount = 25000 * (i + 1)
        vat = round(amount * 0.081)
        when = dt([45, 650, 2250, 4400, 8700, 16000, 23800, 34000][i])
        c.execute('''INSERT INTO quotes(ref,enquiry_id,contact_id,status,notes,subtotal_cents,tax_cents,total_cents,created_at,updated_at,demo)
                     VALUES(?,?,?,?,?,?,?,?,?,?,1)''', (ref, i + 1, (i % 6) + 1, 'sent', 'Illustrative quote', amount, vat, amount + vat, when, when))
        qid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
        c.execute('INSERT INTO quote_lines(quote_id,description,quantity,unit_price_cents,amount_cents) VALUES(?,?,?,?,?)',
                  (qid, 'Event styling package', 1, amount, amount))
    for i in range(24):
        event_id = i % 7 + 1
        item_id = i % 6 + 1
        eventday = c.execute('SELECT event_date FROM events WHERE id=?', (event_id,)).fetchone()['event_date']
        c.execute('''INSERT INTO reservations(inventory_id,event_id,start_date,end_date,quantity,status,created_at,demo)
                     VALUES(?,?,?,?,?,'confirmed',?,1)''', (item_id, event_id, eventday, eventday, 1, dt(150)))
    c.execute('''INSERT INTO collections(title,slug,description,cover,status,display_order,demo)
                 VALUES('The Floral Edit','floral-edit','Soft blooms, warm candlelight and thoughtful details.','/admin/assets/collections-blooms.webp','published',1,1)''')
    c.execute('INSERT INTO collections(title,slug,description,status,display_order,demo) VALUES(?,?,?,?,?,1)',
              ('Timeless Tables', 'timeless-tables', 'A refined tablescape collection.', 'draft', 2))
    for i in [1, 2, 3, 4]:
        c.execute('INSERT INTO collection_items(collection_id,inventory_id,display_order) VALUES(1,?,?)', (i, i))
    c.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', ('demo_data', 'true'))
