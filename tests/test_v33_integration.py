"""Synthetic integration tests. Never use a production database."""
import os,tempfile,re,io
from datetime import date,timedelta
D=tempfile.TemporaryDirectory()
pg_test=os.environ.get('V33_TEST_POSTGRES')=='1'
os.environ.update(APP_ENV='development',DATABASE_URL='postgresql+psycopg://v33test:ci_test_only@127.0.0.1:5432/v33test' if pg_test else 'sqlite:///'+D.name+'/test.sqlite3',SESSION_SECRET='synthetic-v33-'+('x'*70),ALLOWED_HOSTS='*',ADMIN_INITIAL_PASSWORD='')
from fastapi.testclient import TestClient
from app.main import app,Base,engine,SessionLocal,User,ph,Entry,Report,Target
from sqlalchemy import select
from app.v3_helpers import aggregate_plan_column
from app.plans33_excel import plan_column
from app.excel_io import read_xlsx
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
    # Real download -> edit workbook -> preview -> commit -> reload, both modes.
    def edit_book(raw,sheet,code,code_col,header,values):
        wb=load_workbook(io.BytesIO(raw));ws=wb[sheet]
        row=next(i for i in range(header+1,ws.max_row+1) if ws.cell(i,code_col).value==code)
        plan=next(c.column for c in ws[header] if c.value=='Chỉ tiêu kế hoạch năm')
        for col,value in values.items():ws.cell(row,plan if col=='plan' else col).value=value
        out=io.BytesIO();wb.save(out);return out.getvalue()
    def upload(client,headers,url,raw,action='preview',token='',period='all',index=1):
        return client.post(url,headers=headers,data=dict(action=action,confirm='yes',confirm_plans='yes',preview_token=token,period=period,period_index=str(index)),files={'file':('synthetic.xlsx',raw)})
    def commit(client,headers,url,raw,period='all',index=1):
        preview=ok(upload(client,headers,url,raw,period=period,index=index))
        return ok(upload(client,headers,url,raw,'commit',preview['preview_token'],period,index))
    agency_url='/api/mau-excel-don-vi?agency=BXDD&year=2027'
    agency_import='/api/import-don-vi'
    raw=b.get(agency_url);assert raw.status_code==200,raw.text
    sheet='NHAP_LIEU_52_TUAN'
    raw=edit_book(raw.content,sheet,'CT003',1,7,{6:2,7:5,'plan':25})
    assert upload(k,kh,agency_import,raw).status_code==403
    assert upload(v,vh,agency_import,raw).status_code==403
    preview=ok(upload(b,bh,agency_import,raw))
    assert preview['input_mode']=='cumulative' and preview['changed_cells']==2,preview
    assert upload(b,bh,agency_import,raw,'commit','invalid').status_code==409
    commit(b,bh,agency_import,raw)
    with SessionLocal() as db:
        assert [(e.week,e.value) for e in db.scalars(select(Entry).where(Entry.year==2027,Entry.code=='CT003').order_by(Entry.week))]==[(1,'2'),(2,'3')]
        assert {r.status for r in db.scalars(select(Report).where(Report.year==2027,Report.agency=='BXDD'))}=={'submitted'}
    # Pending reports do not contribute to annual progress.
    assert next(r for r in ok(b.get(plans+q))['rows'] if r['code']=='CT003')['actual'] is None
    reloaded=b.get(agency_url+'&include_data=true');assert reloaded.status_code==200,reloaded.text
    preview=ok(upload(b,bh,agency_import,reloaded.content));assert preview['changed_cells']==0,preview
    changed=edit_book(reloaded.content,sheet,'CT003',1,7,{6:3})
    assert upload(b,bh,agency_import,changed,period='week',index=1).status_code==422
    # Administrator aggregate workbook round-trip: explicitly publishes selected weeks.
    agg_url='/api/v3/aggregate-template?year=2027'
    agg_import='/api/import-xlsx'
    assert b.get(agg_url).status_code==403
    raw=a.get(agg_url);assert raw.status_code==200,raw.text
    raw=edit_book(raw.content,'TONG_HOP_QUAN_TRI','CT003',2,4,{8:2,9:5,10:8,'plan':30})
    assert upload(b,bh,agg_import,raw).status_code==403
    commit(a,ah,agg_import,raw)
    row=next(r for r in ok(a.get(plans+q))['rows'] if r['code']=='CT003')
    assert row['target']=='30' and row['actual']=='8',row
    raw=a.get(agg_url+'&include_data=true');assert raw.status_code==200,raw.text
    preview=ok(upload(a,ah,agg_import,raw.content));assert preview['changed_cells']==0 and preview['targets_changed']==0,preview
    planonly=a.get(agg_url);assert planonly.status_code==200
    raw=edit_book(planonly.content,'TONG_HOP_QUAN_TRI','CT003',2,4,{'plan':31})
    commit(a,ah,agg_import,raw)
    row=next(r for r in ok(a.get(plans+q))['rows'] if r['code']=='CT003')
    assert row['target']=='31' and row['actual']=='8',row
    assert ok(v.get(plans+q))['can_edit'] is False
    assert len(ok(v.get(plans+q))['agencies'])==17
    assert b.get(plans+'/export'+q+'&agency=KINHTE').status_code==403
    for client in (a,b,v):
        response=client.get(plans+'/export'+q+'&agency=BXDD&fmt=xlsx')
        assert response.status_code==200,response.text
        sheet=load_workbook(io.BytesIO(response.content)).active
        row=next(r for r in sheet.iter_rows(min_row=6,values_only=True) if r[2]=='CT003')
        assert row[5]==31 and row[6]==8,row
        assert all(r[1]=='Ban Xây dựng Đảng' or r[2] in {x['code'] for x in ok(b.get(plans+q))['rows']} for r in sheet.iter_rows(min_row=6,values_only=True))
        from docx import Document
        response=client.get(plans+'/export'+q+'&agency=BXDD&fmt=docx')
        assert response.status_code==200,response.text
        assert any(row.cells[2].text=='CT003' for row in Document(io.BytesIO(response.content)).tables[0].rows)
    print('PASS V3.3 Excel agency and aggregate download/edit/preview/commit round trips')
    print('PASS synthetic V3.3 role checks, targets, report tracking, party allocation, reminder lifecycle and scoped export')
if __name__=='__main__':run()
