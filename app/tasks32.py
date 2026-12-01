"""V3.2 task register: independent additive tables, authoritative server dates."""
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
import json, re, hashlib, zipfile
from sqlalchemy import Column, String, Text, Integer, select
from fastapi import Request, Depends, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from openpyxl import load_workbook, Workbook
from docx import Document
from .main import app, Base, ROOT, getdb, auth, admin, verify_csrf, add_audit

AGENCIES={'VPDU':'Văn phòng Đảng ủy','BXDD':'Ban Xây dựng Đảng','UBKT':'Ủy ban Kiểm tra Đảng ủy','UBND':'Ủy ban nhân dân xã','MTTQ':'Ủy ban Mặt trận Tổ quốc Việt Nam xã'}
HEAD=['Mã nhiệm vụ','Số, ký hiệu VB cấp trên','Ngày văn bản','Nội dung nhiệm vụ','Cơ quan chủ trì','Căn cứ giao nhiệm vụ','Ngày giao','Hạn ban đầu','Hạn được gia hạn','Tiến độ','Ngày hoàn thành','Kết quả / lý do gia hạn']
KEYS=['code','source','source_date','title','agency','basis','assigned','due','extended','progress','completed','note']
TZ=timezone(timedelta(hours=7))
def today():return datetime.now(TZ).date().isoformat()
class Task32(Base):
    __tablename__='v32_task_register'
    code=Column(String(80),primary_key=True)
    payload=Column(Text,nullable=False)
class TaskRevision32(Base):
    __tablename__='v32_task_revision'
    id=Column(Integer,primary_key=True)
    code=Column(String(80),index=True,nullable=False)
    actor=Column(String(70),nullable=False)
    at=Column(String(40),nullable=False)
    before=Column(Text,nullable=False)
    after=Column(Text,nullable=False)
class TaskSnapshot32(Base):
    __tablename__='v32_task_snapshot'
    cutoff=Column(String(10),primary_key=True)
    payload=Column(Text,nullable=False)
    actor=Column(String(70),nullable=False)
def dateval(v):
    if v is None or v=='':return ''
    if isinstance(v,datetime):return v.date().isoformat()
    if isinstance(v,date):return v.isoformat()
    for fmt in ('%Y-%m-%d','%d/%m/%Y'):
        try:return datetime.strptime(str(v).strip(),fmt).date().isoformat()
        except ValueError:pass
    raise ValueError('Ngày không hợp lệ')
def status(p,asof):
    due=p['extended'] or p['due']; done=p['completed']
    if p['progress'] in ('Hủy','Tạm dừng'):return p['progress']
    if done and done<=asof:return 'Hoàn thành trước hạn' if done<due else 'Hoàn thành đúng hạn' if done==due else 'Hoàn thành trễ hạn'
    d=(date.fromisoformat(due)-date.fromisoformat(asof)).days
    return 'Quá hạn' if d<0 else 'Đến hạn' if d==0 else 'Sắp đến hạn' if d<=3 else 'Trong hạn'
def parse(raw,asof):
    try:
        with zipfile.ZipFile(BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>40*1024*1024:raise ValueError('File quá lớn sau giải nén')
        wb=load_workbook(BytesIO(raw),read_only=True,data_only=False)
        ws=wb['NHIEM_VU']
        if (ws.max_row or 0)>5004 or (ws.max_column or 0)>100:raise ValueError('Vượt giới hạn 5000 nhiệm vụ')
        if ws.max_row is None or ws.max_column is None:ws.reset_dimensions()
        if [c.value for c in next(ws.iter_rows(min_row=4,max_row=4,max_col=12))]!=HEAD:raise ValueError('Sai mẫu Excel')
        result={}
        aliases={v.casefold():k for k,v in AGENCIES.items()}
        aliases.update({'ủy ban mttq việt nam xã':'MTTQ','ubnd xã':'UBND','ủy ban kiểm tra đảng ủy xã':'UBKT','ủy ban kiểm tra':'UBKT'})
        for i,row in enumerate(ws.iter_rows(min_row=5,max_col=12),5):
            if i>5004:raise ValueError('Vượt giới hạn 5000 nhiệm vụ')
            vals=[c.value for c in row]
            if all(v is None or v=='' for v in vals):continue
            try:
                if any(c.data_type=='f' for c in row):raise ValueError('Không dùng công thức trong cột A–L')
                p={k:str(v).strip() if v is not None else '' for k,v in zip(KEYS,vals)}
                for k in ('source_date','assigned','due','extended','completed'):p[k]=dateval(vals[KEYS.index(k)])
                p['agency']=aliases.get(p['agency'].casefold(),p['agency'].upper())
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',p['code']):raise ValueError('Mã nhiệm vụ không hợp lệ')
                p['code']=p['code'].upper()
                if p['code'] in result:raise ValueError('Trùng mã nhiệm vụ')
                if not p['title'] or p['agency'] not in AGENCIES or not p['assigned'] or not p['due']:raise ValueError('Thiếu nội dung, cơ quan, ngày giao hoặc hạn')
                if any(len(v)>4000 for v in p.values()):raise ValueError('Nội dung quá dài')
                if p['assigned']>asof or p['due']<p['assigned']:raise ValueError('Ngày giao hoặc hạn không hợp lệ')
                if p['extended'] and (p['extended']<p['due'] or not p['note']):raise ValueError('Gia hạn cần lý do và không nhỏ hơn hạn ban đầu')
                if p['completed'] and not p['assigned']<=p['completed']<=asof:raise ValueError('Ngày hoàn thành không hợp lệ')
                if p['progress'] not in ('','Chưa thực hiện','Đang thực hiện','Hoàn thành','Đã hoàn thành','Tạm dừng','Hủy'):raise ValueError('Sai tiến độ')
                if p['progress'] in ('Hoàn thành','Đã hoàn thành') and not p['completed']:raise ValueError('Thiếu ngày hoàn thành')
                if p['completed'] and p['progress'] in ('Hủy','Tạm dừng'):raise ValueError('Mâu thuẫn tiến độ và ngày hoàn thành')
                if p['completed']:p['progress']='Hoàn thành'
                result[p['code']]=p
            except ValueError as ex:raise ValueError(f'Dòng {i}: {ex}')
        wb.close()
        return result
    except Exception as ex:raise HTTPException(422,str(ex) if isinstance(ex,ValueError) else 'Không đọc được mẫu Excel')
def current_rows(db):return {r.code:json.loads(r.payload) for r in db.scalars(select(Task32)).all()}
def digest(raw,old):return hashlib.sha256(raw+json.dumps(old,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def check_changes(new,old):
    for k,p in new.items():
        if k in old:
            o=old[k]
            if p['assigned']!=o['assigned'] or p['due']!=o['due']:raise HTTPException(422,f'{k}: không sửa ngày giao hoặc hạn ban đầu')
            if p['extended']!=o['extended'] and not p['note']:raise HTTPException(422,f'{k}: cần lý do thay đổi gia hạn')
            if o['completed'] and not p['completed']:raise HTTPException(422,f'{k}: không xóa ngày hoàn thành')
def scoped(rows,u):
    return [p for p in rows if u.role in ('admin','viewer') or p['agency']==u.agency]
def report(rows,start,end):
    rows=[{**p,'status':status(p,end),'agency_name':AGENCIES[p['agency']]} for p in rows if p['assigned']<=end]
    summary=[]
    for code,name in AGENCIES.items():
        rr=[p for p in rows if p['agency']==code]
        if not rr:continue
        counts={s:sum(p['status']==s for p in rr) for s in ('Trong hạn','Sắp đến hạn','Đến hạn','Quá hạn','Hoàn thành trước hạn','Hoàn thành đúng hạn','Hoàn thành trễ hạn','Hủy','Tạm dừng')}
        summary.append(dict(on_time_rate=round(100*(counts['Hoàn thành trước hạn']+counts['Hoàn thành đúng hạn'])/sum(counts[k] for k in ('Hoàn thành trước hạn','Hoàn thành đúng hạn','Hoàn thành trễ hạn')),2) if any(counts[k] for k in ('Hoàn thành trước hạn','Hoàn thành đúng hạn','Hoàn thành trễ hạn')) else None,agency=name,total=len(rr),carry=sum(p['assigned']<start and (not p['completed'] or p['completed']>=start) and p['progress'] not in ('Hủy','Tạm dừng') for p in rr),new=sum(start<=p['assigned']<=end for p in rr),finished_period=sum(bool(p['completed']) and start<=p['completed']<=end for p in rr),**counts))
    return {'rows':rows,'summary':summary,'start':start,'end':end}
@app.get('/theo-doi-nhiem-vu')
def page(request:Request,db=Depends(getdb)):
    auth(request,db);return FileResponse(ROOT/'static/tasks32.html')
@app.post('/api/v32/tasks/import')
async def upload(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db)
    form=await request.form();f=form.get('file')
    if not f or not getattr(f,'filename','').lower().endswith('.xlsx'):raise HTTPException(422,'Chọn file Excel')
    raw=await f.read(5*1024*1024+1)
    if len(raw)>5*1024*1024:raise HTTPException(422,'File tối đa 5 MB')
    new=parse(raw,today())
    if form.get('action')=='commit':
        # Serialize imports and snapshots in PostgreSQL; SQLite only for local tests.
        if db.bind.dialect.name=='postgresql':
            from sqlalchemy import text
            db.execute(text('SELECT pg_advisory_xact_lock(32012026)'))
    old=current_rows(db);check_changes(new,old);token=digest(raw,old)
    result={'new':sum(k not in old for k in new),'updated':sum(k in old and p!=old[k] for k,p in new.items()),'unchanged':sum(old.get(k)==p for k,p in new.items()),'retained':len(old.keys()-new.keys()),'token':token}
    if form.get('action')=='preview':return result
    if form.get('action')!='commit' or form.get('token')!=token:raise HTTPException(409,'Kiểm tra lại file trước khi cập nhật')
    for k,p in new.items():
        if old.get(k)==p:continue
        payload=json.dumps(p,ensure_ascii=False)
        db.merge(Task32(code=k,payload=payload))
        db.add(TaskRevision32(code=k,actor=u.username,at=datetime.now(TZ).isoformat(),before=json.dumps(old.get(k),ensure_ascii=False),after=payload))
    add_audit(db,u.username,'Nạp nhiệm vụ V3.2',str(result['new'])+' mới; '+str(result['updated'])+' cập nhật')
    db.commit();return result
def dates(start,end):
    try:a=date.fromisoformat(start);b=date.fromisoformat(end)
    except ValueError:raise HTTPException(422,'Ngày không hợp lệ')
    if a>b or end>today():raise HTTPException(422,'Kỳ báo cáo không hợp lệ')
@app.get('/api/v32/tasks')
def listing(request:Request,start:str,end:str,snapshot:bool=False,db=Depends(getdb)):
    u=auth(request,db);dates(start,end)
    snap=db.get(TaskSnapshot32,end) if snapshot else None
    if snapshot and not snap:raise HTTPException(404,'Chưa chốt kỳ này')
    rows=json.loads(snap.payload) if snap else list(current_rows(db).values())
    return {**report(scoped(rows,u),start,end),'snapshot':bool(snap),'today':today(),'role':u.role}
@app.get('/api/v32/tasks/history')
def history(request:Request,code:str,db=Depends(getdb)):
    # Audit history may include former agency assignments; restrict it to administrators.
    admin(request,db)
    code=code.strip().upper()
    if not db.get(Task32,code):raise HTTPException(404,'Không tìm thấy nhiệm vụ')
    rows=db.scalars(select(TaskRevision32).where(TaskRevision32.code==code).order_by(TaskRevision32.id.desc()).limit(200)).all()
    return {'code':code,'revisions':[{'at':r.at,'actor':r.actor,'before':json.loads(r.before),'after':json.loads(r.after)} for r in rows],'limit':200}
@app.post('/api/v32/tasks/snapshot')
async def snapshot(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json();end=str(p.get('end',''))
    dates(end,end)
    if end!=today():raise HTTPException(422,'Chỉ chốt tại ngày hiện tại, không lập hồi tố')
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy import text
        db.execute(text('SELECT pg_advisory_xact_lock(32012026)'))
    if db.get(TaskSnapshot32,end):raise HTTPException(409,'Đã chốt, không ghi đè')
    db.add(TaskSnapshot32(cutoff=end,payload=json.dumps(list(current_rows(db).values()),ensure_ascii=False),actor=u.username));db.commit()
    return {'ok':True}
@app.get('/api/v32/tasks/export')
def export(request:Request,start:str,end:str,fmt:str='xlsx',snapshot:bool=False,db=Depends(getdb)):
    data=listing(request,start,end,snapshot,db);out=BytesIO()
    heads=['Mã','Cơ quan','Nội dung','Ngày giao','Hạn ban đầu','Hạn gia hạn','Ngày hoàn thành','Tiến độ','Tình trạng','Kết quả']
    rr=[[p[k] for k in ('code','agency_name','title','assigned','due','extended','completed','progress','status','note')] for p in data['rows']]
    if fmt=='xlsx':
        w=Workbook();s=w.active;s.title='NHIEM_VU';s.append(heads)
        for r in rr:
            s.append(r)
            for c in s[s.max_row]:c.data_type='s'
        s.freeze_panes='D2';s.auto_filter.ref=s.dimensions
        from openpyxl.styles import Font, PatternFill, Alignment
        for c in s[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='991E2B')
        for col,width in zip('ABCDEFGHIJ',(20,32,65,16,16,16,16,24,28,50)):s.column_dimensions[col].width=width
        for row in s.iter_rows():
            for c in row:c.alignment=Alignment(vertical='top',wrap_text=True)
        t=w.create_sheet('TONG_HOP');fields=['agency','carry','new','total','finished_period','Hoàn thành trước hạn','Hoàn thành đúng hạn','Hoàn thành trễ hạn','Trong hạn','Sắp đến hạn','Đến hạn','Quá hạn','Hủy','Tạm dừng','on_time_rate'];t.append(['Cơ quan','Chuyển tiếp','Giao mới','Lũy kế giao','Hoàn thành trong kỳ']+fields[5:-1]+['Tỷ lệ hoàn thành đúng thời hạn (%)'])
        for p in data['summary']:t.append([p[k] for k in fields])
        t.freeze_panes='B2';t.column_dimensions['A'].width=40
        for c in t[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='991E2B')
        w.save(out);mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    elif fmt=='docx':
        d=Document();d.add_heading('BÁO CÁO THEO DÕI NHIỆM VỤ',0);d.add_paragraph(start+' – '+end+(' (Đã chốt)' if data['snapshot'] else ' (Tính từ dữ liệu hiện tại)'))
        for s in data['summary']:d.add_paragraph(s['agency']+': '+str(s['total'])+' nhiệm vụ; '+str(s['Quá hạn'])+' quá hạn; '+str(s['Hoàn thành trước hạn'])+' hoàn thành trước hạn; '+str(s['Hoàn thành đúng hạn'])+' đúng hạn; '+str(s['Hoàn thành trễ hạn'])+' trễ hạn.')
        for r in rr:d.add_paragraph(' | '.join(r))
        d.save(out);mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    else:raise HTTPException(422,'Chọn Word hoặc Excel')
    out.seek(0);return StreamingResponse(out,media_type=mime,headers={'Content-Disposition':f'attachment; filename="NHIEM_VU_{end}.{fmt}"','Cache-Control':'private, no-store'})
