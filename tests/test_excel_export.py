"""Synthetic export regression tests; no production access."""
import io
from types import SimpleNamespace as S
from openpyxl import load_workbook
from app.core import AGENCY_NAME,METRICS,DERIVED_CODES,reporting_bounds
from app.excel_export import make_workbook,scope,period_value

def run():
    assert len(AGENCY_NAME)==17
    assert scope('editor','VPUB','all','all')==['VPUB']
    for role,own,agency,status in [('editor','VPUB','BXDD','approved'),('viewer',None,'all','all')]:
        try:scope(role,own,agency,status)
        except PermissionError:pass
        else:raise AssertionError('scope bypass')
    assert period_value({1:'3',2:'0',3:'2'},'PHÁT SINH',2,3,True)==2
    assert period_value({1:'3',2:'0'},'THỜI ĐIỂM',2,3,True)==0
    assert period_value({1:'3'},'THỜI ĐIỂM',2,3,False) is None
    assert period_value({},'PHÁT SINH',1,4,True) is None
    assert period_value({1:'bad'},'PHÁT SINH',1,4,True) is None
    code='DAN:TH01:households'
    entries=[S(year=2026,week=1,agency='VPUB',code=code,value='12',note='=1+1'),
             S(year=2026,week=2,agency='VPUB',code=code,value='0',note=''),
             S(year=2026,week=3,agency='VPUB',code=code,value='99',note='')]
    reports=[S(year=2026,week=w,agency='VPUB',status=st) for w,st in [(1,'approved'),(2,'approved'),(3,'submitted')]]
    for layout in ['agency','weekly','sheets','whole']:
        wb=load_workbook(make_workbook(2026,'year',1,list(AGENCY_NAME),'approved',layout,entries,reports))
        assert wb['CHI_TIET'].max_row==3
        assert wb['CHI_TIET']['I2'].data_type=='s'
        assert wb['CHI_TIET']['H3'].value==0
        assert wb['TRANG_THAI'].max_row==17*52+1
        if layout=='sheets':assert all(a in wb.sheetnames for a in AGENCY_NAME)
        if layout=='agency':
            ws=wb['TONG_HOP_CO_QUAN']
            assert ws.max_row==1+sum(m['agency_code'] in AGENCY_NAME and c not in DERIVED_CODES for c,m in METRICS.items())
            row=next(row for row in ws.values if row[2]==code)
            assert row[7]==0 and row[8:11]==(12,0,None)
    for p,n in [('week',52),('month',12),('quarter',4),('half',1),('nine',1),('year',1)]:
        for i in range(1,n+1):
            a,b,_=reporting_bounds(p,i)
            assert 1<=a<=b<=52
            wb=load_workbook(make_workbook(2026,p,i,['VPUB'],'all','weekly',entries,reports))
            assert wb['TRANG_THAI'].max_row==b-a+2
    print('PASS scope, status filter, 17 agencies, 71 periods, zero/blank, literal text, workbook layouts')
if __name__=='__main__':run()
