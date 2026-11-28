"""Isolated V2.1 regression against the actual administrator workbook."""
import os, tempfile, re, io
from pathlib import Path
DB=tempfile.TemporaryDirectory()
os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+DB.name+'/db.sqlite3',SESSION_SECRET='isolated-test-'+('X'*70),ALLOWED_HOSTS='*',ADMIN_USERNAME='v21test',ADMIN_INITIAL_PASSWORD='LocalOnlyTesting_12345')
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from sqlalchemy import select
from app.main import app,SessionLocal,Entry,Report,User,ph
from app.core import META,METRICS,WEEKS,build_period_shot
ROOT=Path(__file__).resolve().parents[1]
def run():
 with TestClient(app) as c:
    with SessionLocal() as db:
        db.add(User(username='v21admin',display='Test',role='admin',agency=None,password_hash=ph.hash('IsolatedAdmin_12345'),must_change=False))
        db.commit()
    token=re.search(r'id="csrf" value="([^"]+)"',c.get('/dang-nhap').text).group(1)
    assert c.post('/api/login',json={'username':'v21admin','password':'IsolatedAdmin_12345'},headers={'X-CSRF-Token':token}).status_code==200
    headers={'X-CSRF-Token':c.get('/api/me').json()['csrf']}
    template=ROOT/'MAU_EXCEL_BINH_MINH_52_TUAN.xlsx'
    book=load_workbook(template)
    base=book['Chỉ tiêu cơ bản']
    codes={m['id']:i for i,m in enumerate(META['indicators'],2)}
    # Strip all sample values; retain identifiers and workbook structure.
    for i,m in enumerate(META['indicators'],2):
        base[f'F{i}']=None
        for w in WEEKS:base[f"{w['col']}{i}"]=None
    for i,m in enumerate(META['general'],2):book['Thông tin chung'][f'D{i}']=None
    for name,cols in [('Dân cư 11 thôn','CDEFGHI'),('Tổ chức Đảng','DE'),('Nhân sự cơ quan','DEFGI'),('Hội nghị BTV BCH','CD')]:
        for col in cols:
                cell_obj = book[name][f'{col}{row}']
                if not isinstance(cell_obj, MergedCell):
                    cell_obj.value = None
            for col in cols:book[name][f'{col}{row}']=None
    base['K95']=2026;base['K94']=52
    # Known actual rules; select a stock indicator and another agency.
    flow='CT003'
    stock=next(m['id'] for m in META['indicators'] if METRICS[m['id']]['rule']=='THỜI ĐIỂM' and m['id'] not in ('CT005',) and METRICS[m['id']]['agency_code']!=METRICS[flow]['agency_code'])
    def cell(code,week,value):
        col=next(w['col'] for w in WEEKS if w['week']==week)
        base[f'{col}{codes[code]}']=value
    def upload(period='all',index=1):
        f=io.BytesIO();book.save(f);raw=f.getvalue()
        form={'period':period,'period_index':str(index),'action':'preview'}
        def send():return c.post('/api/import-xlsx',data=form,files={'file':('test.xlsx',raw)},headers=headers)
        r=send();assert r.status_code==200,r.text
        p=r.json();form.update(action='commit',confirm='yes',preview_token=p['preview_token'])
        r=send();assert r.status_code==200,r.text
    for w in range(1,53):cell(flow,w,1);cell(stock,w,w)
    upload()
    def actual(period,index,code):
        r=c.get(f'/api/period-view?year=2026&period={period}&index={index}');assert r.status_code==200,r.text
        return r.json()['shot']['values'][code]['actual']
    assert float(actual('year',1,flow))==52
    for w in range(1,53):assert float(actual('week',w,flow))==1
    for m in range(1,13):
        ws=[w['week'] for w in WEEKS if w['month']==m]
        assert float(actual('month',m,flow))==len(ws)
        assert float(actual('month',m,stock))==max(ws)
    for q in range(1,5):assert float(actual('quarter',q,flow))==13
    print('PASS 52 weeks, 12 months, 4 quarters, annual total and stock snapshot')
    # Only week 45: zero is real; blank stock must remain; other weeks must remain.
    cell(flow,45,0);cell(stock,45,None);cell(flow,46,99)
    upload('week',45)
    assert float(actual('week',45,flow))==0
    assert float(actual('week',46,flow))==1
    assert float(actual('week',45,stock))==45
    print('PASS selective overwrite, zero, blank, other agency and other week preservation')
    p={'period':'week','year':2026,'index':45,'agency':'ALL','action':'preview'}
    r=c.post('/api/admin/period-reset',json=p,headers=headers);assert r.status_code==200,r.text
    p.update(action='commit',token=r.json()['token'],confirm='XOA DU LIEU',reason='Isolated test only',password='IsolatedAdmin_12345')
    r=c.post('/api/admin/period-reset',json=p,headers=headers);assert r.status_code==200,r.text
    backup=r.json()['backup_id']
    assert c.get('/api/period-view?year=2026&period=week&index=45').json()['available']==False
    assert float(actual('week',46,flow))==1
    assert c.get(f'/api/admin/period-backups/{backup}').status_code==200
    r=c.post(f'/api/admin/period-backups/{backup}/restore',json={'confirm':'KHOI PHUC','reason':'Isolated test restore'},headers=headers);assert r.status_code==200,r.text
    assert float(actual('week',45,flow))==0
    print('PASS reset, backup download, restore and unaffected week')
if __name__=='__main__':run()
