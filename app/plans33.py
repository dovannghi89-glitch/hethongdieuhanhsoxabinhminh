"""V3.3 staged annual-plan workflow. Existing Target is published truth.
Registration is deferred until legacy writers and UI are integrated.
"""
import json
from datetime import datetime, timezone
from fastapi import Request, Depends, HTTPException
from sqlalchemy import Column, Integer, String, Text, DateTime, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from .main import app, Base, Target, auth, admin, getdb, verify_csrf, managed_agency, add_audit
from .core import METRICS, DERIVED_CODES, YEARS, AGENCY_NAME
from .plans33_rules import plan_value

class PlanProposal33(Base):
    __tablename__='v33_plan_proposals'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False)
    code=Column(String(100),nullable=False)
    agency=Column(String(30),nullable=False)
    value=Column(String(80),nullable=False)
    basis=Column(String(500),nullable=False)
    status=Column(String(20),nullable=False)
    version=Column(Integer,nullable=False,default=1)
    actor=Column(String(100),nullable=False)
    note=Column(String(500),nullable=False,default='')
    updated=Column(DateTime(timezone=True),nullable=False)
    __table_args__=(UniqueConstraint('year','code',name='uq_v33_plan_year_code'),)

class PlanRevision33(Base):
    __tablename__='v33_plan_revisions'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    code=Column(String(100),nullable=False)
    agency=Column(String(30),nullable=False)
    actor=Column(String(100),nullable=False)
    action=Column(String(20),nullable=False)
    before=Column(Text,nullable=False)
    after=Column(Text,nullable=False)
    created=Column(DateTime(timezone=True),nullable=False)

# Initial candidate set. No invented targets; specialist directions require review.
SPECIAL_HIGHER={'V3.UBKT.001','V3.UBKT.002','V3.UBKT.003','V3.UBKT.004'}
def direction(code,m):
    if code in DERIVED_CODES or m.get('rule')=='TRẠNG THÁI' or len(code)>30:
        return None
    if m.get('agency_code') not in AGENCY_NAME:return None
    if code in SPECIAL_HIGHER:return 'higher'
    if m.get('category')=='indicator' and m.get('mode') in ('higher','lower'):
        return m['mode']
    return None

def scope(u,agency):
    if u.role=='admin':
        if agency and agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
        return agency
    if u.role!='editor':raise HTTPException(403,'Không có quyền nhập kế hoạch')
    return managed_agency(u,agency or u.agency)

def year_check(year):
    if type(year)!=int or year not in YEARS:raise HTTPException(422,'Năm không hợp lệ')

def state(p):
    if p is None:return None
    return dict(value=p.value,basis=p.basis,status=p.status,version=p.version,actor=p.actor,note=p.note)

def published(db,year,code,lock=False):
    q=select(Target).where(Target.year==year,Target.code==code)
    return db.scalar(q.with_for_update() if lock else q)

def snapshot(p,t):
    return dict(proposal=state(p),approved=t.value if t else None)

def commit(db):
    try:db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Dữ liệu vừa thay đổi, tải lại trước khi tiếp tục')

@app.get('/api/v33/plans')
def plans(request:Request,year:int,agency:str='',db=Depends(getdb)):
    u=auth(request,db);year_check(year);a=scope(u,agency)
    props={p.code:p for p in db.scalars(select(PlanProposal33).where(PlanProposal33.year==year)).all()}
    targets={t.code:t for t in db.scalars(select(Target).where(Target.year==year)).all()}
    rows=[]
    for code,m in METRICS.items():
        d=direction(code,m)
        if not d or (a and m['agency_code']!=a):continue
        p=props.get(code)
        rows.append(dict(code=code,name=m['name'],unit=m.get('unit',''),agency=m['agency_code'],
                         direction=d,**snapshot(p,targets.get(code))))
    return dict(year=year,rows=rows)

@app.post('/api/v33/plans')
async def change_plan(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db);body=await request.json()
    if not isinstance(body,dict):raise HTTPException(422,'Dữ liệu không hợp lệ')
    year=body.get('year');year_check(year)
    code=body.get('code')
    if not isinstance(code,str):raise HTTPException(422,'Sai mã')
    m=METRICS.get(code)
    if not m or not direction(code,m):raise HTTPException(422,'Chỉ tiêu chưa hỗ trợ kế hoạch')
    agency=m['agency_code'];scope(u,agency)
    action=body.get('action')
    if action not in ('draft','submit','approve','reject','reopen'):raise HTTPException(422,'Sai thao tác')
    if action in ('approve','reject','reopen'):admin(request,db)
    p=db.scalar(select(PlanProposal33).where(PlanProposal33.year==year,PlanProposal33.code==code).with_for_update())
    t=published(db,year,code,True)
    version=body.get('version')
    if type(version)!=int or version!=(p.version if p else 0):
        raise HTTPException(409,'Phiên bản đã thay đổi, tải lại')
    before=snapshot(p,t)
    now=datetime.now(timezone.utc)
    note=body.get('note','')
    if not isinstance(note,str) or len(note)>500:raise HTTPException(422,'Ghi chú không hợp lệ')
    if action in ('draft','submit'):
        if p and p.status not in ('draft','rejected'):
            raise HTTPException(409,'Kế hoạch đã gửi hoặc khóa; cần quản trị mở lại')
        # Legacy approved target must not be overwritten without an explicit adjustment.
        if t and p is None:raise HTTPException(409,'Đã có kế hoạch, cần quản trị mở điều chỉnh')
        basis=body.get('basis','')
        if not isinstance(basis,str) or not basis.strip() or len(basis)>500:
            raise HTTPException(422,'Cần căn cứ giao chỉ tiêu')
        try:value=plan_value(body.get('value'),m.get('unit',''))
        except (ValueError,TypeError):raise HTTPException(422,'Kế hoạch không hợp lệ')
        if not p:
            p=PlanProposal33(year=year,code=code,agency=agency,version=0)
            db.add(p)
        p.value=value;p.basis=basis.strip();p.status='draft' if action=='draft' else 'submitted'
    elif action=='reopen':
        if not note.strip():raise HTTPException(422,'Cần lý do điều chỉnh')
        if p and p.status!='approved':raise HTTPException(409,'Chỉ mở kế hoạch đã duyệt')
        if not t:raise HTTPException(409,'Chưa có kế hoạch đã duyệt')
        if not p:
            p=PlanProposal33(year=year,code=code,agency=agency,version=0,
                             value=t.value,basis='Kế hoạch V3.2 – cần bổ sung căn cứ')
            db.add(p)
        p.status='draft'
    else:
        if not p or p.status!='submitted':raise HTTPException(409,'Chỉ xử lý kế hoạch đã gửi')
        if action=='reject':
            if not note.strip():raise HTTPException(422,'Cần lý do trả lại')
            p.status='rejected'
        else:
            if not t:
                t=Target(year=year,code=code,value=p.value);db.add(t)
            else:t.value=p.value
            p.status='approved'
    p.version+=1;p.actor=u.username;p.updated=now;p.note=note.strip()
    after=snapshot(p,t)
    db.add(PlanRevision33(year=year,code=code,agency=agency,actor=u.username,action=action,
                          before=json.dumps(before,ensure_ascii=False),after=json.dumps(after,ensure_ascii=False),created=now))
    add_audit(db,u.username,'V3.3 kế hoạch '+action,f'{year} {code}')
    commit(db)
    return after
