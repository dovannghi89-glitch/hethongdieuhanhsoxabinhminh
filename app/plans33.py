"""V3.3 annual targets: direct scoped updates, no separate approval."""
from datetime import datetime, timezone
from fastapi import Request, Depends, HTTPException
from sqlalchemy import Column, Integer, String, DateTime, select
from sqlalchemy.exc import IntegrityError
from .main import app, Base, Target, Entry, Report, auth, getdb, verify_csrf, managed_agency, add_audit
from .core import METRICS, DERIVED_CODES, YEARS, AGENCY_NAME
from .plans33_rules import plan_value, number, progress

class PlanRevision33(Base):
    __tablename__='v33_plan_history'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    code=Column(String(100),nullable=False)
    agency=Column(String(30),nullable=False)
    actor=Column(String(100),nullable=False)
    before=Column(String(80),nullable=True)
    after=Column(String(80),nullable=True)
    created=Column(DateTime(timezone=True),nullable=False)

def eligible(code,m):
    return bool(m and code not in DERIVED_CODES and len(code)<=30
                and m.get('rule')!='TRẠNG THÁI' and m.get('agency_code') in AGENCY_NAME)

def scope(u,agency):
    if u.role=='admin':
        if agency and agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
        return agency
    if u.role!='editor':raise HTTPException(403,'Không có quyền cập nhật kế hoạch')
    return managed_agency(u,agency or u.agency)

def year_check(year):
    if type(year)!=int or year not in YEARS:raise HTTPException(422,'Năm không hợp lệ')

def apply_target(db,u,year,code,raw,expected):
    year_check(year)
    m=METRICS.get(code)
    if not eligible(code,m):raise HTTPException(422,'Chỉ tiêu không hỗ trợ kế hoạch')
    agency=m['agency_code'];scope(u,agency)
    t=db.scalar(select(Target).where(Target.year==year,Target.code==code).with_for_update())
    old=t.value if t else None
    if old!=expected:raise HTTPException(409,'Kế hoạch đã thay đổi; tải lại và kiểm tra')
    if raw is None or str(raw).strip()=='':return False
    try:value=plan_value(raw,m.get('unit',''))
    except (ValueError,TypeError):raise HTTPException(422,'Kế hoạch không hợp lệ')
    if old is not None:
        try:
            if number(old)==number(value):return False
        except ValueError:pass
    if t:t.value=value
    else:db.add(Target(year=year,code=code,value=value))
    db.add(PlanRevision33(year=year,code=code,agency=agency,actor=u.username,
                          before=old,after=value,created=datetime.now(timezone.utc)))
    add_audit(db,u.username,'V3.3 cập nhật kế hoạch',f'{year} {code}')
    return True

def annual_actual(records, rule):
    # Stored PHÁT SINH records are weekly deltas. Never sum snapshots.
    values=[(w,number(v)) for w,v in sorted(records) if v is not None and str(v).strip()]
    if not values:return None,None
    if any(v is None for _,v in values):raise ValueError('Số liệu không hợp lệ')
    return (sum(v for _,v in values) if rule=='PHÁT SINH' else values[-1][1]),values[-1][0]

@app.get('/api/v33/plans')
def plans(request:Request,year:int,agency:str='',week:int=52,db=Depends(getdb)):
    u=auth(request,db);year_check(year)
    if u.role=='viewer':
        if agency and agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
        a=agency
    else:a=scope(u,agency)
    if not 1<=week<=52:raise HTTPException(422,'Tuần không hợp lệ')
    targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()}
    approved=set(db.execute(select(Report.agency,Report.week).where(Report.year==year,Report.week<=week,Report.status=='approved')).all())
    records={}
    for e in db.scalars(select(Entry).where(Entry.year==year,Entry.week<=week)).all():
        m=METRICS.get(e.code)
        if eligible(e.code,m) and m['agency_code']==e.agency and (not a or a==e.agency) and (e.agency,e.week) in approved:
            records.setdefault(e.code,[]).append((e.week,e.value))
    rows=[]
    for code,m in METRICS.items():
        if not eligible(code,m) or (a and m['agency_code']!=a):continue
        direction=m.get('mode')
        target=targets.get(code)
        actual=last=None
        result=dict(status='unclassified',percent=None,remaining=None)
        try:
            actual,last=annual_actual(records.get(code,[]),m['rule'])
            if target is None:result['status']='no_plan'
            elif actual is None:result['status']='missing'
            elif direction in ('higher','lower'):result=progress(actual,target,direction)
        except (ValueError,TypeError):
            result=dict(status='invalid',percent=None,remaining=None)
        rows.append(dict(code=code,name=m['name'],unit=m.get('unit',''),agency=m['agency_code'],
            target=target,direction=direction,actual=str(actual) if actual is not None else None,
            last_week=last,approved_weeks=sum(1 for w in range(1,week+1) if (m['agency_code'],w) in approved),**result))
    return dict(year=year,week=week,rows=rows,can_edit=u.role in ('admin','editor'),agencies=[dict(code=k,name=v) for k,v in AGENCY_NAME.items() if u.role!='editor' or k==u.agency])

@app.post('/api/v33/plans')
async def change_plan(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db);body=await request.json()
    if not isinstance(body,dict) or not isinstance(body.get('code'),str) or 'expected' not in body:
        raise HTTPException(422,'Dữ liệu không hợp lệ')
    if body.get('confirm') is not True:raise HTTPException(422,'Cần xác nhận cập nhật')
    changed=apply_target(db,u,body.get('year'),body['code'],body.get('value'),body['expected'])
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Dữ liệu vừa thay đổi, tải lại')
    return dict(ok=True,changed=changed)
