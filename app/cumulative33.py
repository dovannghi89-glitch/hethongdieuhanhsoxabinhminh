"""Convert cumulative workbook input into existing weekly delta storage."""
from decimal import Decimal
MARKER='V33_LUY_KE'
MARKER_HEADER='Chế độ nhập tuần'

def cumulative_input(cells):
    headers=[k[:-1] for k,v in cells.items() if k.endswith('7') and v==MARKER_HEADER]
    if not headers:return False
    if len(headers)!=1 or cells.get(headers[0]+'6')!=MARKER:
        raise ValueError('Dấu nhận diện biểu lũy kế không hợp lệ')
    return True

def convert(entries, old, metrics, selected):
    """Preserve unselected deltas; refuse changes affecting later saved totals.
    old: {(week, code): stored value}; entries: validated cumulative cells.
    """
    by_code={}
    result=[]
    for w,c,v in entries:
        if w not in selected:continue
        if metrics[c]['rule']!='PHÁT SINH':result.append((w,c,v));continue
        by_code.setdefault(c,{})[w]=Decimal(v)
    for c,inputs in by_code.items():
        total=Decimal(0)
        original=Decimal(0)
        for w in range(1,53):
            prior=old.get((w,c))
            if prior is not None:original+=Decimal(prior)
            if w in inputs:
                delta=inputs[w]-total
                if delta<0:raise ValueError(f'{c} – tuần {w}: lũy kế giảm, cần kiểm tra lại')
                result.append((w,c,str(delta)))
                total=inputs[w]
            elif prior is not None:
                total+=Decimal(prior)
                if total!=original:
                    raise ValueError(f'{c} – tuần {w}: thay đổi ảnh hưởng lũy kế đã lưu; cần nhập lại tuần này trong phạm vi cập nhật')
    return sorted(result)

def cumulative_values(entries,code):
    total=Decimal(0)
    values={}
    for w in range(1,53):
        v=entries.get((w,code))
        if v is not None:
            total+=Decimal(str(v));values[w]=total
    return values
