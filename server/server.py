"""The Event House Admin — isolated, authenticated FastAPI/SQLite staging backend.

All writes use a same-origin CSRF header. No external email, payment, or public-site
publishing is silently simulated. Demo records are opt-in and marked as such.
"""
from __future__ import annotations
import os, re, io, json, time, secrets, hashlib, hmac, sqlite3
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from fastapi import FastAPI, Request, Response, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from db import ROOT, DB_PATH, connect, init_db, hash_password, utcnow

STATIC=ROOT/'static'; UPLOADS=ROOT/'data'/'uploads'; UPLOADS.mkdir(parents=True,exist_ok=True)
@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
app=FastAPI(title='The Event House — Private Admin',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.mount('/assets',StaticFiles(directory=str(STATIC/'assets')),name='assets')


def rows(cursor): return [dict(x) for x in cursor.fetchall()]
def one(c,table,id):
    r=c.execute(f'SELECT * FROM {table} WHERE id=?',(id,)).fetchone()
    if not r: raise HTTPException(404,f'{table[:-1].title()} not found')
    return dict(r)
def clean(value,limit=250):return str(value or '').strip()[:limit]
def int_in(value,low=0,high=10**9):
    try:
        n=int(value)
        if n<low or n>high:raise ValueError()
        return n
    except (TypeError,ValueError):raise HTTPException(422,'Invalid numeric value')
def valid_date(value,required=False):
    if not value:
        if required: raise HTTPException(422,'A date is required')
        return None
    try:return date.fromisoformat(value).isoformat()
    except (TypeError,ValueError):raise HTTPException(422,'Invalid ISO date')
def email_addr(s):
    v=clean(s,254).lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',v):raise HTTPException(422,'Valid email is required')
    return v
def log(c,user,action,entity,id=None,details=None):
    c.execute('INSERT INTO audit(actor_user_id,action,entity,entity_id,details,created_at) VALUES(?,?,?,?,?,?)',
              (user['id'],action,entity,id,json.dumps(details or {}),utcnow()))

def current_user(req:Request):
    token=req.cookies.get('teh_session','')
    if not token:raise HTTPException(401,'Sign in required')
    digest=hashlib.sha256(token.encode()).hexdigest()
    with connect() as c:
        row=c.execute('''SELECT u.id,u.username,u.role,s.csrf FROM sessions s
                         JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?''',
                      (digest,utcnow())).fetchone()
        if not row:raise HTTPException(401,'Session expired')
        user=dict(row)
    if req.method not in ('GET','HEAD','OPTIONS'):
        csrf=req.headers.get('x-csrf-token','')
        if not hmac.compare_digest(csrf,user['csrf']):raise HTTPException(403,'Invalid CSRF token')
        origin=req.headers.get('origin')
        if origin and origin.rstrip('/')!=str(req.base_url).rstrip('/'):
            raise HTTPException(403,'Cross-origin writes are not allowed')
    return user

def json_obj(data):
    return data if isinstance(data,dict) else {}

@app.get('/')
def index():return FileResponse(STATIC/'index.html',headers={'Cache-Control':'no-store','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff'})
@app.get('/api/health')
def health():return {'status':'ok','app':'event-house-admin','public_intake_enabled':os.environ.get('TEH_PUBLIC_INTAKE','0')=='1'}

_LOGIN_ATTEMPTS={}
@app.post('/api/auth/login')
async def login(req:Request,response:Response):
    data=json_obj(await req.json()); username=clean(data.get('username',''),100); pw=data.get('password','')
    ip=req.client.host if req.client else 'unknown'
    recent=[t for t in _LOGIN_ATTEMPTS.get(ip,[]) if time.time()-t<300]
    if len(recent)>=8:raise HTTPException(429,'Too many attempts; try again later')
    with connect() as c:
        rec=c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
        if not rec:
            _LOGIN_ATTEMPTS[ip]=recent+[time.time()]
            raise HTTPException(401,'Incorrect login')
        salt=rec['password_salt']; digest=hash_password(pw,salt)[1]
        if not hmac.compare_digest(digest,rec['password_hash']):
            _LOGIN_ATTEMPTS[ip]=recent+[time.time()]
            raise HTTPException(401,'Incorrect login')
        _LOGIN_ATTEMPTS.pop(ip,None)
        tok=secrets.token_urlsafe(48); csrf=secrets.token_urlsafe(32)
        c.execute('INSERT INTO sessions(token_hash,user_id,csrf,expires_at) VALUES(?,?,?,?)',
                  (hashlib.sha256(tok.encode()).hexdigest(),rec['id'],csrf,(datetime.now(timezone.utc)+timedelta(hours=12)).isoformat(timespec='seconds')))
    response.set_cookie('teh_session',tok,httponly=True,samesite='strict',secure=(req.url.scheme=='https'),max_age=12*3600,path='/')
    return {'username':username,'role':rec['role'],'csrf':csrf}

@app.get('/api/auth/me')
def me(user=Depends(current_user)):
    return {'username':user['username'],'role':user['role'],'csrf':user['csrf']}

@app.post('/api/auth/logout')
def logout(req:Request,response:Response,user=Depends(current_user)):
    token=req.cookies.get('teh_session','')
    with connect() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie('teh_session',path='/')
    return {'ok':True}

@app.get('/api/overview')
def overview(user=Depends(current_user)):
    today=date.today().isoformat(); cutoff=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
    previous=(datetime.now(timezone.utc)-timedelta(days=60)).isoformat()
    with connect() as c:
        def ct(sql,args=()):return c.execute(sql,args).fetchone()[0]
        metrics=[
          ('New Enquiries',ct('SELECT COUNT(*) FROM enquiries WHERE created_at>=?',(cutoff,)),ct('SELECT COUNT(*) FROM enquiries WHERE created_at>=? AND created_at<?',(previous,cutoff))),
          ('Quotes Sent',ct("SELECT COUNT(*) FROM quotes WHERE status IN ('sent','accepted') AND created_at>=?",(cutoff,)),ct("SELECT COUNT(*) FROM quotes WHERE status IN ('sent','accepted') AND created_at>=? AND created_at<?",(previous,cutoff))),
          ('Confirmed Events',ct("SELECT COUNT(*) FROM events WHERE status='confirmed' AND event_date>=?",(today,)),None),
          ('Rental Bookings',ct("SELECT COUNT(*) FROM reservations WHERE status='confirmed'"),None)
        ]
        m=[]
        for title,value,prior in metrics:
            trend=(round((value-prior)*100/prior) if prior else None) if prior is not None else None
            # The eight chart points are real interval counts, never fabricated trends.
            spark=[]
            for i in range(8):
                if title in ('New Enquiries','Quotes Sent'):
                    end_dt=datetime.now(timezone.utc)-timedelta(days=(7-i)*4)
                    start_dt=end_dt-timedelta(days=4)
                    if title=='New Enquiries':
                        count=ct('SELECT COUNT(*) FROM enquiries WHERE created_at>=? AND created_at<?',(start_dt.isoformat(),end_dt.isoformat()))
                    else:
                        count=ct("SELECT COUNT(*) FROM quotes WHERE status IN ('sent','accepted') AND created_at>=? AND created_at<?",(start_dt.isoformat(),end_dt.isoformat()))
                else:
                    start_d=(date.today()+timedelta(days=i*7)).isoformat()
                    end_d=(date.today()+timedelta(days=(i+1)*7)).isoformat()
                    if title=='Confirmed Events':
                        count=ct("SELECT COUNT(*) FROM events WHERE status='confirmed' AND event_date>=? AND event_date<?",(start_d,end_d))
                    else:
                        count=ct("SELECT COUNT(*) FROM reservations WHERE status='confirmed' AND start_date>=? AND start_date<?",(start_d,end_d))
                spark.append(count)
            m.append({'label':title,'value':value,'trend':trend,'previous':prior,'spark':spark})
        ev=rows(c.execute('''SELECT e.*,ct.name AS contact_name FROM events e LEFT JOIN contacts ct ON e.contact_id=ct.id
                             WHERE e.event_date>=? AND e.status!='cancelled' ORDER BY e.event_date ASC LIMIT 4''',(today,)))
        eq=rows(c.execute('SELECT * FROM enquiries ORDER BY created_at DESC LIMIT 4'))
        new=ct("SELECT COUNT(*) FROM enquiries WHERE status='new'")
        demo=c.execute("SELECT value FROM settings WHERE key='demo_data'").fetchone()
    return {'metrics':m,'events':ev,'enquiries':eq,'new_count':new,'demo':bool(demo and demo[0]=='true'),
            'today':today,'currency':'CHF'}

ENTITIES={
'contacts': {'fields':['name','email','phone','company','notes'],'required':['name'],'search':['name','email','company']},
'enquiries':{'fields':['name','email','phone','contact_id','event_type','event_date','location','guest_range','services_json','message','status'], 'required':['name','email'],'search':['name','email','event_type','location']},
'events':{'fields':['title','category','city','event_date','start_time','status','contact_id','quote_id','image','notes'],'required':['title','event_date'],'search':['title','category','city']},
'inventory':{'fields':['name','sku','category','description','quantity_owned','price_cents','status','image'],'required':['name'],'search':['name','sku','category']},
'collections':{'fields':['title','slug','description','cover','status','display_order'],'required':['title'],'search':['title','description']}
}
STATUS={
'enquiries':{'new','reviewing','quoted','accepted','declined','closed'},
'events':{'preparing','confirmed','completed','cancelled'},
'inventory':{'active','archived'},
'collections':{'draft','published'}
}

def checked_entity(entity,data,partial=False):
    config=ENTITIES[entity]
    valid={k:data[k] for k in config['fields'] if k in data}
    if not partial:
        for required in config['required']:
            if not valid.get(required):raise HTTPException(422,f'{required} is required')
    for k,v in list(valid.items()):
        if k in ('contact_id','quote_id'):
            valid[k]=int_in(v,1) if v not in ('',None) else None
        elif k in ('quantity_owned','price_cents','display_order'):
            valid[k]=int_in(v)
        elif k in ('event_date',): valid[k]=valid_date(v,required=(entity=='events'))
        elif k=='status':
            if v not in STATUS[entity]:raise HTTPException(422,'Unsupported status')
        elif k=='email':
            valid[k]=email_addr(v) if entity=='enquiries' else clean(v,254)
        elif k=='services_json':
            if isinstance(v,list):valid[k]=json.dumps(v)
            elif isinstance(v,str):
                try:
                    if not isinstance(json.loads(v),list):raise ValueError()
                    valid[k]=v
                except (ValueError,TypeError):raise HTTPException(422,'Invalid services list')
            else:raise HTTPException(422,'Invalid services list')
        else:valid[k]=clean(v,3000 if k in ('description','message','notes') else 250)
    if entity=='collections' and not partial and not valid.get('slug'):
        valid['slug']=re.sub(r'[^a-z0-9]+','-',valid['title'].lower()).strip('-') or secrets.token_hex(3)
    return valid

@app.get('/api/records/{entity}')
def list_entity(entity:str,q:str='',status:str='',limit:int=100,user=Depends(current_user)):
    if entity not in ENTITIES:raise HTTPException(404)
    cfg=ENTITIES[entity]; limit=min(max(limit,1),250)
    where=[];args=[]
    if q:
        where.append('('+ ' OR '.join(f'{field} LIKE ?' for field in cfg['search']) +')');args += ['%'+q[:120]+'%']*len(cfg['search'])
    if status and entity in STATUS:
        where.append('status=?');args.append(status)
    sql='SELECT * FROM '+entity
    if where:sql+=' WHERE '+' AND '.join(where)
    sql+=' ORDER BY '+('created_at DESC' if entity not in ('events','collections') else ('event_date ASC' if entity=='events' else 'display_order, id'))+' LIMIT ?';args.append(limit)
    with connect() as c: data=rows(c.execute(sql,args))
    return {'items':data,'total':len(data)}

@app.get('/api/records/{entity}/{id}')
def get_entity(entity:str,id:int,user=Depends(current_user)):
    if entity not in ENTITIES:raise HTTPException(404)
    with connect() as c:
        rec=one(c,entity,id)
        if entity=='collections':rec['item_ids']=[x[0] for x in c.execute('SELECT inventory_id FROM collection_items WHERE collection_id=? ORDER BY display_order',(id,)).fetchall()]
    return rec

@app.post('/api/records/{entity}',status_code=201)
async def create_entity(entity:str,req:Request,user=Depends(current_user)):
    if entity not in ENTITIES:raise HTTPException(404)
    data=checked_entity(entity,json_obj(await req.json()))
    if entity=='enquiries' and not data.get('status'):data['status']='new'
    if entity=='enquiries' and not data.get('contact_id'):
        with connect() as c:
            r=c.execute('SELECT id FROM contacts WHERE email=? LIMIT 1',(data['email'],)).fetchone()
            if r:data['contact_id']=r['id']
    if entity in ('contacts','enquiries','inventory','events'):data['created_at']=utcnow()
    if entity=='events' and not data.get('status'):data['status']='preparing'
    if entity=='collections' and not data.get('status'):data['status']='draft'
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            cols=list(data); cur=c.execute(f'INSERT INTO {entity}('+','.join(cols)+') VALUES('+','.join('?' for _ in cols)+')',list(data.values()))
            id=cur.lastrowid
            if entity=='enquiries' and not data.get('contact_id'):
                co=c.execute('INSERT INTO contacts(name,email,phone,created_at) VALUES(?,?,?,?)',
                    (data['name'],data['email'],data.get('phone',''),utcnow())).lastrowid
                c.execute('UPDATE enquiries SET contact_id=? WHERE id=?',(co,id))
            if entity=='collections':
                for j,item in enumerate((await req.json()).get('item_ids',[])):
                    c.execute('INSERT INTO collection_items(collection_id,inventory_id,display_order) VALUES(?,?,?)',(id,int_in(item,1),j))
            log(c,user,'create',entity,id)
            c.execute('COMMIT')
            rec=one(c,entity,id)
        except sqlite3.IntegrityError:
            c.execute('ROLLBACK')
            raise HTTPException(409,'Duplicate or related record constraint')
        except Exception:
            c.execute('ROLLBACK');raise
    return rec

@app.patch('/api/records/{entity}/{id}')
async def patch_entity(entity:str,id:int,req:Request,user=Depends(current_user)):
    if entity not in ENTITIES:raise HTTPException(404)
    payload=json_obj(await req.json());data=checked_entity(entity,payload,partial=True)
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            one(c,entity,id)
            if entity=='inventory' and 'quantity_owned' in data:
                # Reject stock reductions that would overbook any date range.
                change_events=[]
                for r in c.execute("SELECT start_date,end_date,quantity FROM reservations WHERE inventory_id=? AND status IN ('held','confirmed')",(id,)):
                    change_events.append((r['start_date'],r['quantity']))
                    change_events.append(((date.fromisoformat(r['end_date'])+timedelta(days=1)).isoformat(),-r['quantity']))
                running=peak=0
                for _,delta in sorted(change_events):
                    running+=delta;peak=max(peak,running)
                if data['quantity_owned']<peak:
                    raise HTTPException(409,f'Cannot lower stock below {peak}: existing confirmed or held reservations would be overbooked')
            if data:
                try:c.execute(f'UPDATE {entity} SET '+', '.join(f'{k}=?' for k in data)+' WHERE id=?',list(data.values())+[id])
                except sqlite3.IntegrityError:raise HTTPException(409,'Duplicate or related record constraint')
            if entity=='collections' and 'item_ids' in payload:
                c.execute('DELETE FROM collection_items WHERE collection_id=?',(id,))
                for j,item in enumerate(payload['item_ids']):
                    c.execute('INSERT INTO collection_items(collection_id,inventory_id,display_order) VALUES(?,?,?)',(id,int_in(item,1),j))
            log(c,user,'update',entity,id)
            rec=one(c,entity,id)
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK');raise
    return rec

@app.delete('/api/records/{entity}/{id}')
def delete_entity(entity:str,id:int,user=Depends(current_user)):
    if entity not in ENTITIES:raise HTTPException(404)
    with connect() as c:
        one(c,entity,id)
        if entity=='events' and c.execute("SELECT 1 FROM reservations WHERE event_id=? AND status IN ('held','confirmed') LIMIT 1",(id,)).fetchone():
            raise HTTPException(409,'This event has active reservations. Cancel or reassign them before deleting.')
        try:c.execute(f'DELETE FROM {entity} WHERE id=?',(id,))
        except sqlite3.IntegrityError:raise HTTPException(409,'Record is in use; remove its active associations first')
        log(c,user,'delete',entity,id)
    return {'ok':True}


def quote_math(lines,discount_cents,vat_bps):
    subtotal=sum(x['amount_cents'] for x in lines)
    if discount_cents>subtotal:raise HTTPException(422,'Discount cannot exceed subtotal')
    taxable=subtotal-discount_cents
    vat=int((Decimal(taxable)*Decimal(vat_bps)/Decimal(10000)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    return {'subtotal_cents':subtotal,'tax_cents':vat,'total_cents':taxable+vat}

def validate_lines(payload):
    if not isinstance(payload,list) or not payload:raise HTTPException(422,'At least one quote line is required')
    checked=[]
    for x in payload[:100]:
        name=clean(x.get('description'),200)
        if not name:raise HTTPException(422,'Line description is required')
        quantity=int_in(x.get('quantity'),1,100000)
        price=int_in(x.get('unit_price_cents'),0,1000000000)
        item=x.get('inventory_id')
        checked.append({'description':name,'quantity':quantity,'unit_price_cents':price,
                        'amount_cents':quantity*price,'inventory_id':int_in(item,1) if item else None})
    return checked

def quote_with_lines(c,id):
    o=one(c,'quotes',id)
    o['lines']=rows(c.execute('SELECT * FROM quote_lines WHERE quote_id=? ORDER BY id',(id,)))
    c1=c.execute('SELECT name FROM contacts WHERE id=?',(o['contact_id'],)).fetchone() if o['contact_id'] else None
    o['contact_name']=c1['name'] if c1 else None
    return o

@app.get('/api/quotes')
def quote_list(q:str='',status:str='',user=Depends(current_user)):
    with connect() as c:
        sql='''SELECT q.*,c.name AS contact_name FROM quotes q LEFT JOIN contacts c ON c.id=q.contact_id WHERE 1=1'''
        args=[]
        if q:sql+=' AND (q.ref LIKE ? OR c.name LIKE ?)';args.extend(['%'+q[:100]+'%']*2)
        if status:sql+=' AND q.status=?';args.append(status)
        sql+=' ORDER BY q.created_at DESC LIMIT 250'
        out=rows(c.execute(sql,args))
    return {'items':out,'total':len(out)}

@app.get('/api/quotes/{id}')
def quote_get(id:int,user=Depends(current_user)):
    with connect() as c:return quote_with_lines(c,id)

@app.post('/api/quotes',status_code=201)
async def quote_create(req:Request,user=Depends(current_user)):
    payload=json_obj(await req.json());lines=validate_lines(payload.get('lines',[]))
    discount=int_in(payload.get('discount_cents',0))
    vat=int_in(payload.get('vat_bps',810),0,10000)
    math=quote_math(lines,discount,vat)
    enquiry_id=int_in(payload['enquiry_id'],1) if payload.get('enquiry_id') else None
    contact_id=int_in(payload['contact_id'],1) if payload.get('contact_id') else None
    valid=valid_date(payload.get('valid_until'))
    ref='TEH-'+date.today().strftime('%Y')+'-'+secrets.token_hex(3).upper()
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            id=c.execute('''INSERT INTO quotes(ref,enquiry_id,contact_id,notes,valid_until,vat_bps,discount_cents,
                       subtotal_cents,tax_cents,total_cents,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                       (ref,enquiry_id,contact_id,clean(payload.get('notes'),2000),valid,vat,discount,
                        math['subtotal_cents'],math['tax_cents'],math['total_cents'],utcnow(),utcnow())).lastrowid
            for x in lines:
                c.execute('''INSERT INTO quote_lines(quote_id,inventory_id,description,quantity,unit_price_cents,amount_cents)
                            VALUES(?,?,?,?,?,?)''',(id,x['inventory_id'],x['description'],x['quantity'],x['unit_price_cents'],x['amount_cents']))
            if enquiry_id:c.execute("UPDATE enquiries SET status='quoted' WHERE id=? AND status IN ('new','reviewing')",(enquiry_id,))
            created_quote=quote_with_lines(c,id)
            c.execute('INSERT INTO quote_revisions(quote_id,version,snapshot_json,actor_user_id,created_at) VALUES(?,?,?,?,?)',
                      (id,1,json.dumps(created_quote),user['id'],utcnow()))
            log(c,user,'create','quotes',id)
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK');raise
        return quote_with_lines(c,id)

@app.patch('/api/quotes/{id}')
async def quote_update(id:int,req:Request,user=Depends(current_user)):
    payload=json_obj(await req.json())
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            old=quote_with_lines(c,id)
            if old['status'] in ('accepted','declined'):raise HTTPException(409,'Accepted or declined quotes cannot be edited')
            lines=validate_lines(payload['lines']) if 'lines' in payload else old['lines']
            discount=int_in(payload.get('discount_cents',old['discount_cents']))
            vat=int_in(payload.get('vat_bps',old['vat_bps']),0,10000)
            math=quote_math(lines,discount,vat)
            status=payload.get('status',old['status'])
            if status not in ('draft','sent','accepted','declined','expired'):raise HTTPException(422,'Invalid quote status')
            c.execute('''UPDATE quotes SET status=?,notes=?,valid_until=?,vat_bps=?,discount_cents=?,
                         subtotal_cents=?,tax_cents=?,total_cents=?,updated_at=? WHERE id=?''',
                     (status,clean(payload.get('notes',old['notes']),2000),valid_date(payload.get('valid_until',old['valid_until'])),
                      vat,discount,math['subtotal_cents'],math['tax_cents'],math['total_cents'],utcnow(),id))
            if 'lines' in payload:
                c.execute('DELETE FROM quote_lines WHERE quote_id=?',(id,))
                for x in lines:
                    c.execute('''INSERT INTO quote_lines(quote_id,inventory_id,description,quantity,unit_price_cents,amount_cents)
                                 VALUES(?,?,?,?,?,?)''',(id,x.get('inventory_id'),x['description'],x['quantity'],x['unit_price_cents'],x['amount_cents']))
            if status=='accepted' and old.get('enquiry_id'):
                c.execute("UPDATE enquiries SET status='accepted' WHERE id=?",(old['enquiry_id'],))
            version=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM quote_revisions WHERE quote_id=?',(id,)).fetchone()[0]
            c.execute('INSERT INTO quote_revisions(quote_id,version,snapshot_json,actor_user_id,created_at) VALUES(?,?,?,?,?)',
                      (id,version,json.dumps(quote_with_lines(c,id)),user['id'],utcnow()))
            log(c,user,'update','quotes',id)
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK');raise
        return quote_with_lines(c,id)

@app.get('/api/quotes/{id}/revisions')
def quote_revisions(id:int,user=Depends(current_user)):
    with connect() as c:
        one(c,'quotes',id)
        return {'items':[{'version':r['version'],'created_at':r['created_at'],'snapshot':json.loads(r['snapshot_json'])}
                         for r in c.execute('SELECT * FROM quote_revisions WHERE quote_id=? ORDER BY version DESC',(id,))]}

@app.post('/api/quotes/{id}/send')
def quote_send(id:int,user=Depends(current_user)):
    raise HTTPException(409,'Email sending is not configured. Export PDF or mark manually sent only after sending it yourself.')

@app.get('/api/quotes/{id}/pdf')
def quote_pdf(id:int,user=Depends(current_user)):
    with connect() as c:q=quote_with_lines(c,id)
    f=io.BytesIO(); p=canvas.Canvas(f,pagesize=A4);w,h=A4
    p.setTitle(f'Quotation {q["ref"]}')
    p.setFont('Times-Roman',28);p.drawString(48,h-65,'THE EVENT HOUSE')
    p.setFont('Helvetica',10);p.drawString(48,h-92,'EVENT DESIGN  /  FLORALS  /  DECOR RENTALS')
    p.line(48,h-105,w-48,h-105)
    p.setFont('Helvetica-Bold',16);p.drawString(48,h-146,'Quotation '+q['ref'])
    p.setFont('Helvetica',10);p.drawString(48,h-167,'Prepared: '+q['created_at'][:10]);
    if q['contact_name']:p.drawString(48,h-185,'Prepared for: '+q['contact_name'][:72])
    y=h-230;p.setFont('Helvetica-Bold',10)
    p.drawString(48,y,'Description');p.drawRightString(w-195,y,'Qty');p.drawRightString(w-110,y,'Unit CHF');p.drawRightString(w-48,y,'Total CHF')
    p.line(48,y-7,w-48,y-7);y-=28
    p.setFont('Helvetica',10)
    for l in q['lines']:
        if y<95:p.showPage();y=h-60;p.setFont('Helvetica',10)
        p.drawString(48,y,l['description'][:52]);p.drawRightString(w-195,y,str(l['quantity']))
        p.drawRightString(w-110,y,f'{l["unit_price_cents"]/100:,.2f}')
        p.drawRightString(w-48,y,f'{l["amount_cents"]/100:,.2f}');y-=23
    y-=15;p.line(48,y+12,w-48,y+12)
    for key,label in [('subtotal_cents','Subtotal'),('discount_cents','Discount'),('tax_cents','VAT'),('total_cents','Total')]:
        p.setFont('Helvetica-Bold' if key=='total_cents' else 'Helvetica',11)
        p.drawRightString(w-165,y,label);p.drawRightString(w-48,y,f'CHF {q[key]/100:,.2f}');y-=24
    p.setFont('Helvetica',9)
    p.drawString(48,50,'Drafted with The Event House Admin · This document is not a payment request.')
    p.showPage();p.save();f.seek(0)
    return StreamingResponse(f,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="{q["ref"]}.pdf"'})

@app.get('/api/inventory/{id}/availability')
def availability(id:int,start_date:str,end_date:str,user=Depends(current_user)):
    start=valid_date(start_date,True);end=valid_date(end_date,True)
    if end<start:raise HTTPException(422,'End date precedes start date')
    with connect() as c:
        item=one(c,'inventory',id)
        blocked=c.execute('''SELECT COALESCE(SUM(quantity),0) FROM reservations WHERE inventory_id=?
                             AND status IN ('held','confirmed') AND start_date<=? AND end_date>=?''',
                          (id,end,start)).fetchone()[0]
    return {'owned':item['quantity_owned'],'reserved':blocked,'available':max(0,item['quantity_owned']-blocked),
            'start_date':start,'end_date':end}

@app.get('/api/reservations')
def reservation_list(event_id:int=0,user=Depends(current_user)):
    with connect() as c:
        sql='''SELECT r.*,i.name AS inventory_name,e.title AS event_title FROM reservations r
              JOIN inventory i ON i.id=r.inventory_id LEFT JOIN events e ON e.id=r.event_id'''
        args=[]
        if event_id:sql+=' WHERE r.event_id=?';args=[event_id]
        sql+=' ORDER BY r.start_date DESC LIMIT 250'
        return {'items':rows(c.execute(sql,args))}

@app.post('/api/reservations',status_code=201)
async def reservation_create(req:Request,user=Depends(current_user)):
    d=json_obj(await req.json());inventory_id=int_in(d.get('inventory_id'),1)
    event_id=int_in(d.get('event_id'),1) if d.get('event_id') else None
    qty=int_in(d.get('quantity'),1)
    start=valid_date(d.get('start_date'),True);end=valid_date(d.get('end_date'),True)
    if end<start:raise HTTPException(422,'End date must be on or after start date')
    status=d.get('status','requested')
    if status not in ('requested','quoted','held','confirmed'):raise HTTPException(422,'Invalid reservation state')
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            inv=one(c,'inventory',inventory_id)
            if event_id:one(c,'events',event_id)
            if status in ('held','confirmed'):
                blocked=c.execute('''SELECT COALESCE(SUM(quantity),0) FROM reservations WHERE inventory_id=?
                                     AND status IN ('held','confirmed') AND start_date<=? AND end_date>=?''',
                                  (inventory_id,end,start)).fetchone()[0]
                if blocked+qty>inv['quantity_owned']:
                    raise HTTPException(409,f'Not enough available inventory: {inv["quantity_owned"]-blocked} remaining')
            id=c.execute('''INSERT INTO reservations(inventory_id,event_id,start_date,end_date,quantity,status,created_at)
                            VALUES(?,?,?,?,?,?,?)''',(inventory_id,event_id,start,end,qty,status,utcnow())).lastrowid
            log(c,user,'create','reservations',id)
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK');raise
        return one(c,'reservations',id)

@app.patch('/api/reservations/{id}')
async def reservation_update(id:int,req:Request,user=Depends(current_user)):
    d=json_obj(await req.json())
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            old=one(c,'reservations',id)
            status=d.get('status',old['status'])
            if status not in ('requested','quoted','held','confirmed','cancelled'):raise HTTPException(422,'Invalid state')
            start=valid_date(d.get('start_date',old['start_date']),True)
            end=valid_date(d.get('end_date',old['end_date']),True)
            qty=int_in(d.get('quantity',old['quantity']),1)
            if end<start:raise HTTPException(422,'Invalid date range')
            if status in ('held','confirmed'):
                owned=one(c,'inventory',old['inventory_id'])['quantity_owned']
                blocked=c.execute('''SELECT COALESCE(SUM(quantity),0) FROM reservations WHERE inventory_id=?
                                     AND id!=? AND status IN ('held','confirmed') AND start_date<=? AND end_date>=?''',
                                  (old['inventory_id'],id,end,start)).fetchone()[0]
                if qty+blocked>owned:raise HTTPException(409,f'Insufficient stock: {owned-blocked} remaining')
            c.execute('UPDATE reservations SET status=?,quantity=?,start_date=?,end_date=? WHERE id=?',(status,qty,start,end,id))
            log(c,user,'update','reservations',id)
            c.execute('COMMIT')
        except Exception:c.execute('ROLLBACK');raise
        return one(c,'reservations',id)

@app.get('/api/settings')
def settings_get(user=Depends(current_user)):
    with connect() as c:return {x['key']:x['value'] for x in c.execute('SELECT key,value FROM settings')}

@app.patch('/api/settings')
async def settings_patch(req:Request,user=Depends(current_user)):
    obj=json_obj(await req.json());allow={'business_name','business_email','business_phone','vat_rate','service_regions','currency'}
    with connect() as c:
        for k,v in obj.items():
            if k not in allow:continue
            if k=='vat_rate':
                try:
                    if Decimal(str(v))<0 or Decimal(str(v))>100:raise ValueError()
                except Exception:raise HTTPException(422,'Invalid VAT percentage')
            c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,clean(v,250)))
        log(c,user,'update','settings')
    return settings_get(user)

@app.get('/api/content')
def content_get(user=Depends(current_user)):
    with connect() as c:
        r=rows(c.execute('SELECT * FROM site_content ORDER BY key'))
        return {'sections':[{'key':x['key'],'draft':json.loads(x['draft_json']),'published':json.loads(x['published_json']),
                             'updated_at':x['updated_at'],'published_at':x['published_at']} for x in r],
                'public_site_connected':False}

@app.patch('/api/content/{key}')
async def content_patch(key:str,req:Request,user=Depends(current_user)):
    if key not in ('hero','services','gallery','collections','footer'):raise HTTPException(404)
    fields=json_obj(await req.json());safe={str(k)[:100]:clean(v,1800) for k,v in fields.items() if isinstance(v,(str,int,float))}
    with connect() as c:
        if not c.execute('SELECT 1 FROM site_content WHERE key=?',(key,)).fetchone():raise HTTPException(404)
        c.execute('UPDATE site_content SET draft_json=?,updated_at=? WHERE key=?',(json.dumps(safe),utcnow(),key))
        log(c,user,'save draft','site_content',None,{'key':key})
    return {'ok':True,'draft':safe,'public_site_connected':False}

@app.post('/api/content/{key}/publish')
def content_publish(key:str,user=Depends(current_user)):
    with connect() as c:
        if not c.execute('SELECT 1 FROM site_content WHERE key=?',(key,)).fetchone():raise HTTPException(404)
        c.execute('UPDATE site_content SET published_json=draft_json,published_at=? WHERE key=?',(utcnow(),key))
        log(c,user,'publish to content API','site_content',None,{'key':key})
    return {'ok':True,'public_site_connected':False,
            'message':'Published to the content API. The public website is not yet connected and will not change.'}

@app.get('/api/public/content')
def public_content():
    with connect() as c:
        return {r['key']:json.loads(r['published_json']) for r in c.execute('SELECT key,published_json FROM site_content')}

@app.get('/api/media')
def media_list(user=Depends(current_user)):
    with connect() as c:return {'items':rows(c.execute('SELECT * FROM media ORDER BY created_at DESC LIMIT 250'))}

@app.post('/api/media/upload',status_code=201)
async def media_upload(file:UploadFile=File(...),alt:str=Form(''),user=Depends(current_user)):
    allowed={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'}
    if file.content_type not in allowed:raise HTTPException(415,'Upload JPG, PNG or WebP images only')
    data=await file.read(8_000_001)
    if len(data)>8_000_000:raise HTTPException(413,'Image must be less than 8 MB')
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            if im.width>9000 or im.height>9000:raise HTTPException(413,'Image dimensions too large')
    except HTTPException:raise
    except Exception:raise HTTPException(422,'Invalid image file')
    ext=allowed[file.content_type]; name=secrets.token_hex(15)+'.'+ext
    dest=UPLOADS/name;dest.write_bytes(data)
    with connect() as c:
        id=c.execute('INSERT INTO media(filename,path,type,alt,created_at) VALUES(?,?,?,?,?)',
                     (clean(file.filename,150),name,'image',clean(alt,250),utcnow())).lastrowid
        log(c,user,'upload','media',id)
        return one(c,'media',id)

@app.post('/api/media/link',status_code=201)
async def media_add_video(req:Request,user=Depends(current_user)):
    from urllib.parse import urlparse
    d=json_obj(await req.json());url=clean(d.get('url'),1500)
    parsed=urlparse(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(422,'Only fully qualified HTTPS video URLs are allowed')
    title=clean(d.get('title'),150) or 'Hosted video'
    with connect() as c:
        id=c.execute('INSERT INTO media(filename,path,type,alt,external_url,created_at) VALUES(?,?,?,?,?,?)',
                     (title,'','video',clean(d.get('alt'),250),url,utcnow())).lastrowid
        log(c,user,'add video','media',id)
        return one(c,'media',id)

@app.get('/api/media/{id}/file')
def media_file(id:int,user=Depends(current_user)):
    with connect() as c:obj=one(c,'media',id)
    if not obj['path']:raise HTTPException(404)
    p=UPLOADS/obj['path']
    if not p.is_file():raise HTTPException(404)
    return FileResponse(p,headers={'Cache-Control':'private, max-age=3600'})

@app.delete('/api/media/{id}')
def media_delete(id:int,user=Depends(current_user)):
    with connect() as c:
        obj=one(c,'media',id)
        url=f'/api/media/{id}/file'
        if c.execute('SELECT 1 FROM collections WHERE cover=? LIMIT 1',(url,)).fetchone():
            raise HTTPException(409,'This image is used by a collection. Replace its cover first.')
        if c.execute('SELECT 1 FROM site_content WHERE instr(draft_json,?)>0 OR instr(published_json,?)>0 LIMIT 1',(url,url)).fetchone():
            raise HTTPException(409,'This image is referenced in website content. Replace it before deletion.')
        c.execute('DELETE FROM media WHERE id=?',(id,));log(c,user,'delete','media',id)
    p=UPLOADS/obj['path']
    if obj['path'] and p.is_file():p.unlink()
    return {'ok':True}

@app.get('/api/search')
def search(q:str='',user=Depends(current_user)):
    if len(q.strip())<2:return {'results':[]}
    with connect() as c:
        pattern='%'+q[:100]+'%'
        results=[]
        for table,expr,label in [('enquiries','name','Enquiry'),('contacts','name','Contact'),
                                 ('events','title','Event'),('quotes','ref','Quote'),('inventory','name','Rental item')]:
            for r in c.execute(f'SELECT id,{expr} AS name FROM {table} WHERE {expr} LIKE ? LIMIT 5',(pattern,)):
                results.append({'id':r['id'],'name':r['name'],'type':label,'route':'inventory' if table=='inventory' else table})
    return {'results':results[:20]}

@app.get('/api/reports')
def reports(user=Depends(current_user)):
    with connect() as c:
        metrics={
            'total_enquiries':c.execute('SELECT COUNT(*) FROM enquiries').fetchone()[0],
            'total_quotes':c.execute('SELECT COUNT(*) FROM quotes').fetchone()[0],
            'accepted_quotes':c.execute("SELECT COUNT(*) FROM quotes WHERE status='accepted'").fetchone()[0],
            'confirmed_events':c.execute("SELECT COUNT(*) FROM events WHERE status='confirmed'").fetchone()[0],
            'quoted_total_cents':c.execute("SELECT COALESCE(SUM(total_cents),0) FROM quotes WHERE status IN ('sent','accepted')").fetchone()[0],
            'accepted_total_cents':c.execute("SELECT COALESCE(SUM(total_cents),0) FROM quotes WHERE status='accepted'").fetchone()[0],
        }
        months=rows(c.execute("SELECT substr(created_at,1,7) AS month, COUNT(*) AS count FROM enquiries GROUP BY substr(created_at,1,7) ORDER BY month DESC LIMIT 12"))
        statuses=rows(c.execute('SELECT status,COUNT(*) AS count FROM enquiries GROUP BY status'))
    metrics['conversion_pct']=round(100*metrics['accepted_quotes']/metrics['total_quotes'],1) if metrics['total_quotes'] else None
    return {'metrics':metrics,'months':list(reversed(months)),'statuses':statuses}

@app.post('/api/public/enquiries',status_code=201)
async def public_enquiry(req:Request):
    # Disabled by default: public website integration requires explicit origin policy,
    # bot protection, GDPR/privacy text and deployment-specific configuration.
    if os.environ.get('TEH_PUBLIC_INTAKE','0')!='1':raise HTTPException(503,'Public enquiry intake is not configured')
    allowed=os.environ.get('TEH_PUBLIC_ORIGIN','')
    if not allowed or req.headers.get('origin','')!=allowed:raise HTTPException(403,'Origin not allowed')
    d=json_obj(await req.json())
    if d.get('website'):return {'ok':True}  # honeypot response; avoid exposing antispam behaviour
    name=clean(d.get('name'),100);email=email_addr(d.get('email'))
    if not name:raise HTTPException(422,'Name required')
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            contact=c.execute('SELECT id FROM contacts WHERE email=? LIMIT 1',(email,)).fetchone()
            cid=contact['id'] if contact else c.execute('INSERT INTO contacts(name,email,created_at) VALUES(?,?,?)',(name,email,utcnow())).lastrowid
            id=c.execute('''INSERT INTO enquiries(contact_id,name,email,phone,event_type,event_date,location,guest_range,services_json,message,status,created_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                         (cid,name,email,clean(d.get('phone'),100),clean(d.get('type'),'other'),valid_date(d.get('date')),
                          clean(d.get('location'),150),clean(d.get('guests'),50),json.dumps(d.get('services',[])[:20] if isinstance(d.get('services'),list) else []),
                          clean(d.get('message'),3000),'new',utcnow())).lastrowid
            c.execute('COMMIT')
        except Exception:c.execute('ROLLBACK');raise
    return {'ok':True,'reference':f'EH-{id:05d}'}
