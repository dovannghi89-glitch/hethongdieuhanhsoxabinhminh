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
