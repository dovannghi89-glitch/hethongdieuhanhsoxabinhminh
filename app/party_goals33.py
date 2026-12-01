"""V3.3 organization allocations: CT003 only, independently reconciled with approved totals."""
import json
from datetime import datetime, timezone
from fastapi import Request, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import Column, Integer, String, Text, DateTime, select
from sqlalchemy.exc import IntegrityError
from .main import app, Base, ROOT, auth, getdb, verify_csrf, checked_period, add_audit, Target, Entry, Report
from .core import ROSTER, METRICS
from .plans33 import annual_actual
from .plans33_rules import progress, number

CODE='CT003'
ORGS={x['id']:x for x in ROSTER['organizations']}

class PartyGoal33(Base):
    __tablename__='v33_party_goals'
    year=Column(Integer,primary_key=True)
    org=Column(String(30),primary_key=True)
    target=Column(Integer,nullable=True)
    actuals=Column(Text,nullable=False,default='{}')
    version=Column(Integer,nullable=False,default=0)

class PartyGoalHistory33(Base):
    __tablename__='v33_party_goal_history'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    org=Column(String(30),nullable=False)
    actor=Column(String(100),nullable=False)
    before=Column(Text,nullable=False)
    after=Column(Text,nullable=False)
    created=Column(DateTime(timezone=True),nullable=False)

def can_edit(u):
    return u.role=='admin' or (u.role=='editor' and u.agency=='BXDD')

def check_read(u):
    if not can_edit(u) and u.role!='viewer':raise HTTPException(403,'Chỉ lãnh đạo, quản trị và Ban Xây dựng Đảng được xem')

def check_count(v):
    if type(v)!=int or not 0<=v<=1000000:raise HTTPException(422,'Chỉ nhận số nguyên không âm')
    return v

def state(r):
    return dict(target=r.target if r else None,actuals=json.loads(r.actuals) if r else {},version=r.version if r else 0)

def row_view(org,r,week):
    st=state(r);series=st['actuals'];weeks=[int(w) for w in series if int(w)<=week]
    last=max(weeks,default=None);actual=series[str(last)] if last is not None else None
    result=progress(actual,st['target'],'higher')
    return dict(org=org['id'],name=org['name'],target=st['target'],actual=actual,last_week=last,
                current_week=series.get(str(week)),version=st['version'],**result)

def check_series(series,week,value):
    # Do not change or redistribute other weeks; corrections must be consistent.
    for w,v in series.items():
        n=int(w)
        if (n<week and v>value) or (n>week and v<value):
            raise HTTPException(422,f'Lũy kế không phù hợp tuần {n}; kiểm tra các kỳ liên quan')

@app.get('/chi-tieu-to-chuc-dang')
def page(request:Request,db=Depends(getdb)):
    u=auth(request,db);check_read(u)
    return FileResponse(ROOT/'static/party_goals33.html')

@app.get('/api/v33/party-goals')
def listing(request:Request,year:int,week:int=52,db=Depends(getdb)):
    u=auth(request,db);check_read(u);checked_period(year,week)
    saved={r.org:r for r in db.scalars(select(PartyGoal33).where(PartyGoal33.year==year)).all()}
    rows=[row_view(org,saved.get(org['id']),week) for org in ORGS.values()]
    target=db.scalar(select(Target).where(Target.year==year,Target.code==CODE))
    approved={r.week for r in db.scalars(select(Report).where(Report.year==year,Report.agency=='BXDD',Report.week<=week,Report.status=='approved')).all()}
    records=[(e.week,e.value) for e in db.scalars(select(Entry).where(Entry.year==year,Entry.agency=='BXDD',Entry.code==CODE,Entry.week<=week)).all() if e.week in approved]
    official_actual=None
    try:official_actual,_=annual_actual(records,METRICS[CODE]['rule'])
    except (ValueError,TypeError):pass
    planned=[r['target'] for r in rows if r['target'] is not None]
    actual=[r['actual'] for r in rows if r['actual'] is not None]
    return dict(year=year,week=week,code=CODE,name=METRICS[CODE]['name'],rows=rows,can_edit=can_edit(u),
        summary=dict(official_target=target.value if target else None,
            official_actual=str(official_actual) if official_actual is not None else None,
            allocated=sum(planned) if planned else None,allocated_count=len(planned),
            actual_sum=sum(actual) if actual else None,actual_count=len(actual),
            current_week_count=sum(r['current_week'] is not None for r in rows),total=len(rows)))

@app.post('/api/v33/party-goals')
async def save(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db)
    if not can_edit(u):raise HTTPException(403,'Không có quyền cập nhật')
    p=await request.json()
    if not isinstance(p,dict) or p.get('confirm') is not True or type(p.get('year'))!=int or type(p.get('week'))!=int:
        raise HTTPException(422,'Dữ liệu hoặc xác nhận không hợp lệ')
    year,week,org=p['year'],p['week'],p.get('org')
    checked_period(year,week)
    if not isinstance(org,str) or org not in ORGS or type(p.get('version'))!=int:
        raise HTTPException(422,'Mã tổ chức hoặc phiên bản không hợp lệ')
    if 'target' not in p and 'actual' not in p:raise HTTPException(422,'Chưa có số liệu cập nhật')
    target=check_count(p['target']) if 'target' in p else None
    actual=check_count(p['actual']) if 'actual' in p else None
    r=db.scalar(select(PartyGoal33).where(PartyGoal33.year==year,PartyGoal33.org==org).with_for_update())
    before=state(r)
    if p['version']!=before['version']:raise HTTPException(409,'Dữ liệu đã thay đổi, tải lại')
    series=dict(before['actuals'])
    if actual is not None:
        check_series(series,week,actual);series[str(week)]=actual
    new_target=target if target is not None else before['target']
    if new_target==before['target'] and series==before['actuals']:
        return dict(ok=True,changed=False)
    if r is None:r=PartyGoal33(year=year,org=org,version=0,actuals='{}');db.add(r)
    r.target=new_target;r.actuals=json.dumps(series,ensure_ascii=False,sort_keys=True);r.version=before['version']+1
    after=state(r)
    db.add(PartyGoalHistory33(year=year,org=org,actor=u.username,before=json.dumps(before,ensure_ascii=False),
        after=json.dumps(after,ensure_ascii=False),created=datetime.now(timezone.utc)))
    add_audit(db,u.username,'Cập nhật chỉ tiêu tổ chức đảng',f'{year} {org} T{week:02d}')
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Dữ liệu vừa thay đổi, tải lại')
    return dict(ok=True,changed=True,row=row_view(ORGS[org],r,week))
