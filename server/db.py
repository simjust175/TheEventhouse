"""The Event House Admin: SQLite persistence and opt-in, clearly labelled demo data."""
from __future__ import annotations
import os, sqlite3, json, hashlib, secrets
from pathlib import Path
from datetime import datetime, timezone, timedelta, date

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('TEH_DATABASE', str(ROOT / 'data' / 'admin.sqlite3')))


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_PATH), timeout=20, isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('PRAGMA busy_timeout=10000')
    return c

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


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600_000).hex()
    return salt, hashed


def init_db():
    c=connect()
    try:
        c.executescript(SCHEMA)
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            pwd = os.environ.get('TEH_ADMIN_PASSWORD', '')
            if len(pwd) < 12:
                raise RuntimeError('Set TEH_ADMIN_PASSWORD to a unique password of at least 12 characters on first startup.')
            salt, hashed=hash_password(pwd)
            c.execute('INSERT INTO users(username,password_salt,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                      (os.environ.get('TEH_ADMIN_USERNAME', 'owner'),salt,hashed,'owner',utcnow()))
        for k,v in {'business_name':'The Event House','business_email':'','business_phone':'',
                    'vat_rate':'8.1','service_regions':'Switzerland','currency':'CHF',
                    'site_integration_connected':'false'}.items():
            c.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',(k,v))
        for k,v in {'hero': {'headline':'Design the moment, in every detail','subheading':'Event design, florals and curated décor rentals','media_url':'','media_type':'image'},
                    'services': {'heading':'Every detail, considered'},
                    'footer': {'contact_text':'Get in touch to begin planning'},
                    'gallery':{'intro':'A collection of moments'},
                    'collections':{'intro':'The art of gathering'}}.items():
            c.execute('INSERT OR IGNORE INTO site_content(key,draft_json,published_json,updated_at,published_at) VALUES(?,?,?,?,?)',
                      (k,json.dumps(v),json.dumps(v),utcnow(),None))
        if os.environ.get('TEH_SEED_DEMO','0')=='1' and not c.execute('SELECT 1 FROM contacts LIMIT 1').fetchone():
            seed_demo(c)
    finally: c.close()


def seed_demo(c):
    """Fictional records solely for visual/functional preview, never enabled in production."""
    now=datetime.now(timezone.utc)
    def dt(minutes): return (now-timedelta(minutes=minutes)).isoformat(timespec='seconds')
    people=[('Esther Rosen','esther@example.test'),('Miriam Blum','miriam@example.test'),
            ('Daniel Levy','daniel@example.test'),('Rachel & David','rachel@example.test'),
            ('Andrea Keller','andrea@example.test'),('Sophie Martin','sophie@example.test')]
    for name,email in people:
        c.execute('INSERT INTO contacts(name,email,created_at,demo) VALUES(?,?,?,1)',(name,email,dt(120)))
    types=['Wedding','Private celebration','Corporate','Wedding','Gala','Florals','Private celebration','Corporate','Wedding','Wedding','Corporate','Florals']
    statuses=['new','new','reviewing','quoted','accepted','quoted','new','reviewing','accepted','quoted','closed','closed']
    for i in range(12):
        p=people[i%len(people)]
        c.execute('''INSERT INTO enquiries(contact_id,name,email,event_type,event_date,location,guest_range,status,created_at,demo)
                     VALUES(?,?,?,?,?,?,?,?,?,1)''',
                  (i%6+1,p[0],p[1],types[i],str((now+timedelta(days=i*8+10)).date()),
                   ['Brussels','Antwerp','Ghent'][i%3],'30-80',statuses[i],dt([10,42,60,220,740,2320,4730,7200,10400,17600,24200,36000][i])))
    items=[('Crystal candle holders','Candles',40,2500,'candles-01'),('Ivory linen runner','Tablescapes',30,3800,'linen-01'),
           ('Gold rim charger plates','Tableware',180,1200,'plate-01'),('Bud vase assortment','Florals',80,900,'vase-01'),
           ('Velvet lounge chairs','Furniture',25,12000,'chair-01'),('Antique brass lantern','Lighting',60,2600,'lantern-01')]
    for name,cat,qty,price,sku in items:
        c.execute('INSERT INTO inventory(name,category,quantity_owned,price_cents,sku,created_at,demo) VALUES(?,?,?,?,?,?,1)',
                  (name,cat,qty,price,sku,dt(10000)))
    events=[('Wedding – Rachel & David','Wedding','Brussels',3,'confirmed','/assets/event-wedding.webp'),
            ('Corporate Gala','Corporate','Antwerp',10,'preparing','/assets/event-gala.webp'),
            ('Celebration – 50th Birthday','Private celebration','Ghent',18,'confirmed','/assets/event-birthday.webp'),
            ('Autumn Reception','Corporate','Zurich',21,'confirmed','/assets/event-gala.webp'),
            ('Garden Wedding','Wedding','Geneva',27,'confirmed','/assets/event-wedding.webp'),
            ('Private Supper','Private celebration','Basel',36,'confirmed','/assets/event-birthday.webp'),
            ('Winter Wedding','Wedding','Lausanne',50,'confirmed','/assets/event-wedding.webp')]
    # Use upcoming dates; screenshot date labels are illustrative.
    for title,category,city,days,status,image in events:
        d=str((now+timedelta(days=days)).date())
        c.execute('''INSERT INTO events(title,category,city,event_date,status,image,created_at,demo)
                     VALUES(?,?,?,?,?,?,?,1)''',(title,category,city,d,status,image,dt(3000)))
    for i in range(8):
        st='sent' if i<8 else 'draft'
        ref=f'TEH-2026-{i+1:03d}'
        amount=25000*(i+1)
        vat=round(amount*0.081)
        c.execute('''INSERT INTO quotes(ref,enquiry_id,contact_id,status,notes,subtotal_cents,tax_cents,total_cents,created_at,updated_at,demo)
                     VALUES(?,?,?,?,?,?,?,?,?,?,1)''',(ref,i+1,(i%6)+1,st,'Illustrative quote',amount,vat,amount+vat,dt([45,650,2250,4400,8700,16000,23800,34000][i]),dt([45,650,2250,4400,8700,16000,23800,34000][i])))
        qid=c.execute('SELECT last_insert_rowid()').fetchone()[0]
        c.execute('INSERT INTO quote_lines(quote_id,description,quantity,unit_price_cents,amount_cents) VALUES(?,?,?,?,?)',
                  (qid,'Event styling package',1,amount,amount))
    for i in range(24):
        event_id=i%7+1
        item_id=i%6+1
        eventday=c.execute('SELECT event_date FROM events WHERE id=?',(event_id,)).fetchone()['event_date']
        c.execute('''INSERT INTO reservations(inventory_id,event_id,start_date,end_date,quantity,status,created_at,demo)
                     VALUES(?,?,?,?,?,'confirmed',?,1)''',
                  (item_id,event_id,eventday,eventday,1,dt(150)))
    c.execute('''INSERT INTO collections(title,slug,description,cover,status,display_order,demo)
                 VALUES('The Floral Edit','floral-edit','Soft blooms, warm candlelight and thoughtful details.','/assets/collections-blooms.webp','published',1,1)''')
    c.execute('INSERT INTO collections(title,slug,description,status,display_order,demo) VALUES(?,?,?,?,?,1)',
              ('Timeless Tables','timeless-tables','A refined tablescape collection.','draft',2))
    for i in [1,2,3,4]: c.execute('INSERT INTO collection_items(collection_id,inventory_id,display_order) VALUES(1,?,?)',(i,i))
    c.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',('demo_data','true'))
