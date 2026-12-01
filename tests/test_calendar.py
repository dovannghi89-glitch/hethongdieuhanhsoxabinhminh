"""Calendar integration tests on isolated synthetic SQLite."""
import os,tempfile,re,io
from pathlib import Path
D=tempfile.TemporaryDirectory()
os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+D.name+'/test.sqlite3',SESSION_SECRET='test-calendar-'+('x'*70),ALLOWED_HOSTS='*',ADMIN_INITIAL_PASSWORD='')
from fastapi.testclient import TestClient
from app.main import app,Base,engine,SessionLocal,User,ph
from openpyxl import load_workbook
from docx import Document
def login(name):
    c=TestClient(app)
    token=re.search(r'id="csrf" value="([^"]+)"',c.get('/dang-nhap').text).group(1)
    r=c.post('/api/login',json={'username':name,'password':'SyntheticTestPassword_123'},headers={'X-CSRF-Token':token})
    assert r.status_code==200,r.text
    return c,{'X-CSRF-Token':c.get('/api/me').json()['csrf']}
def run():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for n,r,a in [('administrator','admin',None),('vpub','editor','VPUB'),('bxdd','editor','BXDD'),('viewer','viewer',None)]:
            db.add(User(username=n,display=n,role=r,agency=a,password_hash=ph.hash('SyntheticTestPassword_123'),must_change=False))
        db.commit()
    c,h=login('administrator');e,eh=login('VPUB');b,bh=login('BXDD');v,vh=login('viewer')
    url='/api/v3/calendar';q='?start=2026-11-30&end=2026-12-06'
    p=dict(day='2026-12-01',start='14:00',end='16:00',title='Lịch kiểm thử',kind='Hội nghị Ban Thường vụ',host='Bí thư',place='Hội trường',people='Thành phần',prepare='Văn phòng',note='=1+1',status='official',visibility='shared')
    assert c.get('/lich-cong-tac').status_code==200
    res=c.post(url,json=p,headers=h);assert res.status_code==200,res.text
    event=res.json();assert len(v.get(url+q).json()['rows'])==1
    assert c.post(url,json=p,headers=h).status_code==409
    assert c.post(url,json={**p,'end':'13:00'},headers=h).status_code==422
    assert c.post(url,json={**p,'start':'16:00','end':'17:00','visibility':'internal'},headers=h).status_code==200
    assert len(v.get(url+q).json()['rows'])==1
    assert len(c.get(url+q+'&tv=true').json()['rows'])==1
    assert v.post(url,json=p,headers=vh).status_code==403
    proposal=e.post(url,json=p,headers=eh);assert proposal.status_code==200,proposal.text
    assert proposal.json()['status']=='proposal'
    assert len(e.get(url+q).json()['rows'])==2
    assert len(b.get(url+q).json()['rows'])==1
    assert e.put(url+'/'+str(event['id']),json={**p,'version':1},headers=eh).status_code==403
    assert c.put(url+'/'+str(event['id']),json={**p,'version':1,'title':'Lịch đã đổi'},headers=h).status_code==200
    assert c.put(url+'/'+str(event['id']),json={**p,'version':1},headers=h).status_code==409
    assert len(c.get(url+'/'+str(event['id'])+'/history').json())==2
    assert v.get(url+'/'+str(event['id'])+'/history').status_code==403
    for client in (c,e,v):
        res=client.get('/api/v3/calendar-export'+q+'&fmt=xlsx');assert res.status_code==200,res.text
        ws=load_workbook(io.BytesIO(res.content)).active
        assert ws.max_row==2 and ws['C2'].value=='Lịch đã đổi' and ws['I2'].data_type=='s'
        res=client.get('/api/v3/calendar-export'+q+'&fmt=docx');assert res.status_code==200,res.text
        table=Document(io.BytesIO(res.content)).tables[1]
        assert len(table.rows)==15
        assert '30/11/2026' in table.cell(1,0).text
        assert '06/12/2026' in table.cell(14,0).text
        assert table.cell(4,3).text=='Lịch đã đổi'
        assert sum(row.cells[3].text=='Làm việc tại cơ quan' for row in table.rows)==13
    res=c.get('/api/v3/calendar-export'+q+'&fmt=xlsx&scope=all')
    assert res.status_code==200,res.text
    assert load_workbook(io.BytesIO(res.content)).active.max_row==4
    assert v.get('/api/v3/calendar-export'+q+'&scope=all').status_code==403
    res=c.get('/api/v3/calendar-export?start=2026-12-01&end=2026-12-31&fmt=docx')
    assert res.status_code==200
    assert len(Document(io.BytesIO(res.content)).tables[1].rows)==63
    from app.main import validate_presentation_config,PRESENTATION_DEFAULT
    assert 'calendar' in validate_presentation_config(PRESENTATION_DEFAULT)['slides']
    assert 'tasks32' in validate_presentation_config(PRESENTATION_DEFAULT)['slides']
    eid=event['id'];base=url+'/'+str(eid)+'/attachments'
    raw=b'%PDF-1.4\nSynthetic test file\n'
    assert e.post(base,files={'file':('test.pdf',raw)},headers=eh).status_code==403
    res=c.post(base,files={'file':('test.pdf',raw)},headers=h);assert res.status_code==200,res.text
    aid=res.json()['id'];assert v.get(base+'/'+str(aid)).content==raw
    assert c.post(base,files={'file':('bad.pdf',b'not pdf')},headers=h).status_code==422
    assert c.put(url+'/'+str(eid),json={**p,'version':2,'visibility':'internal'},headers=h).status_code==200
    assert v.get(base).status_code==404
    assert v.get(base+'/'+str(aid)).status_code==404
    assert all(x['event_id']!=eid for x in v.get('/api/v3/calendar-notices').json()['items'])
    assert c.delete(base+'/'+str(aid),headers=h).status_code==200
    print('PASS attachments permissions, notice isolation and TV config')
    print('PASS calendar auth, proposals, overlap, optimistic lock, history, internal isolation, TV, XLSX and DOCX')
if __name__=='__main__':run()
