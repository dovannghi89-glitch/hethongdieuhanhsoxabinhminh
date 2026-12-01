"""Read-only report tracking; no assumed due date or modification of reports."""
from fastapi import Request, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select, func
from .main import app, ROOT, auth, getdb, checked_period, Report, Entry, User
from .core import AGENCIES

def report_rows(agencies, reports, counts, accounts):
    rows=[]
    for code,name,_ in agencies:
        r=reports.get(code)
        rows.append(dict(agency=code,name=name,status=r.status if r else 'missing',
            count=counts.get(code,0),account=accounts.get(code,'missing'),
            submitted_at=r.submitted_at.isoformat() if r and r.submitted_at else None,
            reviewed_at=r.reviewed_at.isoformat() if r and r.reviewed_at else None))
    return rows

@app.get('/tien-do-bao-cao')
def report_monitor_page(request:Request,db=Depends(getdb)):
    auth(request,db)
    return FileResponse(ROOT/'static/report_monitor33.html')

@app.get('/api/v33/report-monitor')
def report_monitor(request:Request,year:int,week:int,db=Depends(getdb)):
    u=auth(request,db);checked_period(year,week)
    if u.role not in ('admin','viewer','editor'):raise HTTPException(403,'Không có quyền xem')
    agencies=[a for a in AGENCIES if u.role!='editor' or a[0]==u.agency]
    codes=[a[0] for a in agencies]
    reports={r.agency:r for r in db.scalars(select(Report).where(Report.year==year,Report.week==week,Report.agency.in_(codes))).all()}
    counts=dict(db.execute(select(Entry.agency,func.count(Entry.id)).where(Entry.year==year,Entry.week==week,Entry.agency.in_(codes)).group_by(Entry.agency)).all())
    accounts={}
    for account in db.scalars(select(User).where(User.role=='editor',User.agency.in_(codes))).all():
        accounts[account.agency]='active' if account.active else 'inactive'
    rows=report_rows(agencies,reports,counts,accounts)
    totals={s:sum(r['status']==s for r in rows) for s in ('missing','draft','submitted','approved','rejected')}
    return dict(year=year,week=week,rows=rows,counts=totals,total=len(rows),can_review=u.role=='admin')
