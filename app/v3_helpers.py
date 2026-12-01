import re
from fastapi import HTTPException
from .core import METRICS, DERIVED_CODES, YEARS

def col(n):
    out=''
    while n:n,r=divmod(n-1,26);out=chr(65+r)+out
    return out

def aggregate_rows(cells):
    try:year=int(cells.get('B2',''))
    except ValueError:raise HTTPException(422,'Năm tại B2 không hợp lệ')
    if year not in YEARS:raise HTTPException(422,'Năm ngoài giai đoạn')
    for w in range(1,53):
        if cells.get(f'{col(w+7)}4')!=f'T{w:02d}':raise HTTPException(422,'Sai cột tuần')
    seen=set();out=[]
    for addr,code in cells.items():
        if not re.fullmatch(r'B\d+',addr) or int(addr[1:])<5:continue
        r=int(addr[1:]);agency=cells.get(f'A{r}');m=METRICS.get(code)
        if not m or code in DERIVED_CODES or m['agency_code']!=agency or code in seen:raise HTTPException(422,f'Mã không hợp lệ/trùng: {code}')
        seen.add(code)
        for w in range(1,53):
            a=f'{col(w+7)}{r}'
            if a in cells.get('__FORMULAS__',[]):raise HTTPException(422,f'Không nhận công thức tại {a}')
            if a in cells:out.append((agency,w,code,cells[a]))
    return year,out

AGG_PLAN='Chỉ tiêu kế hoạch năm'
AGG_MODE='V33_LUY_KE'
def aggregate_plan_column(cells):
    headers=[a[:-1] for a,v in cells.items() if re.fullmatch(r'[A-Z]+4',a) and v==AGG_PLAN]
    if len(headers)>1:raise HTTPException(422,'Trùng cột kế hoạch năm')
    if headers and headers[0] in [col(n) for n in range(1,60)]:
        raise HTTPException(422,'Cột kế hoạch phải sau 52 tuần')
    return headers[0] if headers else None

def aggregate_mode(cells):
    markers=[a[:-1] for a,v in cells.items() if re.fullmatch(r'[A-Z]+4',a) and v=='Chế độ nhập tuần']
    if not markers:return False
    if len(markers)!=1 or cells.get(markers[0]+'3')!=AGG_MODE:
        raise HTTPException(422,'Sai dấu nhận diện biểu V3.3')
    return True

def aggregate_targets(cells):
    column=aggregate_plan_column(cells)
    if not column:return []
    out=[]
    for a,code in cells.items():
        if not re.fullmatch(r'B[0-9]+',a) or int(a[1:])<5:continue
        address=column+a[1:]
        if address in cells.get('__FORMULAS__',[]):raise HTTPException(422,'Không nhận công thức kế hoạch')
        if address in cells:out.append((code,cells[address]))
    return out

def make_aggregate_workbook(path,year,targets,entries,eligible):
    from io import BytesIO
    from decimal import Decimal
    from openpyxl import load_workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from .cumulative33 import cumulative_values
    if year not in YEARS:raise ValueError('Năm không hợp lệ')
    wb=load_workbook(path);ws=wb['TONG_HOP_QUAN_TRI']
    ws['B2']=year
    for w in range(1,53):
        if ws.cell(4,w+7).value!=f'T{w:02d}':raise ValueError('Sai cấu trúc tuần của biểu quản trị')
    pc=max(ws.max_column,59)+1
    ws.cell(4,pc,AGG_PLAN);ws.column_dimensions[col(pc)].width=24
    ws.cell(3,pc+1,AGG_MODE);ws.cell(4,pc+1,'Chế độ nhập tuần');ws.column_dimensions[col(pc+1)].hidden=True
    ws.cell(4,pc).font=Font(bold=True,color='713F12')
    ws.cell(4,pc).fill=PatternFill('solid',fgColor='FDE68A')
    ws.cell(4,pc).alignment=Alignment(wrap_text=True)
    for r in range(5,ws.max_row+1):
        agency=ws.cell(r,1).value;code=ws.cell(r,2).value;m=METRICS.get(code)
        if not m or code in DERIVED_CODES or m['agency_code']!=agency:continue
        series={ (w,code):entries[(agency,w,code)] for w in range(1,53) if (agency,w,code) in entries}
        cum=cumulative_values(series,code) if m['rule']=='PHÁT SINH' else None
        for w in range(1,53):
            v=cum.get(w) if cum is not None else series.get((w,code))
            cell=ws.cell(r,w+7);cell.value=None
            if v is not None:
                cell.value=str(v) if m['rule']=='TRẠNG THÁI' else Decimal(str(v))
                if isinstance(cell.value,str):cell.data_type='s'
        c=ws.cell(r,pc);allowed=eligible(code,m)
        c.fill=PatternFill('solid',fgColor='FEF3C7' if allowed else 'E5E7EB')
        if allowed and code in targets:c.value=Decimal(str(targets[code]))
    guide=wb.create_sheet('HUONG_DAN_V33')
    for i,t in enumerate(['Biểu tổng hợp V3.3','PHÁT SINH: nhập lũy kế từ đầu năm. THỜI ĐIỂM: nhập số tại kỳ.','Ô trống giữ nguyên; 0 là giá trị thật. Không đổi mã hoặc dấu nhận diện.','Kế hoạch năm áp dụng cả năm, xác nhận trước khi nạp.'],1):guide.cell(i,1,t)
    guide.column_dimensions['A'].width=110
    out=BytesIO();wb.save(out);out.seek(0);return out
