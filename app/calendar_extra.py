"""Calendar change notices and bounded PDF attachments, authenticated on every read."""
from datetime import datetime,timezone,timedelta
from io import BytesIO
import json,re
from sqlalchemy import Column,Integer,String,LargeBinary,select
from fastapi import Request,Depends,HTTPException
from fastapi.responses import StreamingResponse
from .main import app,Base,getdb,auth,admin,verify_csrf,add_audit
from .calendar_routes import CalendarEvent,CalendarRevision,can_see,STATUS_LABEL
class CalendarAttachment(Base):
    __tablename__='v31_calendar_attachments'
    id=Column(Integer,primary_key=True)
    event_id=Column(Integer,nullable=False,index=True)
    name=Column(String(180),nullable=False)
    data=Column(LargeBinary,nullable=False)
    created=Column(String(40),nullable=False)
def visible_event(db,u,event_id):
    e=db.get(CalendarEvent,event_id)
    if not e or not can_see(e,u):raise HTTPException(404,'Không tìm thấy lịch')
    return e
@app.get('/api/v3/calendar-notices')
def notices(request:Request,db=Depends(getdb)):
    u=auth(request,db)
    cutoff=(datetime.now(timezone.utc)-timedelta(days=14)).isoformat()
    revisions=db.scalars(select(CalendarRevision).where(CalendarRevision.at>=cutoff).order_by(CalendarRevision.id.desc()).limit(500)).all()
    items=[];seen=set()
    for rev in revisions:
        if rev.event_id in seen:continue
        e=db.get(CalendarEvent,rev.event_id)
        if not e or e.visibility!='shared' or e.status not in ('official','done','postponed','cancelled'):continue
        # Only current permitted fields; never return prior internal revision content.
        seen.add(e.id);old=json.loads(rev.before)
        label='Lịch mới' if not old or old.get('visibility')!='shared' or old.get('status') in ('draft','proposal') else 'Lịch thay đổi'
        if e.status in ('cancelled','postponed'):label=STATUS_LABEL[e.status]+' lịch'
        items.append({'id':rev.id,'event_id':e.id,'label':label,'day':e.day,'start':e.start,'title':e.title,'at':rev.at})
        if len(items)>=30:break
    return {'items':items}
@app.get('/api/v3/calendar/{event_id}/attachments')
def attachments(event_id:int,request:Request,db=Depends(getdb)):
    u=auth(request,db);visible_event(db,u,event_id)
    return [{'id':x.id,'name':x.name,'created':x.created} for x in db.scalars(select(CalendarAttachment).where(CalendarAttachment.event_id==event_id)).all()]
@app.post('/api/v3/calendar/{event_id}/attachments')
async def attach(event_id:int,request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);visible_event(db,u,event_id)
    if int(request.headers.get('content-length','0') or 0)>5*1024*1024+65536:raise HTTPException(413,'Tệp tối đa 5 MB')
    form=await request.form(max_files=1,max_fields=2)
    file=form.get('file')
    if not file or not hasattr(file,'read'):raise HTTPException(422,'Chọn tệp PDF')
    raw=await file.read(5*1024*1024+1)
    if len(raw)>5*1024*1024:raise HTTPException(413,'Tệp tối đa 5 MB')
    if not raw.startswith(b'%PDF-') or not str(file.filename).lower().endswith('.pdf'):raise HTTPException(422,'Chỉ nhận tệp PDF')
    if len(db.scalars(select(CalendarAttachment.id).where(CalendarAttachment.event_id==event_id)).all())>=5:raise HTTPException(422,'Tối đa 5 tệp mỗi lịch')
    name=re.sub(r'[^\w. -]','_',str(file.filename))[:180]
    obj=CalendarAttachment(event_id=event_id,name=name,data=raw,created=datetime.now(timezone.utc).isoformat());db.add(obj);add_audit(db,u.username,'Đính kèm lịch công tác',str(event_id));db.commit()
    return {'id':obj.id,'name':obj.name}
@app.get('/api/v3/calendar/{event_id}/attachments/{attachment_id}')
def download(event_id:int,attachment_id:int,request:Request,db=Depends(getdb)):
    u=auth(request,db);visible_event(db,u,event_id)
    x=db.get(CalendarAttachment,attachment_id)
    if not x or x.event_id!=event_id:raise HTTPException(404,'Không tìm thấy tệp')
    from urllib.parse import quote
    return StreamingResponse(BytesIO(x.data),media_type='application/octet-stream',headers={'Content-Disposition':"attachment; filename=calendar.pdf; filename*=UTF-8''"+quote(x.name,safe=''),'Cache-Control':'private, no-store'})
@app.delete('/api/v3/calendar/{event_id}/attachments/{attachment_id}')
def remove(event_id:int,attachment_id:int,request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);visible_event(db,u,event_id)
    x=db.get(CalendarAttachment,attachment_id)
    if not x or x.event_id!=event_id:raise HTTPException(404,'Không tìm thấy tệp')
    db.delete(x);add_audit(db,u.username,'Gỡ tài liệu lịch công tác',str(event_id));db.commit();return {'ok':True}
