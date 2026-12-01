"""Pure V3.3 plan rules. No changes to existing entries or aggregation."""
from decimal import Decimal, InvalidOperation

def number(value):
    if value is None or isinstance(value,bool) or str(value).strip()=='':
        return None
    try:
        n=Decimal(str(value).strip().replace(',','.'))
    except InvalidOperation:
        raise ValueError('Giá trị không hợp lệ')
    if not n.is_finite() or abs(n)>Decimal('1e13'):
        raise ValueError('Giá trị không hợp lệ')
    return n

def plan_value(value, unit):
    n=number(value)
    if n is None or n<0 or (unit.strip()=='%' and n>100):
        raise ValueError('Kế hoạch phải là số không âm, tỷ lệ từ 0 đến 100')
    return str(n)

def progress(actual, target, direction):
    """Inputs must be approved year-to-date actuals, not period deltas."""
    a,t=number(actual),number(target)
    if direction not in ('higher','lower'):
        raise ValueError('Chưa xác định chiều đánh giá')
    if t is None:
        return dict(status='no_plan',percent=None,remaining=None)
    if a is None:
        return dict(status='missing',percent=None,remaining=None)
    if direction=='lower':
        return dict(status='met' if a<=t else 'not_met',
                    percent=None,remaining=str(max(Decimal(0),a-t)))
    return dict(status='exceeded' if a>t else 'met' if a==t else 'not_met',
                percent=str(a/t*100) if t>0 else None,
                remaining=str(max(Decimal(0),t-a)))
