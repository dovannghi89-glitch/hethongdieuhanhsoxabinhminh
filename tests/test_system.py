import os,re,sys, tempfile, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DB=tempfile.TemporaryDirectory()
os.environ.update(APP_ENV='development',DATABASE_URL='sqlite:///'+DB.name+'/db.sqlite3',
 SESSION_SECRET='test-secret-only-not-production-'+'S'*80,ALLOWED_HOSTS='*',ADMIN_USERNAME='quantri',
 ADMIN_INITIAL_PASSWORD='AdminPasswordForLocalTests_123')
sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from app.main import app,SessionLocal,Entry,Report,User,auth
from sqlalchemy import select
from app.core import AGENCIES, METRICS,DERIVED_CODES

def login(c,name,password):
    page=c.get('/dang-nhap');assert page.status_code==200
    token=re.search('id="csrf" value="([^"]+)',page.text).group(1)
    r=c.post('/api/login',json={'username':name,'password':password},headers={'x-csrf-token':token})
    assert r.status_code==200, (name,r.text)
    return c.get('/api/me').json()['csrf']

def change(c,token,old,new):
    r=c.post('/api/password',json={'old':old,'new':new},headers={'x-csrf-token':token});assert r.status_code==200,r.text

def post_file(c,path,token,action='preview',digest=None):
    form={'action':action}
    if action=='commit':form.update({'confirm':'yes','preview_token':digest or ''})
    with open(path,'rb') as file:r=c.post('/api/import-don-vi',data=form,files={'file':(path.name,file,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')},headers={'x-csrf-token':token})
    return r

def run():
 with TestClient(app) as c:
    admincsrf=login(c,'quantri','AdminPasswordForLocalTests_123')
    change(c,admincsrf,'AdminPasswordForLocalTests_123','AdminStrongAfterChange_123')
    admincsrf=login(c,'quantri','AdminStrongAfterChange_123')
    # New TTCUDVC agency listed and template downloadable by admin.
    r=c.get('/api/users');assert r.status_code==200
    assert any(x['code']=='TTCUDVC' for x in r.json()['missing_agencies'])
    for agency,_,__ in AGENCIES:
       r=c.get('/api/mau-excel-don-vi?agency='+agency)
       assert r.status_code==200 and len(r.content)>1000,agency
    prov=c.post('/api/users/provision',json={'agency':'TTCUDVC','username':'trungtam_cungung'},headers={'x-csrf-token':admincsrf})
    assert prov.status_code==200,prov.text
    editor_pwd=prov.json()['initial_password']
    # User can't request templates for other agencies.
    other=TestClient(app)
    with other as oc:
      ec=login(oc,'trungtam_cungung',editor_pwd)
      change(oc,ec,editor_pwd,'NewPasswordEditor_123')
      ec=login(oc,'trungtam_cungung','NewPasswordEditor_123')
      assert oc.get('/api/mau-excel-don-vi?agency=BXDD').status_code==403
      assert oc.get('/api/mau-excel-don-vi?agency=TTCUDVC').status_code==200
      fixture=ROOT/'test_fixtures/TTCUDVC_TEST.xlsx'
      preview=post_file(oc,fixture,ec).json()
      assert preview['year']==2026 and preview['changed_cells']==3,preview
      assert preview['affected_weeks']==[1,2],preview
      assert preview['publication']=='submitted'
      assert post_file(oc,fixture,ec,'commit').status_code==409  # must use preview digest
      result=post_file(oc,fixture,ec,'commit',preview['preview_token'])
      assert result.status_code==200,result.text
      # The same file is idempotent, submitted data can't be silently overwritten.
      p2=post_file(oc,fixture,ec)
      assert p2.status_code==200,p2.text
      assert p2.json()['changed_cells']==0
      assert post_file(oc,ROOT/'test_fixtures/VPDU_TEST.xlsx',ec).status_code==403
      assert oc.get('/api/chi-tiet-co-quan?year=2026&week=2&agency=VPDU').json()['rows'][0]['agency']=='TTCUDVC'
      # Not approved yet so Dashboard detail must not show 4+6 or 0.
      details=oc.get('/api/chi-tiet-co-quan?year=2026&week=2').json()
      assert all(x['actual'] is None for x in details['rows'] if x['code'].startswith('TTCUDVC.'))
      assert oc.get('/phe-duyet',follow_redirects=False).status_code==303
    # Approval makes reported numbers visible and maintains the reporting rules.
    review=c.post('/api/review',json={'year':2026,'week':1,'agency':'TTCUDVC','action':'approve'},headers={'x-csrf-token':admincsrf})
    assert review.status_code==200,review.text
    review=c.post('/api/review',json={'year':2026,'week':2,'agency':'TTCUDVC','action':'approve'},headers={'x-csrf-token':admincsrf})
    assert review.status_code==200,review.text
    d=c.get('/api/chi-tiet-co-quan?year=2026&week=2&agency=TTCUDVC').json()
    by={x['code']:x for x in d['rows']}
    assert by['TTCUDVC.01']['actual']==10.0,by['TTCUDVC.01']
    assert by['TTCUDVC.02']['actual']==0.0,by['TTCUDVC.02']
    assert by['TTCUDVC.03']['actual'] is None
    # Admin direct upload publishes immediately with no additional approval.
    v=ROOT/'test_fixtures/VPDU_TEST.xlsx'
    p=post_file(c,v,admincsrf).json()
    assert p['publication']=='approved'
    q=post_file(c,v,admincsrf,'commit',p['preview_token'])
    assert q.status_code==200,q.text
    k=c.get('/api/chi-tiet-co-quan?year=2026&week=2&agency=VPDU').json()['rows']
    row=next(x for x in k if x['code']=='CT004')
    assert row['actual']=='3',row
    # A pre-upgrade workbook keeps working despite missing all new BM.* codes.
    legacy=post_file(c,ROOT/'test_fixtures/VPDU_OLD_TEMPLATE_TEST.xlsx',admincsrf)
    assert legacy.status_code==200,legacy.text
    assert legacy.json()['missing_codes']>0,legacy.json()
    with SessionLocal() as db:
      assert db.scalar(select(Report).where(Report.agency=='VPDU',Report.week==1)).status=='approved'
      assert db.scalar(select(Entry).where(Entry.agency=='TTCUDVC',Entry.week==1,Entry.code=='TTCUDVC.02')).value=='0'
    assert c.get('/api/snapshots').status_code==200
    assert c.get('/bang-dieu-hanh').status_code==200
    assert c.get('/chi-tiet-co-quan').status_code==200
 print('PASS: 13 agencies + admin templates, account roles, preview token, XLSX parsing, week aggregation, approval, published board, zero/blank/idempotence')

if __name__=='__main__':run()
