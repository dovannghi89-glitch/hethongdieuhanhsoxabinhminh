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


PLAN_LABELS={'no_plan':'Chưa có kế hoạch','missing':'Chưa có số liệu','met':'Đạt mục tiêu','exceeded':'Vượt kế hoạch','not_met':'Chưa đạt mục tiêu','unclassified':'Chưa xác định chiều đánh giá','invalid':'Cần kiểm tra số liệu'}

@app.get('/api/v33/plans/export')
def export_plans(request:Request,year:int,week:int=52,agency:str='',fmt:str='xlsx',db=Depends(getdb)):
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    from datetime import timedelta
    if fmt not in ('xlsx','docx'):raise HTTPException(422,'Định dạng không hợp lệ')
    data=plans(request,year,agency,week,db)
    rows=data['rows']
    scope_name=AGENCY_NAME.get(agency) if agency else (data['agencies'][0]['name'] if len(data['agencies'])==1 else 'Toàn xã')
    timestamp=(datetime.now(timezone.utc)+timedelta(hours=7)).strftime('%d/%m/%Y %H:%M')
    title='BẢNG TỔNG HỢP KẾT QUẢ THỰC HIỆN CHỈ TIÊU KẾ HOẠCH NĂM'
    subtitle=f'Năm {year} – đến tuần {week:02d} – {scope_name}'
    note='Chỉ tính số liệu đã duyệt. Kế hoạch hiện hành, không phải bản chốt lịch sử. Ô trống là chưa có dữ liệu hoặc không áp dụng, không phải 0. Chưa đạt mục tiêu năm không đồng nghĩa quá hạn. Số liệu phát sinh là tổng các tuần đã duyệt; thiếu tuần có thể làm kết quả chưa đầy đủ.'
    headers=['STT','Cơ quan','Mã','Chỉ tiêu','ĐVT','Kế hoạch năm','Thực hiện','Tỷ lệ đạt (%)','Còn thiếu/vượt ngưỡng','Đánh giá','Tuần gần nhất','Số tuần đã duyệt']
    def numeric(v):
        if v is None:return None
        try:return float(number(v))
        except (ValueError,TypeError,ArithmeticError):return str(v)
    def values(i,r):
        return [i,AGENCY_NAME.get(r['agency'],r['agency']),r['code'],r['name'],r['unit'],numeric(r['target']),numeric(r['actual']),numeric(r['percent']),numeric(r['remaining']),PLAN_LABELS.get(r['status'],r['status']),r['last_week'],r['approved_weeks']]
    out=BytesIO()
    if fmt=='xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill,Alignment
        from openpyxl.utils import get_column_letter
        wb=Workbook();ws=wb.active;ws.title='KE_HOACH_NAM'
        for line in [title,subtitle,'Trích xuất: '+timestamp,note]:
            ws.append([line]);ws.merge_cells(start_row=ws.max_row,start_column=1,end_row=ws.max_row,end_column=12)
        ws['A1'].font=Font(name='Times New Roman',size=14,bold=True)
        ws['A4'].alignment=Alignment(wrap_text=True);ws.row_dimensions[4].height=44
        ws.append(headers)
        for c in ws[5]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='334155');c.alignment=Alignment(wrap_text=True,vertical='center')
        for i,r in enumerate(rows,1):
            ws.append(values(i,r))
            for c in ws[ws.max_row]:
                if isinstance(c.value,str):c.data_type='s'
                c.alignment=Alignment(vertical='top',wrap_text=True)
        for i,width in enumerate([7,28,17,48,12,16,16,16,20,30,15,16],1):ws.column_dimensions[get_column_letter(i)].width=width
        ws.freeze_panes='F6';ws.auto_filter.ref=f'A5:L{ws.max_row}'
        ws.print_title_rows='1:5';ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.orientation='landscape';ws.page_setup.paperSize=ws.PAPERSIZE_A4;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0
        wb.save(out);media='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        from docx import Document
        from docx.shared import Cm,Pt
        from docx.enum.section import WD_ORIENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        d=Document();sec=d.sections[0];sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Cm(29.7);sec.page_height=Cm(21);sec.left_margin=Cm(1.5);sec.right_margin=Cm(1.5);sec.top_margin=Cm(1.5);sec.bottom_margin=Cm(1.5)
        style=d.styles['Normal'];style.font.name='Times New Roman';style.font.size=Pt(11)
        p=d.add_paragraph('ĐẢNG ỦY XÃ BÌNH MINH');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run(title).bold=True
        p=d.add_paragraph(subtitle);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        d.add_paragraph('Trích xuất: '+timestamp);d.add_paragraph(note)
        t=d.add_table(rows=1,cols=12);t.style='Table Grid'
        for c,h in zip(t.rows[0].cells,headers):c.text=h
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for i,r in enumerate(rows,1):
            cells=t.add_row().cells
            for c,v in zip(cells,values(i,r)):c.text='' if v is None else (format(v,'.12g') if isinstance(v,float) else str(v))
        d.add_paragraph('Tài liệu trích xuất phục vụ tổng hợp; chưa thay thế văn bản báo cáo được ký ban hành.')
        d.save(out);media='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    out.seek(0)
    return StreamingResponse(out,media_type=media,headers={'Content-Disposition':f'attachment; filename="BINH_MINH_KE_HOACH_{year}_T{week:02d}.{fmt}"','Cache-Control':'no-store'})


@app.get('/api/v33/plans/compare')
def compare_plans(request:Request,year:int,week:int=52,agency:str='',compare_year:int=2025,db=Depends(getdb)):
    year_check(compare_year)
    if compare_year==year:raise HTTPException(422,'Chọn hai năm khác nhau')
    current=plans(request,year,agency,week,db)
    previous=plans(request,compare_year,agency,week,db)
    old={r['code']:r for r in previous['rows']}
    rows=[]
    for r in current['rows']:
        p=old.get(r['code'],{})
        delta=rate=None
        try:
            if r['actual'] is not None and p.get('actual') is not None:
                a,b=number(r['actual']),number(p['actual'])
                delta=str(a-b)
                if b>0:rate=str((a-b)*100/b)
        except (ValueError,TypeError,ArithmeticError):pass
        rows.append(dict(code=r['code'],agency=r['agency'],name=r['name'],unit=r['unit'],rule=METRICS[r['code']]['rule'],current=r['actual'],previous=p.get('actual'),current_target=r['target'],previous_target=p.get('target'),delta=delta,rate=rate,current_last_week=r['last_week'],previous_last_week=p.get('last_week'),current_approved_weeks=r['approved_weeks'],previous_approved_weeks=p.get('approved_weeks'),coverage_warning=r['approved_weeks']<week or p.get('approved_weeks',0)<week or r['last_week']!=p.get('last_week')))
    return dict(year=year,compare_year=compare_year,week=week,agencies=current['agencies'],rows=rows,note='So sánh theo mã và quy tắc hiện hành, chỉ dùng báo cáo đã duyệt. Thiếu dữ liệu khác 0. Chênh lệch tỷ lệ % được biểu thị bằng điểm phần trăm ở cột chênh lệch; tỷ lệ biến động là phần trăm tương đối. Kiểm tra độ đầy đủ và kỳ gần nhất trước khi kết luận.')


@app.get('/api/v33/plans/history')
def plan_history(request:Request,year:int,agency:str='',code:str='',limit:int=200,before_id:int=0,db=Depends(getdb)):
    u=auth(request,db);year_check(year)
    if u.role=='viewer':
        if agency and agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
        a=agency
    else:a=scope(u,agency)
    if not 1<=limit<=500 or before_id<0:raise HTTPException(422,'Giới hạn không hợp lệ')
    query=select(PlanRevision33).where(PlanRevision33.year==year)
    if a:query=query.where(PlanRevision33.agency==a)
    if code:
        m=METRICS.get(code)
        if not eligible(code,m):raise HTTPException(422,'Mã chỉ tiêu không hợp lệ')
        if a and m['agency_code']!=a:raise HTTPException(403,'Chỉ tiêu không thuộc phạm vi')
        query=query.where(PlanRevision33.code==code)
    if before_id:query=query.where(PlanRevision33.id<before_id)
    found=db.scalars(query.order_by(PlanRevision33.id.desc()).limit(limit+1)).all()
    rows=[dict(id=r.id,year=r.year,agency=r.agency,code=r.code,name=METRICS.get(r.code,{}).get('name',r.code),actor=r.actor,before=r.before,after=r.after,created=(r.created.replace(tzinfo=timezone.utc) if r.created.tzinfo is None else r.created).isoformat()) for r in found[:limit]]
    return dict(rows=rows,next_before_id=rows[-1]['id'] if len(found)>limit else None)
