"""Synthetic isolated SQLite integration tests; never accesses production."""
import os,tempfile,re,io
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
D=tempfile.TemporaryDirectory();os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+D.name+'/test.sqlite3',SESSION_SECRET='test-only-'+('a'*70),ALLOWED_HOSTS='*',ADMIN_INITIAL_PASSWORD='')
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app,Base,engine,SessionLocal,User,Entry,Report,ph
from app.core import METRICS,DERIVED_CODES,AGENCY_NAME
from app.excel_io import read_xlsx
from app.migrate_v3 import migrate
ROOT=Path(__file__).resolve().parents[1]
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
def fill(path,addr,value):
    out=io.BytesIO()
    with ZipFile(path) as z,ZipFile(out,'w') as dest:
        for info in z.infolist():
            b=z.read(info.filename)
            if info.filename=='xl/worksheets/sheet1.xml':
                root=ET.fromstring(b);rownum=re.search(r'\d+',addr).group();row=next(r for r in root.iter(NS+'row') if r.get('r')==rownum)
                c=next((c for c in row if c.get('r')==addr),None)
                if c is None:c=ET.SubElement(row,NS+'c',{'r':addr})
                c.attrib.pop('t',None)
                for child in list(c):c.remove(child)
                ET.SubElement(c,NS+'v').text=str(value);b=ET.tostring(root)
            dest.writestr(info,b)
    return out.getvalue()
def login(c,name):
    token=re.search(r'id="csrf" value="([^"]+)"',c.get('/dang-nhap').text).group(1)
    r=c.post('/api/login',json={'username':name,'password':'SyntheticTestPassword_123'},headers={'X-CSRF-Token':token});assert r.status_code==200,r.text
    return {'X-CSRF-Token':c.get('/api/me').json()['csrf']}
def upload(c,h,raw,url):
    def send(data):return c.post(url,data=data,files={'file':('synthetic.xlsx',raw)},headers=h)
    r=send({'action':'preview'});assert r.status_code==200,r.text
    r=send({'action':'commit','confirm':'yes','preview_token':r.json()['preview_token']});assert r.status_code==200,r.text
    return r.json()
def run():
 Base.metadata.create_all(engine)
 with SessionLocal() as db:
    for name,role,agency in [('administrator','admin',None),('vpub','editor','VPUB'),('viewer','viewer',None)]:db.add(User(username=name,display=name,role=role,agency=agency,password_hash=ph.hash('SyntheticTestPassword_123'),must_change=False))
    db.add(Report(year=2025,week=1,agency='ADMIN',status='approved'));db.add(Entry(year=2025,week=1,agency='ADMIN',code='DAN:TH01:households',value='12',modified_by=1));db.commit()
    assert migrate(db,False)==(1,1);assert migrate(db,True)==(1,1);assert migrate(db,True)==(0,0)
    assert db.scalar(select(Entry).where(Entry.year==2025)).agency=='VPUB'
 print('PASS migration preview/apply/idempotence, old row retained by ID')
 with TestClient(app) as c:
    h=login(c,'administrator');assert len(METRICS)==620;assert sum(m['agency_code']=='VPUB' and k.startswith('DAN:') for k,m in METRICS.items())==77
    for agency in AGENCY_NAME:
        p=ROOT/'agency_templates'/f'BINH_MINH_{agency}_52_TUAN_2025_2030.xlsx';cells=read_xlsx(p.read_bytes())['NHAP_LIEU_52_TUAN'];rows={v for k,v in cells.items() if re.fullmatch(r'A\d+',k) and int(k[1:])>=8}
        assert rows=={k for k,m in METRICS.items() if m['agency_code']==agency and k not in DERIVED_CODES},agency
        raw=fill(p,'F8',0);upload(c,h,raw,'/api/import-don-vi')
    print('PASS 17/17 real workbook layouts, code sets, preview and commit with zero')
    p=ROOT/'excel_v3/BINH_MINH_TONG_HOP_QUAN_TRI_V3_DU_THAO.xlsx';upload(c,h,fill(p,'H5',9),'/api/import-xlsx');print('PASS aggregate V3 import')
    assert c.post('/api/v3/theme',json={'palette':'green','font':'arial','scale':110},headers=h).status_code==200
    v=TestClient(app);vh=login(v,'viewer');assert v.get('/api/v3/theme').json()=={};assert v.post('/api/v3/theme',json={'palette':'blue','font':'system','scale':100},headers=vh).status_code==200;assert c.get('/api/v3/theme').json()['palette']=='green'
    assert v.post('/api/v3/tasks',json={},headers=vh).status_code==403
    e=TestClient(app);eh=login(e,'VPUB');assert e.get('/api/catalog?agency=BXDD').status_code==403;assert e.get('/api/catalog?agency=VPUB').status_code==200
    print('PASS theme isolation, uppercase agency login, role enforcement')
    task={'code':'TEST-1','title':'Synthetic task','agency':'VPUB','basis':'Synthetic only','assigned':'2026-01-01','due':'2026-12-31','product':'Synthetic output'}
    assert c.post('/api/v3/tasks',json=task,headers=h).status_code==200
    assert e.post('/api/v3/tasks/TEST-1/update',json={'action':'progress','progress':100,'note':'Synthetic result'},headers=eh).status_code==200
    assert e.post('/api/v3/tasks/TEST-1/update',json={'action':'confirm','note':'Test'},headers=eh).status_code==422
    assert c.post('/api/v3/tasks/TEST-1/update',json={'action':'confirm','note':'Test'},headers=h).status_code==200
    assert len(c.get('/api/v3/tasks').json()['rows'][0]['history'])==3
    goal={'resolution':'TEST-NQ','code':'DAN:TH01:households','year':2026,'target':9,'direction':'min','basis':'Synthetic only'}
    assert c.post('/api/v3/goals',json=goal,headers=h).status_code==200
    assert c.get('/api/v3/goals?year=2026&week=1').json()['rows'][0]['actual']==9
    print('PASS tasks, confirmation, audit history and linked resolution value')
if __name__=='__main__':run()
