"""Deadline reminders; independent from formal V3.2 task register."""
from datetime import date, datetime, timedelta, timezone
import json
from sqlalchemy import Column, Integer, String, Text, select
from fastapi import Request, Depends, HTTPException
from fastapi.responses import FileResponse
from .main import app, Base, ROOT, auth, getdb, verify_csrf, add_audit
from .core import AGENCY_NAME

WRITERS={'VPDU','BXDD','UBKT'}
TZ=timezone(timedelta(hours=7))
def today():return datetime.now(TZ).date()

class Reminder33(Base):
    __tablename__='v33_reminders'
    id=Column(Integer,primary_key=True)
    origin=Column(String(30),nullable=False,index=True)
    agency=Column(String(30),nullable=False,index=True)
    source=Column(String(160),nullable=False)
    title=Column(String(1000),nullable=False)
    due=Column(String(10),nullable=False)
    note=Column(Text,nullable=False,default='')
    completed=Column(String(10),nullable=True)
    version=Column(Integer,nullable=False,default=1)
    actor=Column(String(100),nullable=False)
    updated=Column(String(40),nullable=False)

class ReminderRevision33(Base):
    __tablename__='v33_reminder_history'
    id=Column(Integer,primary_key=True)
    reminder_id=Column(Integer,nullable=False,index=True)
    actor=Column(String(100),nullable=False)
    at=Column(String(40),nullable=False)
    before=Column(Text,nullable=False)
    after=Column(Text,nullable=False)

def can_write(u):
    return u.role=='admin' or (u.role=='editor' and u.agency in WRITERS)

def can_edit(u,r):
    return u.role=='admin' or (can_write(u) and u.agency==r.origin)

def visible(u,r):
    return u.role in ('admin','viewer') or (u.role=='editor' and u.agency in (r.origin,r.agency))

def serialize(r):
    return {k:getattr(r,k) for k in ('id','origin','agency','source','title','due','note','completed','version','actor','updated')}

def decorate(r,u,day):
    p=serialize(r);days=(date.fromisoformat(r.due)-day).days
    p.update(days=days,status='done' if r.completed else 'overdue' if days<0 else 'today' if days==0 else 'soon' if days<=3 else 'open',
             agency_name=AGENCY_NAME.get(r.agency,r.agency),origin_name=AGENCY_NAME.get(r.origin,r.origin),editable=can_edit(u,r))
    return p

def field(body,key,limit,required=False):
    val=body.get(key,'')
    if not isinstance(val,str) or len(val)>limit or (required and not val.strip()):
        raise HTTPException(422,'Thông tin không hợp lệ: '+key)
    return val.strip()

@app.get('/nhac-viec')
def page(request:Request,db=Depends(getdb)):
    auth(request,db);return FileResponse(ROOT/'static/reminders33.html')

@app.get('/api/v33/reminders')
def listing(request:Request,db=Depends(getdb)):
    u=auth(request,db);day=today()
    q=select(Reminder33)
    if u.role=='editor':q=q.where((Reminder33.origin==u.agency)|(Reminder33.agency==u.agency))
    rows=[decorate(r,u,day) for r in db.scalars(q).all() if visible(u,r)]
    rows.sort(key=lambda r:(r['status']=='done',r['due'],r['id']))
    counts={s:sum(r['status']==s for r in rows) for s in ('overdue','today','soon','open','done')}
    counts['active']=len(rows)-counts['done']
    return dict(rows=rows,counts=counts,today=day.isoformat(),can_write=can_write(u),
        agencies=[dict(code=k,name=v) for k,v in AGENCY_NAME.items()] if can_write(u) else [])

@app.post('/api/v33/reminders')
async def save(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db)
    if not can_write(u):raise HTTPException(403,'Chỉ ba cơ quan được giao và quản trị được nhập')
    b=await request.json()
    if not isinstance(b,dict):raise HTTPException(422,'Dữ liệu không hợp lệ')
    rid=b.get('id');action=b.get('action','save')
    if action not in ('save','done','reopen'):raise HTTPException(422,'Thao tác không hợp lệ')
    now=datetime.now(TZ).isoformat()
    if rid is None:
        if action!='save':raise HTTPException(422,'Chưa có việc')
        r=Reminder33(origin=u.agency if u.role=='editor' else 'VPDU',version=0)
        before=None;db.add(r)
    else:
        if type(rid)!=int:raise HTTPException(422,'Mã việc không hợp lệ')
        r=db.scalar(select(Reminder33).where(Reminder33.id==rid).with_for_update())
        if not r or not can_edit(u,r):raise HTTPException(403,'Không có quyền sửa việc này')
        if type(b.get('version'))!=int or b['version']!=r.version:raise HTTPException(409,'Dữ liệu đã thay đổi, tải lại')
        before=serialize(r)
    if action=='save':
        if r.completed:raise HTTPException(409,'Mở lại việc trước khi sửa')
        r.source=field(b,'source',160);r.title=field(b,'title',1000,True)
        r.agency=field(b,'agency',30,True)
        if r.agency not in AGENCY_NAME:raise HTTPException(422,'Cơ quan không hợp lệ')
        due=field(b,'due',10,True)
        try:
            if date.fromisoformat(due).isoformat()!=due:raise ValueError()
        except ValueError:raise HTTPException(422,'Thời hạn không hợp lệ')
        r.due=due;r.note=field(b,'note',2000)
    elif action=='done':
        if r.completed:raise HTTPException(409,'Việc đã hoàn thành')
        r.completed=today().isoformat()
    else:
        if not r.completed:raise HTTPException(409,'Việc chưa hoàn thành')
        r.completed=None
    r.version+=1;r.actor=u.username;r.updated=now
    db.flush()
    after=serialize(r)
    db.add(ReminderRevision33(reminder_id=r.id,actor=u.username,at=now,
        before=json.dumps(before,ensure_ascii=False),after=json.dumps(after,ensure_ascii=False)))
    add_audit(db,u.username,'Nhắc việc '+action,str(r.id));db.commit()
    return dict(ok=True,row=decorate(r,u,today()))

@app.get('/api/v33/reminders/export')
def export_reminders(request:Request,db=Depends(getdb)):
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    data=listing(request,db)
    wb=Workbook();ws=wb.active;ws.title='NHAC_VIEC'
    ws.append(['Mã việc','Số ký hiệu văn bản','Nội dung cần thực hiện','Cơ quan giao','Cơ quan thực hiện','Thời hạn','Ngày hoàn thành','Trạng thái','Số ngày còn lại','Ghi chú'])
    labels={'done':'Đã hoàn thành','overdue':'Quá hạn','today':'Hôm nay','soon':'Sắp đến hạn','open':'Trong hạn'}
    for r in data['rows']:
        ws.append([r['id'],r['source'],r['title'],r['origin_name'],r['agency_name'],r['due'],r['completed'] or '',labels[r['status']],None if r['completed'] else r['days'],r['note']])
        for c in ws[ws.max_row]:
            if isinstance(c.value,str):c.data_type='s'
    for c in ws[1]:
        c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='991B1B')
    for col,width in zip('ABCDEFGHIJ',(12,24,65,32,36,16,18,22,18,45)):
        ws.column_dimensions[col].width=width
    for row in ws.iter_rows():
        for c in row:c.alignment=Alignment(vertical='top',wrap_text=True)
    ws.freeze_panes='D2';ws.auto_filter.ref=ws.dimensions
    summary=wb.create_sheet('TONG_HOP')
    summary.append(['Ngày thống kê',data['today']])
    for k,name in [('active','Đang xử lý'),('overdue','Quá hạn'),('today','Hôm nay'),('soon','Sắp đến hạn'),('open','Trong hạn'),('done','Đã hoàn thành')]:
        summary.append([name,data['counts'][k]])
    summary.column_dimensions['A'].width=28;summary.column_dimensions['B'].width=20
    out=BytesIO();wb.save(out);out.seek(0)
    return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="BINH_MINH_NHAC_VIEC_'+data['today']+'.xlsx"','Cache-Control':'no-store'})
