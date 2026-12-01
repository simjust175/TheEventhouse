"""Owner workflow: website catalogue publishing and enquiry → quotation preparation (authenticated).

Catalogue release gate: only items that are real stock can reach the website. An item is
  placeholder  — imported design placeholder (not client stock); never published
  incomplete   — missing something a real listing needs (website ID, category, photo, description,
                 a quantity of at least 1, a price); never published
  ready        — publishable; it appears once "Show on website" is ticked and the owner publishes.
The live catalogue is also re-checked against current inventory on every request, so a piece that is
archived, set to zero stock or flagged as a placeholder after publishing disappears immediately.
"""
from __future__ import annotations
import json, re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
import db
from db import utcnow
from common import (current_user, one, rows, log, json_obj, int_in, WEB_CATEGORIES, WEB_CATEGORY_IDS)
import notify

router = APIRouter()
SITE_IMG = db.REPO / 'site' / 'assets' / 'img'
SEED = db.ROOT / 'seed' / 'site-catalogue.json'
SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
IMAGE_RE = re.compile(r'^(?:[a-z0-9][a-z0-9-]{0,80}|/media/[a-f0-9]{30})$')
LABELS = dict(WEB_CATEGORIES)


def site_image_keys():
    """Photos already in the website (both full and -sm variants present)."""
    if not SITE_IMG.is_dir():
        return []
    names = {p.stem for p in SITE_IMG.glob('*.webp')}
    return sorted(n for n in names if not n.endswith('-sm') and n + '-sm' in names)


def details_list(value):
    try:
        v = json.loads(value or '[]')
        return [str(x)[:160] for x in v if str(x).strip()][:8] if isinstance(v, list) else []
    except ValueError:
        return []


def stock_tracked(it) -> bool:
    """Rental stock is counted; made-to-order and partner-supplied pieces are requested for a quote instead, so the
    studio's stock count never hides or caps them."""
    return not it['made_to_order'] and it['fulfilment_type'] != 'partner'


def readiness(it: dict) -> dict:
    """{'state': 'placeholder'|'incomplete'|'ready', 'missing': [...]} for one inventory row."""
    missing = []
    tracked = stock_tracked({'made_to_order': it.get('made_to_order'), 'fulfilment_type': it.get('fulfilment_type')})
    if not SLUG_RE.fullmatch(it.get('public_id') or ''):
        missing.append('website ID')
    if it.get('web_category') not in WEB_CATEGORY_IDS:
        missing.append('website category')
    if not it.get('image'):
        missing.append('photo')
    if not (it.get('blurb') or it.get('description') or '').strip():
        missing.append('description')
    if tracked and (it.get('quantity_owned') or 0) < 1:
        missing.append('quantity owned')
    if tracked and (it.get('price_cents') or 0) < 1:
        missing.append('price')  # made-to-order pieces are priced per quotation
    if it.get('status') != 'active':
        missing.append('active status')
    state = 'placeholder' if it.get('placeholder') else ('incomplete' if missing else 'ready')
    return {'state': state, 'missing': missing}


def build_snapshot(c):
    """(snapshot, included rows, excluded): excluded lists items marked for the website that cannot be published."""
    marked = rows(c.execute("SELECT * FROM inventory WHERE published=1 AND status='active' ORDER BY display_order, id"))
    items, excluded = [], []
    for it in marked:
        r = readiness(it)
        if r['state'] == 'ready':
            items.append(it)
        else:
            excluded.append({'id': it['id'], 'name': it['name'], **r})
    products = []
    for it in items:
        p = {'id': it['public_id'], 'name': it['name'], 'cat': it['web_category'] if it['web_category'] in WEB_CATEGORY_IDS else 'decor',
             'img': it['image'] or None, 'blurb': it['blurb'] or it['description'][:400], 'details': details_list(it['details_json'])}
        if it['featured']:
            p['featured'] = True
        if stock_tracked(it):
            p['max'] = it['quantity_owned']  # an enquiry can never request more pieces than the studio owns
        products.append(p)
    return {'categories': _categories(products), 'products': products}, items, excluded


def _categories(products):
    used = {p['cat'] for p in products}
    return [{'id': k, 'label': v} for k, v in WEB_CATEGORIES if k in used]


def live_products(c, snap: dict) -> dict:
    """A published snapshot filtered by today's stock: archived, placeholder or out-of-stock rental pieces are
    withheld and quantity caps follow the current quantity owned. Made-to-order and partner pieces stay requestable
    without a cap. Rollbacks to older versions go through the same filter."""
    current = {r['public_id']: r for r in c.execute(
        "SELECT public_id,status,placeholder,quantity_owned,made_to_order,fulfilment_type FROM inventory "
        "WHERE public_id IS NOT NULL AND public_id!=''")}
    products = []
    for p in snap.get('products', []):
        r = current.get(p.get('id'))
        if not r or r['status'] != 'active' or r['placeholder']:
            continue
        p = {k: v for k, v in p.items() if k != 'max'}
        if stock_tracked(r):
            if r['quantity_owned'] < 1:
                continue  # out of stock: leaves the website until restocked
            p['max'] = r['quantity_owned']
        products.append(p)
    return {'categories': _categories(products), 'products': products}


def live_publication(c):
    row = c.execute("SELECT value FROM settings WHERE key='catalogue_live_version'").fetchone()
    version = int(row[0]) if row and str(row[0]).isdigit() else 0
    if not version:
        return None
    r = c.execute('SELECT * FROM catalogue_publications WHERE version=?', (version,)).fetchone()
    return dict(r) if r else None


@router.get('/api/catalogue/status')
def catalogue_status(user=Depends(current_user)):
    with db.connect() as c:
        snap, items, excluded = build_snapshot(c)
        live = live_publication(c)
        live_now = live_products(c, json.loads(live['snapshot_json'])) if live else None
        pubs = rows(c.execute('SELECT version,item_count,published_at FROM catalogue_publications ORDER BY version DESC LIMIT 20'))
        everything = rows(c.execute("SELECT * FROM inventory WHERE status='active'"))
    states = {it['id']: {**readiness(it), 'on_website': bool(it['published'])} for it in everything}
    count = lambda st: sum(1 for v in states.values() if v['state'] == st)
    pending = (json.loads(live['snapshot_json']) != snap) if live else bool(snap['products'])
    return {'live': {**{k: live[k] for k in ('version', 'item_count', 'published_at')},
                     'showing': len(live_now['products'])} if live else None,
            'ready_count': len(snap['products']), 'placeholder_count': count('placeholder'),
            'incomplete_count': count('incomplete'), 'publishable_count': count('ready'),
            'excluded': excluded[:50], 'readiness': states,
            'unpublished_changes': pending, 'publications': pubs, 'seed_available': SEED.is_file()}


@router.post('/api/catalogue/publish')
def catalogue_publish(user=Depends(current_user)):
    with db.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            snap, _, excluded = build_snapshot(c)
            if not snap['products']:
                raise HTTPException(409, 'Nothing to publish yet: no item is both marked “Show on website” and complete real stock '
                                         '(placeholders and incomplete items are never published).')
            version = c.execute('SELECT COALESCE(MAX(version),0)+1 FROM catalogue_publications').fetchone()[0]
            c.execute('INSERT INTO catalogue_publications(version,snapshot_json,item_count,actor_user_id,published_at) VALUES(?,?,?,?,?)',
                      (version, json.dumps(snap, ensure_ascii=False), len(snap['products']), user['id'], utcnow()))
            c.execute("INSERT INTO settings(key,value) VALUES('catalogue_live_version',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(version),))
            log(c, user, 'publish', 'catalogue', version, {'items': len(snap['products']), 'withheld': len(excluded)})
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK')
            raise
    return catalogue_status(user)


@router.post('/api/catalogue/live')
async def catalogue_set_live(req: Request, user=Depends(current_user)):
    """Roll back to an earlier published version, or 0 to show the website's built-in catalogue again."""
    version = int_in(json_obj(await req.json()).get('version'), 0)
    with db.connect() as c:
        if version and not c.execute('SELECT 1 FROM catalogue_publications WHERE version=?', (version,)).fetchone():
            raise HTTPException(404, 'Unknown catalogue version')
        c.execute("INSERT INTO settings(key,value) VALUES('catalogue_live_version',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(version),))
        log(c, user, 'set live version', 'catalogue', version)
    return catalogue_status(user)


@router.get('/api/catalogue/image-options')
def image_options(user=Depends(current_user)):
    uploads = db.uploads_dir()
    with db.connect() as c:
        media = rows(c.execute("SELECT id,filename,path,alt FROM media WHERE type='image' ORDER BY created_at DESC LIMIT 250"))
    out = []
    for m in media:
        stem = Path(m['path']).stem
        if (uploads / f'{stem}.webp').is_file() and (uploads / f'{stem}-sm.webp').is_file():
            out.append({'value': f'/media/{stem}', 'label': m['filename'], 'alt': m['alt']})
    return {'site': site_image_keys(), 'media': out,
            'categories': [{'id': k, 'label': v} for k, v in WEB_CATEGORIES]}


@router.post('/api/catalogue/import-site')
def import_site_listings(user=Depends(current_user)):
    """Copy the website's built-in listings into inventory as flagged placeholders (not on the website) the owner then
    replaces with real names, photos, prices and quantities before unticking "Placeholder"."""
    if not SEED.is_file():
        raise HTTPException(404, 'No website catalogue seed found')
    seed = json.loads(SEED.read_text(encoding='utf-8'))
    added = 0
    with db.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            for i, p in enumerate(seed.get('products', [])):
                if not SLUG_RE.fullmatch(str(p.get('id', ''))) or c.execute('SELECT 1 FROM inventory WHERE public_id=?', (p['id'],)).fetchone():
                    continue
                cat = p.get('cat') if p.get('cat') in WEB_CATEGORY_IDS else 'decor'
                c.execute('''INSERT INTO inventory(name,sku,category,description,quantity_owned,price_cents,status,image,created_at,
                               public_id,web_category,blurb,details_json,published,featured,display_order,placeholder)
                             VALUES(?,?,?,?,0,0,'active',?,?,?,?,?,?,0,?,?,1)''',
                          (str(p.get('name', p['id']))[:250], '', LABELS.get(cat, 'Decor'), '', p.get('img') or '', utcnow(),
                           p['id'], cat, str(p.get('blurb', ''))[:600], json.dumps([str(x) for x in p.get('details', [])][:8]),
                           1 if p.get('featured') else 0, i))
                added += 1
            log(c, user, 'import website listings', 'inventory', None, {'added': added})
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK')
            raise
    return {'added': added}


# ---------------------------------------------------------------------------
# Enquiry workflow
# ---------------------------------------------------------------------------
def availability(c, inventory_id, day):
    owned = c.execute('SELECT quantity_owned FROM inventory WHERE id=?', (inventory_id,)).fetchone()
    if not owned:
        return None
    reserved = c.execute('''SELECT COALESCE(SUM(quantity),0) FROM reservations WHERE inventory_id=?
                            AND status IN ('held','confirmed') AND start_date<=? AND end_date>=?''',
                         (inventory_id, day, day)).fetchone()[0] if day else 0
    return {'owned': owned[0], 'reserved': reserved, 'available': max(0, owned[0] - reserved), 'date': day}


@router.get('/api/enquiries/{id}/detail')
def enquiry_detail(id: int, user=Depends(current_user)):
    with db.connect() as c:
        e = one(c, 'enquiries', id)
        e.pop('idempotency_key', None)
        e.pop('payload_hash', None)
        try:
            e['services'] = json.loads(e.get('services_json') or '[]')
        except ValueError:
            e['services'] = []
        items = rows(c.execute('''SELECT ei.*, i.price_cents, i.quantity_owned, i.status AS inventory_status, i.placeholder,
                                  i.made_to_order
                                  FROM enquiry_items ei LEFT JOIN inventory i ON i.id=ei.inventory_id
                                  WHERE ei.enquiry_id=? ORDER BY ei.position, ei.id''', (id,)))
        for it in items:
            tracked = it['inventory_id'] and not it['made_to_order'] and it['fulfilment_type'] != 'partner'
            av = availability(c, it['inventory_id'], e['event_date']) if tracked else None
            it['availability'] = av
            it['shortfall'] = bool(av and av['owned'] and it['quantity'] > av['available'])
        e['items'] = items
        e['quotes'] = rows(c.execute('SELECT id,ref,status,total_cents,created_at FROM quotes WHERE enquiry_id=? ORDER BY id DESC', (id,)))
        e['notification'] = notify.status_for(c, id)
    return e


@router.post('/api/enquiries/{id}/notify')
def enquiry_notify_retry(id: int, req: Request, user=Depends(current_user)):
    """Owner-triggered retry of a failed or unconfigured new-enquiry alert. Never re-sends a delivered one."""
    with db.connect() as c:
        e = one(c, 'enquiries', id)
        if e['quarantined']:
            raise HTTPException(409, 'Held enquiries do not send alerts.')
        n = notify.status_for(c, id)
        if n and n['status'] == 'sent':
            raise HTTPException(409, 'The alert for this enquiry was already delivered.')
        if not n:
            notify.create(c, id)
        else:
            c.execute("UPDATE notifications SET status='pending' WHERE enquiry_id=? AND kind=? AND status!='sending'", (id, notify.KIND))
        log(c, user, 'retry alert', 'enquiries', id)
    status = notify.deliver(id, str(req.base_url))
    with db.connect() as c:
        return {'status': status, 'notification': notify.status_for(c, id)}


@router.patch('/api/enquiries/{id}/triage')
async def enquiry_triage(id: int, req: Request, user=Depends(current_user)):
    """Owner notes and spam quarantine release/flag — kept separate from customer-submitted fields."""
    d = json_obj(await req.json())
    with db.connect() as c:
        one(c, 'enquiries', id)
        if 'internal_notes' in d:
            c.execute('UPDATE enquiries SET internal_notes=? WHERE id=?', (str(d['internal_notes'])[:4000], id))
        if 'quarantined' in d:
            flag = 1 if d['quarantined'] else 0
            c.execute("UPDATE enquiries SET quarantined=?, quarantine_reason=CASE WHEN ?=1 THEN 'marked by owner' ELSE quarantine_reason END WHERE id=?",
                      (flag, flag, id))
        log(c, user, 'triage', 'enquiries', id, {k: d[k] for k in ('quarantined',) if k in d})
    return enquiry_detail(id, user)


@router.get('/api/enquiries/{id}/quote-draft')
def quote_draft(id: int, user=Depends(current_user)):
    """Pre-filled quotation lines from the customer's basket. Prices come from inventory; the owner reviews everything."""
    e = enquiry_detail(id, user)
    lines = [{'description': it['name'] + (f" ({it['note']})" if it['note'] else ''), 'quantity': it['quantity'],
              'unit_price_cents': it['price_cents'] or 0, 'inventory_id': it['inventory_id']} for it in e['items']]
    if not lines:
        lines = [{'description': 'Event design and styling', 'quantity': 1, 'unit_price_cents': 0, 'inventory_id': None}]
    return {'enquiry_id': id, 'contact_id': e['contact_id'], 'lines': lines,
            'notes': f"Prepared for enquiry {e.get('reference') or '#' + str(id)}" + (f" · event date {e['event_date']}" if e['event_date'] else '')}
