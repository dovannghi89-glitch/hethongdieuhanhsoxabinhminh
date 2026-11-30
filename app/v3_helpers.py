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
