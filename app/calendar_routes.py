"""Work calendar: independent additive tables; no change to weekly data."""
from datetime import date,datetime,timedelta,timezone,time
from io import BytesIO
import json
from sqlalchemy import Column,Integer,String,Text,select,update
from fastapi import Request,Depends,HTTPException
from fastapi.responses import FileResponse,StreamingResponse
from .main import app,Base,ROOT,getdb,auth,admin,verify_csrf,add_audit
from .core import AGENCY_NAME
from .calendar_files import export_calendar

KINDS=['Hội nghị Ban Thường vụ','Hội nghị Ban Chấp hành','Họp Thường trực Đảng ủy','Hội nghị cấp tỉnh','Làm việc với cơ quan','Tiếp công dân','Đối thoại với Nhân dân','Công tác cơ sở','Hoạt động khác']
STATUSES=['draft','official','done','postponed','cancelled']
STATUS_LABEL={'draft':'Dự kiến','official':'Chính thức','done':'Đã thực hiện','postponed':'Hoãn','cancelled':'Hủy','proposal':'Đề xuất'}
FIELDS=('day','start','end','title','kind','host','place','people','prepare','note','status','visibility')
class CalendarEvent(Base):
    __tablename__='v31_calendar_events'
    id=Column(Integer,primary_key=True)
    day=Column(String(10),nullable=False,index=True)
    start=Column(String(5),nullable=False)
    end=Column(String(5),nullable=False)
    title=Column(Text,nullable=False)
    kind=Column(String(80),nullable=False)
    host=Column(String(250),nullable=False)
    place=Column(String(250),nullable=False)
    people=Column(Text,nullable=False)
    prepare=Column(String(250),nullable=False)
    note=Column(Text,nullable=False)
    status=Column(String(20),nullable=False)
    visibility=Column(String(20),nullable=False)
    owner=Column(Integer,nullable=False)
    version=Column(Integer,nullable=False,default=1)
class CalendarRevision(Base):
    __tablename__='v31_calendar_revisions'
    id=Column(Integer,primary_key=True)
    event_id=Column(Integer,nullable=False,index=True)
    actor=Column(String(70),nullable=False)
    at=Column(String(40),nullable=False)
    before=Column(Text,nullable=False)
    after=Column(Text,nullable=False)
def serial(e):
    return {**{k:getattr(e,k) for k in FIELDS},'id':e.id,'version':e.version}
def can_see(e,u):
    return u.role=='admin' or (e.visibility=='shared' and e.status in ('official','done','postponed','cancelled')) or (e.status=='proposal' and e.owner==u.id)
def span(start,end):
    try:a=date.fromisoformat(start);b=date.fromisoformat(end)
    except (TypeError,ValueError):raise HTTPException(422,'Ngày không hợp lệ')
    if a>b or (b-a).days>366:raise HTTPException(422,'Chọn tối đa 367 ngày')
    return a,b
def clean(p,proposal=False):
    out={}
    limits={'day':10,'start':5,'end':5,'title':1000,'kind':80,'host':250,'place':250,'people':2000,'prepare':250,'note':2000,'status':20,'visibility':20}
    for k,n in limits.items():
        v=p.get(k,'')
        if not isinstance(v,str) or len(v)>n:raise HTTPException(422,'Sai trường '+k)
        out[k]=v.strip()
    span(out['day'],out['day'])
    try:
        for k in ('start','end'):
            t=time.fromisoformat(out[k])
            if t.strftime('%H:%M')!=out[k]:raise ValueError()
        if out['end']<=out['start']:raise ValueError()
    except ValueError:raise HTTPException(422,'Giờ kết thúc phải sau giờ bắt đầu, dạng HH:MM')
    if not out['title'] or out['kind'] not in KINDS:raise HTTPException(422,'Thiếu nội dung hoặc sai loại lịch')
    if proposal:out.update(status='proposal',visibility='internal')
    if out['status'] not in STATUSES+(['proposal'] if proposal else []) or out['visibility'] not in ('shared','internal'):
        raise HTTPException(422,'Sai trạng thái hoặc phạm vi')
    return out
def rows(db,u,start,end,tv=False):
    a,b=span(start,end)
    es=db.scalars(select(CalendarEvent).where(CalendarEvent.day>=a.isoformat(),CalendarEvent.day<=b.isoformat()).order_by(CalendarEvent.day,CalendarEvent.start,CalendarEvent.id)).all()
    return [serial(e) for e in es if can_see(e,u) and (not tv or (e.visibility=='shared' and e.status in ('official','done')))]
def conflicts(db,p,ignore=None):
    if p['status'] not in ('official','draft'):return []
    es=db.scalars(select(CalendarEvent).where(CalendarEvent.day==p['day'],CalendarEvent.start<p['end'],CalendarEvent.end>p['start'],CalendarEvent.status.in_(['official','draft']))).all()
    return [e.id for e in es if e.id!=ignore and any(p[k] and p[k].casefold()==getattr(e,k).casefold() for k in ('host','place'))]
def revision(db,u,e,before):
    db.add(CalendarRevision(event_id=e.id,actor=u.username,at=datetime.now(timezone.utc).isoformat(),before=json.dumps(before,ensure_ascii=False),after=json.dumps(serial(e),ensure_ascii=False)))
    add_audit(db,u.username,'Cập nhật lịch công tác',str(e.id))
@app.get('/lich-cong-tac')
def calendar_page(request:Request,db=Depends(getdb)):
    auth(request,db)
    return FileResponse(ROOT/'static/calendar.html')
@app.get('/api/v3/calendar')
def calendar_list(request:Request,start:str,end:str,tv:bool=False,db=Depends(getdb)):
    u=auth(request,db)
    return {'rows':rows(db,u,start,end,tv),'role':u.role,'kinds':KINDS,'statuses':STATUS_LABEL,'agencies':AGENCY_NAME}
@app.post('/api/v3/calendar')
async def calendar_add(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db)
    if u.role not in ('admin','editor'):raise HTTPException(403,'Không có quyền thêm lịch')
    p=await request.json()
    v=clean(p,u.role=='editor')
    if u.role=='editor':v['prepare']=AGENCY_NAME.get(u.agency,'')
    overlap=conflicts(db,v)
    if overlap and p.get('confirm_overlap') is not True:raise HTTPException(409,'Trùng giờ chủ trì hoặc địa điểm; xác nhận trước khi lưu')
    e=CalendarEvent(**v,owner=u.id,version=1);db.add(e);db.flush();revision(db,u,e,{});db.commit()
    return serial(e)
@app.put('/api/v3/calendar/{event_id}')
async def calendar_update(event_id:int,request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json();v=clean(p)
    e=db.get(CalendarEvent,event_id)
    if not e:raise HTTPException(404,'Không tìm thấy lịch')
    if p.get('version')!=e.version:raise HTTPException(409,'Lịch đã được cập nhật, tải lại')
    if conflicts(db,v,e.id) and p.get('confirm_overlap') is not True:raise HTTPException(409,'Trùng giờ chủ trì hoặc địa điểm; xác nhận trước khi lưu')
    before=serial(e)
    result=db.execute(update(CalendarEvent).where(CalendarEvent.id==event_id,CalendarEvent.version==p['version']).values(**v,version=e.version+1))
    if result.rowcount!=1:raise HTTPException(409,'Lịch đã được cập nhật, tải lại')
    db.refresh(e);revision(db,u,e,before);db.commit();return serial(e)
@app.get('/api/v3/calendar/{event_id}/history')
def calendar_history(event_id:int,request:Request,db=Depends(getdb)):
    admin(request,db)
    return [{'actor':r.actor,'at':r.at,'before':json.loads(r.before),'after':json.loads(r.after)} for r in db.scalars(select(CalendarRevision).where(CalendarRevision.event_id==event_id).order_by(CalendarRevision.id.desc()).limit(100)).all()]
@app.get('/api/v3/calendar-export')
def calendar_export(request:Request,start:str,end:str,fmt:str='xlsx',db=Depends(getdb),scope:str='published'):
    u=auth(request,db);data=rows(db,u,start,end)
    # Published shared calendar only for ordinary exports; admin can access internal via UI.
    if scope not in ('published','all'):raise HTTPException(422,'Sai phạm vi xuất')
    if scope=='all' and u.role!='admin':raise HTTPException(403,'Chỉ quản trị được xuất lịch nội bộ')
    if scope=='published':data=[r for r in data if r['visibility']=='shared' and r['status'] in ('official','done','postponed','cancelled')]
    if fmt not in ('xlsx','docx'):raise HTTPException(422,'Chọn Word hoặc Excel')
    stream,mime=export_calendar(data,start,end,fmt,STATUS_LABEL,scope)
    return StreamingResponse(stream,media_type=mime,headers={'Content-Disposition':f'attachment; filename="LICH_CONG_TAC_{start}_{end}.{fmt}"'})
