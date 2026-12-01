"""Synthetic integration tests. Never use a production database."""
import os,tempfile,re,io
from datetime import date,timedelta
D=tempfile.TemporaryDirectory()
pg_test=os.environ.get('V33_TEST_POSTGRES')=='1'
os.environ.update(APP_ENV='development',DATABASE_URL='postgresql+psycopg://v33test:ci_test_only@127.0.0.1:5432/v33test' if pg_test else 'sqlite:///'+D.name+'/test.sqlite3',SESSION_SECRET='synthetic-v33-'+('x'*70),ALLOWED_HOSTS='*',ADMIN_INITIAL_PASSWORD='')
from fastapi.testclient import TestClient
from app.main import app,Base,engine,SessionLocal,User,ph
from app.reminders33 import today
from openpyxl import load_workbook

def login(name):
    c=TestClient(app)
    t=re.search(r'id="csrf" value="([^"]+)"',c.get('/dang-nhap').text).group(1)
    r=c.post('/api/login',json={'username':name,'password':'SyntheticTestPassword_123'},headers={'X-CSRF-Token':t})
    assert r.status_code==200,r.text
    return c,{'X-CSRF-Token':c.get('/api/me').json()['csrf']}

def ok(r):
    assert r.status_code==200,r.text
    return r.json()

def run():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for n,r,a in [('administrator','admin',None),('bxdd','editor','BXDD'),('vpdu','editor','VPDU'),('ubkt','editor','UBKT'),('kinhte','editor','KINHTE'),('viewer','viewer',None)]:
            db.add(User(username=n,display=n,role=r,agency=a,password_hash=ph.hash('SyntheticTestPassword_123'),must_change=False))
        db.commit()
    a,ah=login('administrator');b,bh=login('bxdd');p,phh=login('vpdu');k,kh=login('kinhte');v,vh=login('viewer');u,uh=login('ubkt')
    plans='/api/v33/plans';q='?year=2027&week=4'
    assert all(r['agency']=='BXDD' for r in ok(b.get(plans+q))['rows'])
    assert b.get(plans+q+'&agency=KINHTE').status_code==403
    body=dict(year=2027,code='CT003',expected=None,value='25',confirm=True)
    assert b.post(plans,json=body).status_code==403
    assert k.post(plans,headers=kh,json=body).status_code==403
    assert v.post(plans,headers=vh,json=body).status_code==403
    ok(b.post(plans,headers=bh,json=body))
    assert b.post(plans,headers=bh,json=body).status_code==409
    assert next(r for r in ok(b.get(plans+q))['rows'] if r['code']=='CT003')['target']=='25'
    monitor='/api/v33/report-monitor'
    assert len(ok(a.get(monitor+q))['rows'])==17
    assert len(ok(v.get(monitor+q))['rows'])==17
    assert [r['agency'] for r in ok(k.get(monitor+q))['rows']]==['KINHTE']
    assert len(ok(a.get(monitor+q))['counts'])==5
    pg='/api/v33/party-goals'
    assert len(ok(b.get(pg+q))['rows'])==26
    assert k.get(pg+q).status_code==403
    assert ok(v.get(pg+q))['can_edit'] is False
    payload=dict(year=2027,week=4,org='TC01',version=0,target=2,actual=1,confirm=True)
    assert v.post(pg,headers=vh,json=payload).status_code==403
    ok(b.post(pg,headers=bh,json=payload))
    assert b.post(pg,headers=bh,json=payload).status_code==409
    r=ok(a.get(pg+q))
    assert r['summary']['official_target']=='25' and r['summary']['allocated']==2 and r['summary']['actual_sum']==1
    assert b.post(pg,headers=bh,json={**payload,'week':5,'version':1,'actual':0}).status_code==422
    rem='/api/v33/reminders'
    base=dict(action='save',title='Synthetic test',source='TEST',agency='KINHTE',due=(today()+timedelta(days=2)).isoformat(),note='Test')
    assert k.post(rem,headers=kh,json=base).status_code==403
    assert v.post(rem,headers=vh,json=base).status_code==403
    row=ok(b.post(rem,headers=bh,json=base))['row']
    assert len(ok(k.get(rem))['rows'])==1
    assert len(ok(p.get(rem))['rows'])==0
    assert len(ok(v.get(rem))['rows'])==1
    assert u.post(rem,headers=uh,json=dict(action='done',id=row['id'],version=row['version'])).status_code==403
    assert k.post(rem,headers=kh,json=dict(action='done',id=row['id'],version=row['version'])).status_code==403
    ok(b.post(rem,headers=bh,json=dict(action='done',id=row['id'],version=row['version'])))
    assert ok(a.get(rem))['counts']['done']==1
    export=k.get(rem+'/export');assert export.status_code==200,export.text
    assert load_workbook(io.BytesIO(export.content)).active.max_row==2
    print('PASS synthetic V3.3 role checks, targets, report tracking, party allocation, reminder lifecycle and scoped export')
if __name__=='__main__':run()
