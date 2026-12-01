"""V3.3 annual targets: direct scoped updates, no separate approval."""
from datetime import datetime, timezone
from fastapi import Request, Depends, HTTPException
from sqlalchemy import Column, Integer, String, DateTime, select
from sqlalchemy.exc import IntegrityError
from .main import app, Base, Target, auth, getdb, verify_csrf, managed_agency, add_audit
from .core import METRICS, DERIVED_CODES, YEARS, AGENCY_NAME
from .plans33_rules import plan_value, number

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

@app.get('/api/v33/plans')
def plans(request:Request,year:int,agency:str='',db=Depends(getdb)):
    u=auth(request,db);year_check(year);a=scope(u,agency)
    targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()}
    return dict(year=year,rows=[dict(code=code,name=m['name'],unit=m.get('unit',''),
        agency=m['agency_code'],target=targets.get(code),direction=m.get('mode'))
        for code,m in METRICS.items() if eligible(code,m) and (not a or m['agency_code']==a)])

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
