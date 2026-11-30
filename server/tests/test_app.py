"""Acceptance-oriented smoke/integrity tests for the independent admin backend."""
import io, os, sys, json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import db
from server import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'test.sqlite3')
    monkeypatch.setenv('TEH_ADMIN_USERNAME','owner')
    monkeypatch.setenv('TEH_ADMIN_PASSWORD','A_Temporary_Private_Test_Password_1234!')
    monkeypatch.setenv('TEH_SEED_DEMO','0')
    monkeypatch.setenv('TEH_PUBLIC_INTAKE','0')
    with TestClient(app) as c:
        yield c

def login(c):
    r=c.post('/api/auth/login',json={'username':'owner','password':'A_Temporary_Private_Test_Password_1234!'})
    assert r.status_code==200,r.text
    c.headers['x-csrf-token']=r.json()['csrf']
    return r.json()

def test_auth_and_csrf(client):
    assert client.get('/api/overview').status_code==401
    assert client.post('/api/auth/login',json={'username':'owner','password':'wrong'}).status_code==401
    login(client)
    assert client.get('/api/auth/me').json()['username']=='owner'
    headers=client.headers.copy();client.headers.pop('x-csrf-token')
    assert client.post('/api/records/contacts',json={'name':'Insecure'}).status_code==403
    client.headers.update(headers)
    assert client.post('/api/auth/logout').status_code==200
    assert client.get('/api/overview').status_code==401

def test_enquiry_contact_and_overview(client):
    login(client)
    d=client.get('/api/overview').json()
    assert d['demo'] is False and d['metrics'][0]['value']==0
    payload={'name':'Demo Client','email':'client@example.test','event_type':'Wedding','event_date':'2027-01-30','location':'Geneva','message':'Test message'}
    r=client.post('/api/records/enquiries',json=payload)
    assert r.status_code==201,r.text
    e=r.json();assert e['contact_id'] is not None
    assert client.get('/api/records/contacts').json()['total']==1
    assert client.get('/api/overview').json()['metrics'][0]['value']==1
    assert client.get('/api/search?q=Demo').json()['results']
    assert client.patch('/api/records/enquiries/'+str(e['id']),json={'status':'reviewing'}).status_code==200
    assert client.get('/api/records/enquiries/'+str(e['id'])).json()['status']=='reviewing'

def test_quote_integrity_pdf_and_no_fake_email(client):
    login(client)
    c=client.post('/api/records/contacts',json={'name':'Quote Test','email':'quote@example.test'}).json()
    d={'contact_id':c['id'],'lines':[{'description':'Floral décor','quantity':2,'unit_price_cents':12500},
                                     {'description':'Setup','quantity':1,'unit_price_cents':10000}],
       'discount_cents':5000,'vat_bps':810}
    r=client.post('/api/quotes',json=d)
    assert r.status_code==201,r.text
    q=r.json();assert q['subtotal_cents']==35000 and q['tax_cents']==2430 and q['total_cents']==32430
    assert client.post(f'/api/quotes/{q["id"]}/send').status_code==409
    pdf=client.get(f'/api/quotes/{q["id"]}/pdf')
    assert pdf.status_code==200 and pdf.content.startswith(b'%PDF')
    accepted=client.patch(f'/api/quotes/{q["id"]}',json={'status':'accepted'}).json()
    assert accepted['status']=='accepted'
    assert client.patch(f'/api/quotes/{q["id"]}',json={'notes':'edit accepted'}).status_code==409

def test_rental_availability_and_conflicts(client):
    login(client)
    item=client.post('/api/records/inventory',json={'name':'Gold chairs','quantity_owned':3,'price_cents':5000}).json()
    event=client.post('/api/records/events',json={'title':'Opening night','event_date':'2027-04-10','city':'Zurich'}).json()
    a={'inventory_id':item['id'],'event_id':event['id'],'start_date':'2027-04-09','end_date':'2027-04-11',
       'quantity':2,'status':'confirmed'}
    assert client.post('/api/reservations',json=a).status_code==201
    url=f'/api/inventory/{item["id"]}/availability?start_date=2027-04-10&end_date=2027-04-10'
    assert client.get(url).json()['available']==1
    assert client.post('/api/reservations',json={**a,'quantity':2}).status_code==409
    assert client.post('/api/reservations',json={**a,'quantity':2,'status':'quoted'}).status_code==201
    assert client.get(url).json()['available']==1 # merely quoted stock is not reserved
    assert client.post('/api/reservations',json={**a,'quantity':1,'status':'held'}).status_code==201
    assert client.get(url).json()['available']==0

def test_media_content_settings_and_public_gate(client):
    login(client)
    draft=client.patch('/api/content/hero',json={'headline':'Our new headline'})
    assert draft.status_code==200 and draft.json()['public_site_connected'] is False
    assert client.post('/api/content/hero/publish').json()['public_site_connected'] is False
    assert client.get('/api/public/content').json()['hero']['headline']=='Our new headline'
    assert client.patch('/api/settings',json={'business_name':'Studio Example','vat_rate':'8.1'}).status_code==200
    from PIL import Image
    buf=io.BytesIO();Image.new('RGB',(20,20),'white').save(buf,format='PNG');buf.seek(0)
    upload=client.post('/api/media/upload',files={'file':('test.png',buf,'image/png')},data={'alt':'Fictional product shot'})
    assert upload.status_code==201,upload.text
    mid=upload.json()['id']
    assert client.get(f'/api/media/{mid}/file').status_code==200
    assert client.delete(f'/api/media/{mid}').status_code==200
    assert client.post('/api/public/enquiries',json={'name':'Test','email':'test@example.test'}).status_code==503

def test_quote_rejects_invalid_amounts(client):
    login(client)
    bad={'lines':[{'description':'Item','quantity':1,'unit_price_cents':1000}],'discount_cents':99999}
    assert client.post('/api/quotes',json=bad).status_code==422
    assert client.post('/api/quotes',json={'lines':[]}).status_code==422
    assert client.get('/api/unknown').status_code==404

def test_stock_reduction_and_event_deletion_guard(client):
    login(client)
    it=client.post('/api/records/inventory',json={'name':'Mirrored vases','quantity_owned':2}).json()
    ev=client.post('/api/records/events',json={'title':'Garden party','event_date':'2027-06-11'}).json()
    rv=client.post('/api/reservations',json={'inventory_id':it['id'],'event_id':ev['id'],'start_date':'2027-06-11',
                                             'end_date':'2027-06-12','quantity':2,'status':'held'})
    assert rv.status_code==201
    assert client.patch('/api/records/inventory/'+str(it['id']),json={'quantity_owned':1}).status_code==409
    assert client.delete('/api/records/events/'+str(ev['id'])).status_code==409
    assert client.patch('/api/reservations/'+str(rv.json()['id']),json={'status':'cancelled'}).status_code==200
    assert client.patch('/api/records/inventory/'+str(it['id']),json={'quantity_owned':1}).status_code==200

def test_quote_revision_history_and_media_video(client):
    login(client)
    q=client.post('/api/quotes',json={'lines':[{'description':'One-day styling','quantity':1,'unit_price_cents':15500}]}).json()
    assert len(client.get(f'/api/quotes/{q["id"]}/revisions').json()['items'])==1
    assert client.patch(f'/api/quotes/{q["id"]}',json={'lines':[{'description':'One-day styling','quantity':2,'unit_price_cents':15500}]}).status_code==200
    revs=client.get(f'/api/quotes/{q["id"]}/revisions').json()['items']
    assert len(revs)==2 and revs[0]['snapshot']['total_cents']>revs[1]['snapshot']['total_cents']
    bad=client.post('/api/media/link',json={'url':'javascript:alert(1)','title':'unsafe'})
    assert bad.status_code==422
    good=client.post('/api/media/link',json={'url':'https://media.example.test/video.mp4','title':'Welcome film'})
    assert good.status_code==201 and good.json()['type']=='video'
