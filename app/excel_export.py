"""Scoped XLSX reporting. Export only; never modifies entries or reports."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .core import AGENCY_NAME, METRICS, DERIVED_CODES, YEARS, reporting_bounds, metric_group, build_period_shot

STATUS={'approved':'Đã duyệt','submitted':'Đã gửi – chờ duyệt','draft':'Bản nháp','rejected':'Trả lại','missing':'Chưa có báo cáo'}
PERIODS=[('month',i) for i in range(1,13)]+[('quarter',i) for i in range(1,5)]+[('half',1),('nine',1),('year',1)]
FORMATS={'agency':'Tổng hợp theo cơ quan','weekly':'Chi tiết 52 tuần','whole':'Tổng hợp toàn xã','sheets':'Mỗi cơ quan một sheet'}
def scope(role,own,agency,status):
    if status not in ('approved','submitted','all'):raise ValueError('Trạng thái không hợp lệ')
    if role=='admin':
        choices=list(AGENCY_NAME)
    elif role=='editor' and own in AGENCY_NAME:
        choices=[own]
    elif role=='viewer':
        choices=list(AGENCY_NAME)
        if status!='approved':raise PermissionError('Tài khoản chỉ xem chỉ được xuất số liệu đã duyệt')
    else:raise PermissionError('Tài khoản không được xuất')
    if agency=='all':return choices
    if agency not in choices:raise PermissionError('Không có quyền xuất cơ quan này')
    return [agency]

def number(value):
    if value is None or value=='':return None
    try:
        n=Decimal(str(value))
        return n if n.is_finite() else None
    except (InvalidOperation, ValueError):return None

def cell_value(value,rule):
    if value is None or value=='':return None
    if rule=='TRẠNG THÁI':return str(value)
    n=number(value)
    return n if n is not None else str(value)

def period_value(series,rule,start,end,has_report):
    if not has_report:return None
    eligible=[(w,v) for w,v in sorted(series.items()) if w<=end and v not in (None,'')]
    if rule=='PHÁT SINH':
        vals=[number(v) for w,v in eligible if w>=start]
        return sum(vals) if vals and all(v is not None for v in vals) else None
    return cell_value(eligible[-1][1],rule) if eligible else None

def put(ws, values):
    ws.append(values)
    # Force literal text, including strings starting with =, +, - or @.
    for c in ws[ws.max_row]:
        if isinstance(c.value,str):c.data_type='s'

def decorate(ws,widths,freeze='F2'):
    ws.freeze_panes=freeze
    ws.auto_filter.ref=ws.dimensions
    for c in ws[1]:
        c.font=Font(bold=True,color='FFFFFF')
        c.fill=PatternFill('solid',fgColor='173651')
        c.alignment=Alignment(wrap_text=True,vertical='center')
    ws.row_dimensions[1].height=32
    for i,w in enumerate(widths,1):ws.column_dimensions[get_column_letter(i)].width=w
    for i in range(len(widths)+1,ws.max_column+1):ws.column_dimensions[get_column_letter(i)].width=16
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.data_type=='n':c.number_format='#,##0.########'
    ws.sheet_view.showGridLines=False

def make_workbook(year,period,index,agencies,status,layout,entries,reports):
    if year not in YEARS or layout not in FORMATS:raise ValueError('Năm hoặc loại biểu không hợp lệ')
    start,end,label=reporting_bounds(period,index)
    allowed={(r.agency,r.week):r.status for r in reports if r.agency in agencies and r.year==year and (status=='all' or r.status==status)}
    series=defaultdict(dict)
    detail=[]
    for e in entries:
        if e.year!=year or e.agency not in agencies or e.week>end:continue
        st=allowed.get((e.agency,e.week))
        if st is None and not (status=='all' and not any(r.agency==e.agency and r.week==e.week for r in reports)):continue
        m=METRICS.get(e.code,{})
        series[(e.agency,e.code)][e.week]=e.value
        if start<=e.week<=end:
            detail.append([e.year,e.week,e.agency,AGENCY_NAME[e.agency],e.code,m.get('name','Mã lịch sử'),m.get('unit',''),cell_value(e.value,m.get('rule')),e.note,STATUS.get(st or 'missing',st)])
    wb=Workbook();info=wb.active;info.title='HUONG_DAN'
    for row in [('HỆ THỐNG ĐIỀU HÀNH SỐ ĐẢNG ỦY XÃ BÌNH MINH','Xuất Excel V3'),
                ('Năm',year),('Kỳ',label),('Tuần từ – đến',f'{start} – {end}'),('Phạm vi',', '.join(agencies)),
                ('Trạng thái',STATUS.get(status,'Tất cả số liệu')),('Loại biểu',FORMATS[layout]),
                ('Thời điểm xuất UTC',datetime.now(timezone.utc).isoformat()),
                ('Quy tắc','PHÁT SINH: cộng các tuần trong kỳ; THỜI ĐIỂM/TRẠNG THÁI: giá trị gần nhất đến cuối kỳ, nếu cơ quan có báo cáo trong kỳ.'),
                ('Ô trống','Chưa báo cáo hoặc chưa đủ dữ liệu; 0 là giá trị đã nhập. Không nội suy.'),
                ('Lưu ý','Bản xuất phân tích, không dùng để nạp lại trực tiếp. Cột tuần chỉ chứa giá trị nhập trong kỳ; không tự điền các tuần ngoài kỳ.'),
                ('Chỉ tiêu','Giữ nguyên mã danh mục; mã lịch sử có dữ liệu được giữ ở CHI_TIET. Không cộng các chỉ tiêu khác mã.')]:put(info,row)
    decorate(info,[32,112],'B2')
    for row in info.iter_rows(min_row=2):row[1].alignment=Alignment(wrap_text=True,vertical='top');info.row_dimensions[row[0].row].height=32
    weeks=list(range(start,end+1))
    cols=[]
    for p,i in PERIODS:
        a,b,t=reporting_bounds(p,i)
        if start<=a and b<=end:cols.append((a,b,t))
    def has(a,s,t):return any(k==a and s<=w<=t for k,w in allowed) or any(k==a and any(s<=w<=t for w in rec) for (k,_),rec in series.items())
    def matrix(ws,aa,with_weeks):
        put(ws,['Mã cơ quan','Cơ quan','Mã chỉ tiêu','Nhóm','Tên chỉ tiêu','ĐVT','Cách tính','Giá trị kỳ']+([f'Tuần {w:02d}' for w in weeks] if with_weeks else [])+[t for _,_,t in cols])
        for a in aa:
            for code,m in METRICS.items():
                if m['agency_code']!=a or code in DERIVED_CODES:continue
                rec=series.get((a,code),{})
                rule=m['rule']
                row=[a,AGENCY_NAME[a],code,metric_group(m),m['name'],m.get('unit',''),rule,period_value(rec,rule,start,end,has(a,start,end))]
                if with_weeks:row.extend(cell_value(rec.get(w),rule) for w in weeks)
                row.extend(period_value(rec,rule,s,t,has(a,s,t)) for s,t,_ in cols)
                put(ws,row)
        decorate(ws,[20,32,28,25,58,16,20,18],'I2')
    if layout=='sheets':
        for a in agencies:matrix(wb.create_sheet(a[:31]),[a],True)
    else:
        matrix(wb.create_sheet('TONG_HOP_CO_QUAN' if layout!='weekly' else 'CHI_TIET_TUAN'),agencies,layout in ('weekly','agency'))
    if layout=='whole' and set(agencies)==set(AGENCY_NAME) and status=='approved':
        # Dashboard-derived values use the existing reporting engine.
        records=[(year,w,c,v) for (a,c),rec in series.items() if METRICS.get(c,{}).get('agency_code')==a for w,v in rec.items()]
        subs=[{'year':year,'week':w,'status':'approved'} for a,w in allowed]
        snap=build_period_shot(records,subs,year,period,index)
        ws=wb.create_sheet('TONG_HOP_DASHBOARD');put(ws,['Mã chỉ tiêu','Tên chỉ tiêu','ĐVT','Giá trị kỳ'])
        if snap['available']:
            for c,v in snap['shot']['values'].items():
                m=METRICS[c];put(ws,[c,m['name'],m.get('unit',''),cell_value(v['actual'],m['rule'])])
        decorate(ws,[26,65,18,24],'D2')
    ws=wb.create_sheet('CHI_TIET');put(ws,['Năm','Tuần','Mã cơ quan','Cơ quan','Mã chỉ tiêu','Tên chỉ tiêu','ĐVT','Giá trị','Ghi chú','Trạng thái'])
    for row in sorted(detail,key=lambda x:(x[2],x[1],x[4])):put(ws,row)
    decorate(ws,[12,10,22,32,28,56,15,24,48,28],'F2')
    ws=wb.create_sheet('TRANG_THAI');put(ws,['Mã cơ quan','Cơ quan','Năm','Tuần','Trạng thái'])
    for a in agencies:
        for w in weeks:put(ws,[a,AGENCY_NAME[a],year,w,STATUS.get(allowed.get((a,w),'missing'),'Khác') if (a,w) in allowed or status=='all' else 'Không thuộc bộ lọc / chưa báo cáo'])
    decorate(ws,[24,42,12,12,42],'E2')
    out=BytesIO();wb.save(out);out.seek(0);return out
