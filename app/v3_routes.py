"""Additive V3 functions; no existing tables are altered."""
import json,re
from datetime import date,datetime,timezone
from decimal import Decimal,InvalidOperation
from sqlalchemy import Column,Integer,String,Text,ForeignKey,select,UniqueConstraint
from fastapi import Request,Depends,HTTPException
from fastapi.responses import FileResponse,RedirectResponse
from .main import app,Base,ROOT,getdb,auth,admin,verify_csrf,current,add_audit,Entry,Report
from .core import METRICS,DERIVED_CODES,AGENCY_NAME,YEARS,calc_series,reporting_bounds

class PersonalTheme(Base):
    __tablename__='v3_personal_theme'
    user_id=Column(Integer,ForeignKey('users.id'),primary_key=True)
    config=Column(Text,nullable=False)
class ResolutionGoal(Base):
    __tablename__='v3_resolution_goals'
    id=Column(Integer,primary_key=True)
    resolution=Column(String(120),nullable=False)
    year=Column(Integer,nullable=False)
    code=Column(String(100),nullable=False)
    target=Column(String(80),nullable=False)
    direction=Column(String(10),nullable=False)
    basis=Column(Text,nullable=False)
    __table_args__=(UniqueConstraint('resolution','year','code'),)
class Task(Base):
    __tablename__='v3_tasks'
    code=Column(String(70),primary_key=True)
    title=Column(Text,nullable=False)
    agency=Column(String(30),nullable=False)
    basis=Column(Text,nullable=False)
    assigned=Column(String(10),nullable=False)
    due=Column(String(10),nullable=False)
    product=Column(Text,nullable=False)
    metric=Column(String(100),nullable=False,default='')
    resolution=Column(String(120),nullable=False,default='')
    status=Column(String(20),nullable=False,default='new')
    progress=Column(Integer,nullable=False,default=0)
    completed=Column(String(10),nullable=True)
class TaskEvent(Base):
    __tablename__='v3_task_events'
    id=Column(Integer,primary_key=True)
    task=Column(String(70),ForeignKey('v3_tasks.code'),nullable=False)
    actor=Column(String(70),nullable=False)
    at=Column(String(40),nullable=False)
    payload=Column(Text,nullable=False)

def text_field(p,k,n,required=True):
    v=p.get(k,'')
    if not isinstance(v,str) or len(v)>n or (required and not v.strip()):raise HTTPException(422,'Thiếu hoặc sai '+k)
    return v.strip()
def date_field(p,k):
    try:return date.fromisoformat(text_field(p,k,10)).isoformat()
    except ValueError:raise HTTPException(422,'Ngày không hợp lệ: '+k)
def event(db,u,t,p):
    db.add(TaskEvent(task=t.code,actor=u.username,at=datetime.now(timezone.utc).isoformat(),payload=json.dumps(p,ensure_ascii=False)))
def obj(row):return {c.name:getattr(row,c.name) for c in row.__table__.columns}

@app.get('/api/v3/aggregate-template')
def aggregate_template(request:Request,year:int=2026,include_data:bool=False,db=Depends(getdb)):
    admin(request,db)
    from .main import Target
    from .plans33 import eligible,year_check
    from .v3_helpers import make_aggregate_workbook
    from fastapi.responses import StreamingResponse
    year_check(year)
    p=ROOT.parent/'excel_v3/BINH_MINH_TONG_HOP_QUAN_TRI_V3_DU_THAO.xlsx'
    targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()} if include_data else {}
    entries={(e.agency,e.week,e.code):e.value for e in db.scalars(select(Entry).where(Entry.year==year)).all()} if include_data else {}
    try:out=make_aggregate_workbook(p,year,targets,entries,eligible)
    except (ValueError,ArithmeticError) as exc:raise HTTPException(422,str(exc))
    return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="BINH_MINH_QUAN_TRI_{year}_V33.xlsx"','Cache-Control':'no-store'})

@app.get('/api/v3/theme')
def get_theme(request:Request,db=Depends(getdb)):
    u=auth(request,db);r=db.get(PersonalTheme,u.id);return json.loads(r.config) if r else {}
@app.post('/api/v3/theme')
async def set_theme(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db);p=await request.json()
    if not isinstance(p,dict) or set(p)-{'palette','font','scale'}:raise HTTPException(422,'Cấu hình không hợp lệ')
    if p and (p.get('palette') not in ('default','blue','green','burgundy','purple','dark') or p.get('font') not in ('system','arial','tahoma','serif') or type(p.get('scale'))!=int or not 90<=p['scale']<=125):raise HTTPException(422,'Cấu hình không hợp lệ')
    r=db.get(PersonalTheme,u.id)
    if r:r.config=json.dumps(p)
    else:db.add(PersonalTheme(user_id=u.id,config=json.dumps(p)))
    db.commit();return p

@app.get('/v3-dieu-hanh')
def v3_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',303)
    if u.must_change:return RedirectResponse('/tai-khoan',303)
    return FileResponse(ROOT/'static/v3.html')

@app.get('/api/v3/catalog')
def v3_catalog(request:Request,db=Depends(getdb)):
    u=auth(request,db)
    return {'agencies':AGENCY_NAME,'metrics':[{'code':k,'name':m['name'],'unit':m.get('unit',''),'agency':m['agency_code'],'status':m.get('status','')} for k,m in METRICS.items() if k not in DERIVED_CODES and m['rule']!='TRẠNG THÁI']}

@app.post('/api/v3/goals')
async def create_goal(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    code=text_field(p,'code',100);r=text_field(p,'resolution',120);basis=text_field(p,'basis',1000);y=p.get('year');d=p.get('direction')
    if y not in YEARS or code not in METRICS or code in DERIVED_CODES or METRICS[code]['rule']=='TRẠNG THÁI' or d not in ('min','max'):raise HTTPException(422,'Chỉ tiêu/năm/chiều đánh giá không hợp lệ')
    if METRICS[code].get('status')=='DE_XUAT':raise HTTPException(422,'Chỉ tiêu đề xuất chưa được xác nhận; không giao kế hoạch chính thức')
    try:
        n=Decimal(str(p.get('target')))
        if not n.is_finite() or n<0 or n>10**13:raise ValueError()
    except (ValueError,InvalidOperation):raise HTTPException(422,'Kế hoạch không hợp lệ')
    if db.scalar(select(ResolutionGoal).where(ResolutionGoal.resolution==r,ResolutionGoal.year==y,ResolutionGoal.code==code)):raise HTTPException(409,'Chỉ tiêu đã có; không ghi đè')
    db.add(ResolutionGoal(resolution=r,year=y,code=code,target=str(n),direction=d,basis=basis));add_audit(db,u.username,'Giao chỉ tiêu nghị quyết',code);db.commit();return {'ok':True}
@app.get('/api/v3/goals')
def goals(request:Request,year:int=2026,week:int=52,db=Depends(getdb)):
    u=auth(request,db)
    if year not in YEARS or not 1<=week<=52:raise HTTPException(422,'Kỳ không hợp lệ')
    approved={(r.week,r.agency) for r in db.scalars(select(Report).where(Report.year==year,Report.week<=week,Report.status=='approved'))}
    raw=db.scalars(select(Entry).where(Entry.year==year,Entry.week<=week)).all();out=[]
    for g in db.scalars(select(ResolutionGoal).where(ResolutionGoal.year==year)):
        m=METRICS[g.code]
        if u.role=='editor' and m['agency_code']!=u.agency:continue
        vals=sorted((x.week,x.value) for x in raw if x.code==g.code and x.agency==m['agency_code'] and (x.week,x.agency) in approved)
        actual=calc_series(vals,m['rule'],week)
        target=float(g.target);a=float(actual) if actual is not None else None
        status='Chưa có số liệu' if a is None else ('Đạt ngưỡng năm' if (a>=target if g.direction=='min' else a<=target) else ('Chưa đạt' if week==52 else 'Đang theo dõi'))
        out.append({**obj(g),'name':m['name'],'unit':m.get('unit',''),'actual':a,'status':status,'last_week':vals[-1][0] if vals else None})
    return {'rows':out}

@app.post('/api/v3/tasks')
async def create_task(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json();code=text_field(p,'code',70)
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',code):raise HTTPException(422,'Mã nhiệm vụ không hợp lệ')
    if db.get(Task,code):raise HTTPException(409,'Mã đã tồn tại')
    agency=text_field(p,'agency',30);assigned=date_field(p,'assigned');due=date_field(p,'due');metric=text_field(p,'metric',100,False)
    if agency not in AGENCY_NAME or due<assigned or (metric and metric not in METRICS):raise HTTPException(422,'Cơ quan, thời hạn hoặc mã chỉ tiêu không hợp lệ')
    t=Task(code=code,title=text_field(p,'title',1000),agency=agency,basis=text_field(p,'basis',1000),assigned=assigned,due=due,product=text_field(p,'product',1000),metric=metric,resolution=text_field(p,'resolution',120,False));db.add(t);db.flush();event(db,u,t,{'action':'create','data':obj(t)});db.commit();return {'ok':True}
@app.post('/api/v3/tasks/{code}/update')
async def update_task(code:str,request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db);p=await request.json();t=db.scalar(select(Task).where(Task.code==code).with_for_update())
    if not t:raise HTTPException(404,'Không có nhiệm vụ')
    if u.role!='admin' and not (u.role=='editor' and t.agency==u.agency):raise HTTPException(403,'Không có quyền')
    action=p.get('action');note=text_field(p,'note',1500);before=obj(t)
    if action=='progress':
        n=p.get('progress')
        if t.status in ('done','paused') or type(n)!=int or not 0<=n<=100:raise HTTPException(422,'Tiến độ không hợp lệ')
        t.progress=n;t.status='pending' if n==100 else 'doing'
    elif u.role=='admin' and action=='confirm' and t.status=='pending':
        t.status='done';t.completed=date.today().isoformat()
    elif u.role=='admin' and action=='extend' and t.status!='done':
        due=date_field(p,'due')
        if due<=t.due:raise HTTPException(422,'Hạn mới phải sau hạn cũ')
        t.due=due
    elif u.role=='admin' and action=='pause' and t.status not in ('done','paused'):t.status='paused'
    elif u.role=='admin' and action=='resume' and t.status=='paused':t.status='doing'
    else:raise HTTPException(422,'Không được thực hiện thao tác này')
    event(db,u,t,{'action':action,'note':note,'before':before,'after':obj(t)});db.commit();return {'ok':True}
@app.get('/api/v3/tasks')
def tasks(request:Request,start:str='2025-01-01',end:str='2030-12-31',db=Depends(getdb)):
    u=auth(request,db)
    try:a=date.fromisoformat(start);b=date.fromisoformat(end)
    except ValueError:raise HTTPException(422,'Kỳ không hợp lệ')
    if a>b:raise HTTPException(422,'Kỳ không hợp lệ')
    out=[];today=date.today().isoformat()
    for t in db.scalars(select(Task).where(Task.assigned<=end)):
        if u.role=='editor' and t.agency!=u.agency:continue
        if t.completed and t.completed<start:continue
        history=[obj(x) for x in db.scalars(select(TaskEvent).where(TaskEvent.task==t.code).order_by(TaskEvent.id))]
        out.append({**obj(t),'overdue':t.status not in ('done','paused') and t.due<today,'history':history})
    return {'rows':out,'note':'Lọc nhiệm vụ giao trước cuối kỳ, chưa hoàn thành trước đầu kỳ; trạng thái hiện tại, không phải ảnh chụp lịch sử.'}
