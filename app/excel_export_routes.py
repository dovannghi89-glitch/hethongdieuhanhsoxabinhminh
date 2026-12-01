"""Authenticated Excel export routes."""
from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from .main import app, ROOT, getdb, auth, Entry, Report
from .core import AGENCY_NAME, YEARS, reporting_bounds
from .excel_export import scope, make_workbook, FORMATS

@app.get('/xuat-excel')
def excel_page(request:Request,db=Depends(getdb)):
    auth(request,db)
    return FileResponse(ROOT/'static/excel_export.html')

@app.get('/api/v3/excel-options')
def excel_options(request:Request,db=Depends(getdb)):
    u=auth(request,db)
    agencies=scope(u.role,u.agency,'all','approved')
    return {'role':u.role,'agencies':[{'code':a,'name':AGENCY_NAME[a]} for a in agencies],
            'years':YEARS,'formats':FORMATS}

@app.get('/api/v3/export-xlsx')
def export_xlsx(request:Request,year:int=2026,period:str='year',index:int=1,
                agency:str='all',status:str='approved',layout:str='agency',db=Depends(getdb)):
    u=auth(request,db)
    try:
        agencies=scope(u.role,u.agency,agency,status)
        if year not in YEARS or layout not in FORMATS:raise ValueError('Năm hoặc loại biểu không hợp lệ')
        start,end,_=reporting_bounds(period,index)
        if layout=='whole' and (set(agencies)!=set(AGENCY_NAME) or status!='approved'):
            raise ValueError('Tổng hợp toàn xã cần tất cả cơ quan và số liệu đã duyệt')
    except PermissionError as ex:raise HTTPException(403,str(ex))
    except ValueError as ex:raise HTTPException(422,str(ex))
    reports=db.scalars(select(Report).where(Report.year==year,Report.week<=end,Report.agency.in_(agencies))).all()
    entries=db.scalars(select(Entry).where(Entry.year==year,Entry.week<=end,Entry.agency.in_(agencies))).all()
    out=make_workbook(year,period,index,agencies,status,layout,entries,reports)
    filename=f'BINH_MINH_{year}_{period}_{index}_{agency}_{status}_{layout}.xlsx'
    return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition':f'attachment; filename="{filename}"','Cache-Control':'private, no-store'})
