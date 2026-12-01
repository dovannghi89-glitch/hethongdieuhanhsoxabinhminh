"""V3.3 workbook compatibility helpers."""
import re
from fastapi import HTTPException

PLAN_HEADER='Chỉ tiêu kế hoạch năm'

def plan_column(cells):
    cols=[]
    for address,value in cells.items():
        if re.fullmatch(r'[A-Z]+7',address) and value==PLAN_HEADER:
            cols.append(address[:-1])
    if len(cols)>1:raise HTTPException(422,'Trùng cột chỉ tiêu kế hoạch năm')
    if cols:
        col=cols[0]
        n=0
        for ch in col:n=n*26+ord(ch)-64
        if n<=57:raise HTTPException(422,'Cột kế hoạch năm phải nằm sau 52 tuần')
        return col
    return None


def make_workbook(path, agency, year, metrics, targets, entries, eligible):
    """Preserve the import layout; append plan column without shifting weeks."""
    from io import BytesIO
    from copy import copy
    from decimal import Decimal
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Protection
    from openpyxl.utils import get_column_letter
    wb=load_workbook(path)
    ws=wb['NHAP_LIEU_52_TUAN']
    if str(ws['B3'].value).strip()!=agency:
        raise ValueError('Biểu gốc không đúng mã cơ quan')
    for w in range(1,53):
        if ws.cell(7,w+5).value!=f'T{w:02d}':
            raise ValueError('Biểu gốc không đúng cấu trúc 52 tuần')
    ws['E2']=year
    headers=[c.column for c in ws[7] if c.value==PLAN_HEADER]
    if len(headers)>1:raise ValueError('Trùng cột kế hoạch')
    col=headers[0] if headers else max(ws.max_column,57)+1
    if col<=57:raise ValueError('Cột kế hoạch sai vị trí')
    header=ws.cell(7,col,PLAN_HEADER)
    header.font=Font(bold=True,color='713F12')
    header.fill=PatternFill('solid',fgColor='FDE68A')
    header.alignment=Alignment(wrap_text=True,horizontal='center',vertical='center')
    ws.column_dimensions[get_column_letter(col)].width=23
    def numeric(value):
        if value is None:return None
        try:
            n=Decimal(str(value))
            if n.is_finite():return n
        except Exception:pass
        return str(value)
    seen=set()
    for row in range(8,min(ws.max_row,1500)+1):
        code=str(ws.cell(row,1).value or '').strip()
        m=metrics.get(code)
        if not m or m.get('agency_code')!=agency:continue
        if code in seen:raise ValueError('Trùng mã chỉ tiêu trong biểu gốc')
        seen.add(code)
        for week in range(1,53):
            cell=ws.cell(row,week+5)
            val=entries.get((week,code))
            cell.value=(str(val) if val is not None and m.get('rule')=='TRẠNG THÁI' else numeric(val))
            if isinstance(cell.value,str):cell.data_type='s'
        cell=ws.cell(row,col)
        allowed=eligible(code,m)
        cell.value=numeric(targets.get(code)) if allowed else None
        if isinstance(cell.value,str):cell.data_type='s'
        cell.fill=PatternFill('solid',fgColor='FEF3C7' if allowed else 'E5E7EB')
        cell.protection=Protection(locked=not allowed)
        cell.alignment=Alignment(horizontal='right')
    out=BytesIO()
    wb.save(out);out.seek(0)
    return out
