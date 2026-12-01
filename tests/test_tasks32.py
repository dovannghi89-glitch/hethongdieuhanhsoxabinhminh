"""Synthetic V3.2 integration tests; no production access."""
import os,tempfile,re,io,zipfile
from datetime import date,timedelta
# Fixed isolated CI PostgreSQL address only; never accept production connection strings.
pg_test=os.environ.get('V32_TEST_POSTGRES')=='1'
D=tempfile.TemporaryDirectory()
os.environ.update(APP_ENV='development',DATABASE_URL='postgresql+psycopg://v32test:ci_test_only@127.0.0.1:5432/v32test' if pg_test else 'sqlite:///'+D.name+'/test.sqlite3',SESSION_SECRET='test-tasks-'+('x'*70),ALLOWED_HOSTS='*',ADMIN_INITIAL_PASSWORD='')
from fastapi.testclient import TestClient
from app.main import app,Base,engine,SessionLocal,User,ph
from app.tasks32 import HEAD,today,status
from openpyxl import Workbook,load_workbook
from docx import Document
def login(name):
    c=TestClient(app)
    t=re.search(r'id="csrf" value="([^"]+)"',c.get('/dang-nhap').text).group(1)
    assert c.post('/api/login',json={'username':name,'password':'SyntheticTestPassword_123'},headers={'X-CSRF-Token':t}).status_code==200
    return c,{'X-CSRF-Token':c.get('/api/me').json()['csrf']}
def book(rows):
    w=Workbook();s=w.active;s.title='NHIEM_VU'
    for i,k in enumerate(HEAD,1):s.cell(4,i,k)
    for r in rows:s.append(r)
    b=io.BytesIO();w.save(b);return b.getvalue()
def run():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for n,r,a in [('administrator','admin',None),('bxdd','editor','BXDD'),('viewer','viewer',None)]:
            db.add(User(username=n,display=n,role=r,agency=a,password_hash=ph.hash('SyntheticTestPassword_123'),must_change=False))
        db.commit()
    c,h=login('administrator');e,eh=login('bxdd');v,vh=login('viewer')
    day=date.fromisoformat(today())
    def dt(n):return (day+timedelta(days=n)).isoformat()
    def row(code,agency,due,done='',progress='Đang thực hiện'):
        return [code,'1-CV/TU',dt(-20),'Nhiệm vụ kiểm thử',agency,'',dt(-14),dt(due),'',progress,done,'']
    rows=[row('NV01','Ủy ban Kiểm tra',3),row('NV02','UBND xã',0),row('NV03','Ban Xây dựng Đảng',-1),row('NV04','UBND xã',-2,dt(-3)),row('NV05','UBND xã',-2,dt(-1)),row('NV06','Ban Xây dựng Đảng',4),row('NV07','UBND xã',-2,dt(-2))]
    url='/api/v32/tasks/import'
    def up(client,headers,raw,action='preview',token=''):
        return client.post(url,headers=headers,data={'action':action,'token':token},files={'file':('test.xlsx',raw)})
    raw=book(rows)
    missing=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(missing,'w',zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            payload=src.read(name)
            if name=='xl/worksheets/sheet1.xml':payload=re.sub(rb'<dimension\\b[^>]*/>',b'',payload)
            dst.writestr(name,payload)
    dimcheck=up(c,h,missing.getvalue());assert dimcheck.status_code==200,dimcheck.text
    assert dimcheck.json()['new']==7
    assert up(e,eh,raw).status_code==403
    assert up(v,vh,raw).status_code==403
    assert up(c,{},raw).status_code==403
    p=up(c,h,raw);assert p.status_code==200,p.text
    assert p.json()['new']==7
    assert up(c,h,raw,'commit','bad').status_code==409
    assert up(c,h,raw,'commit',p.json()['token']).status_code==200
    q='?start='+dt(-6)+'&end='+dt(0)
    r=c.get('/api/v32/tasks'+q).json()
    assert len(r['rows'])==7 and len(r['summary'])==3
    assert {p['status'] for p in r['rows']}=={'Sắp đến hạn','Đến hạn','Quá hạn','Hoàn thành trước hạn','Hoàn thành đúng hạn','Hoàn thành trễ hạn','Trong hạn'}
    assert sum(p['carry'] for p in r['summary'])==7
    ubnd=next(p for p in r['summary'] if p['agency']=='Ủy ban nhân dân xã')
    assert ubnd['Hoàn thành trước hạn']==ubnd['Hoàn thành đúng hạn']==ubnd['Hoàn thành trễ hạn']==1
    assert ubnd['on_time_rate']==66.67
    assert len(e.get('/api/v32/tasks'+q).json()['rows'])==2
    p=up(c,h,raw);assert p.json()['unchanged']==7
    assert up(c,h,raw,'commit',p.json()['token']).status_code==200
    assert up(c,h,book([rows[0],rows[0]])).status_code==422
    assert up(c,h,book([row('NV07','Công an xã',1)])).status_code==422
    assert c.post('/api/v32/tasks/snapshot',headers=h,json={'end':today()}).status_code==200
    assert c.post('/api/v32/tasks/snapshot',headers=h,json={'end':today()}).status_code==409
    changed=rows[2].copy();changed[10]=dt(0)
    raw=book([changed]);p=up(c,h,raw);assert p.json()['updated']==1 and p.json()['retained']==6
    assert up(c,h,raw,'commit',p.json()['token']).status_code==200
    assert len(c.get('/api/v32/tasks'+q).json()['rows'])==7
    assert next(p for p in c.get('/api/v32/tasks'+q+'&snapshot=true').json()['rows'] if p['code']=='NV03')['status']=='Quá hạn'
    assert next(p for p in c.get('/api/v32/tasks'+q).json()['rows'] if p['code']=='NV03')['status']=='Hoàn thành trễ hạn'
    x=c.get('/api/v32/tasks/export'+q+'&fmt=xlsx');assert x.status_code==200
    assert load_workbook(io.BytesIO(x.content)).active.max_row==8
    x=c.get('/api/v32/tasks/export'+q+'&fmt=docx');assert x.status_code==200
    assert Document(io.BytesIO(x.content)).paragraphs
    # Valid extension, invalid extension, original deadline protection, completion retention.
    extended=rows[1].copy();extended[8]=dt(14);extended[11]='Gia hạn theo chỉ đạo kiểm thử'
    invalid=extended.copy();invalid[11]=''
    assert up(c,h,book([invalid])).status_code==422
    invalid=extended.copy();invalid[8]=dt(-1)
    assert up(c,h,book([invalid])).status_code==422
    invalid=extended.copy();invalid[7]=dt(1)
    assert up(c,h,book([invalid])).status_code==422
    raw=book([extended]);p=up(c,h,raw)
    assert p.status_code==200 and p.json()['updated']==1 and p.json()['retained']==6
    assert up(c,h,raw,'commit',p.json()['token']).status_code==200
    current=c.get('/api/v32/tasks'+q).json()
    item=next(p for p in current['rows'] if p['code']=='NV02')
    assert item['status']=='Trong hạn' and item['due']==dt(0) and item['extended']==dt(14)
    assert next(p for p in c.get('/api/v32/tasks'+q+'&snapshot=true').json()['rows'] if p['code']=='NV02')['status']=='Đến hạn'
    assert up(c,h,book([rows[2]])).status_code==422
    # A new task can be imported alongside a changed task without dropping existing tasks.
    new=row('NV08','Văn phòng Đảng ủy',10)
    raw=book([extended,new]);p=up(c,h,raw)
    assert p.status_code==200 and p.json()['new']==1 and p.json()['unchanged']==1 and p.json()['retained']==6
    assert up(c,h,raw,'commit',p.json()['token']).status_code==200
    assert len(c.get('/api/v32/tasks'+q).json()['rows'])==8
    assert len(v.get('/api/v32/tasks'+q).json()['rows'])==8
    assert len(e.get('/api/v32/tasks'+q).json()['rows'])==2
    hist=c.get('/api/v32/tasks/history?code=NV02')
    assert hist.status_code==200
    rev=hist.json()['revisions']
    assert len(rev)==2 and rev[0]['before']['extended']=='' and rev[0]['after']['extended']==dt(14)
    assert rev[0]['actor']=='administrator' and rev[1]['before'] is None
    assert e.get('/api/v32/tasks/history?code=NV02').status_code==403
    assert v.get('/api/v32/tasks/history?code=NV02').status_code==403
    assert c.get('/api/v32/tasks/history?code=UNKNOWN').status_code==404
    print('PASS V3.2 seven deadline states, extensions, immutable original deadline, retained tasks, new tasks, permissions, snapshots and exports')
if __name__=='__main__':run()
