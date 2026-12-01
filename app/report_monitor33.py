"""Read-only report tracking; no assumed due date or modification of reports."""
from fastapi import Request, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select, func, Column, Integer, String, UniqueConstraint
from datetime import date, datetime, timezone, timedelta
from .main import app, ROOT, Base, auth, admin, verify_csrf, add_audit, getdb, checked_period, Report, Entry, User
from .core import AGENCIES

class ReportDeadline33(Base):
    __tablename__='v33_report_deadlines'
    year=Column(Integer,primary_key=True)
    week=Column(Integer,primary_key=True)
    due=Column(String(10),nullable=False)
    actor=Column(String(100),nullable=False)

@app.post('/api/v33/report-deadline')
async def save_deadline(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    if not isinstance(p,dict) or type(p.get('year'))!=int or type(p.get('week'))!=int or 'expected' not in p or p.get('confirm') is not True:raise HTTPException(422,'Cần xác nhận kỳ và thời hạn')
    year,week=p['year'],p['week'];checked_period(year,week)
    raw=p.get('due')
    if raw is not None:
        try:
            if not isinstance(raw,str) or date.fromisoformat(raw).isoformat()!=raw:raise ValueError()
        except ValueError:raise HTTPException(422,'Ngày không hợp lệ')
    row=db.scalar(select(ReportDeadline33).where(ReportDeadline33.year==year,ReportDeadline33.week==week).with_for_update())
    old=row.due if row else None
    if old!=p['expected']:raise HTTPException(409,'Thời hạn đã thay đổi; tải lại')
    if raw!=old:
        if raw is None:
            if row:db.delete(row)
        elif row:row.due=raw;row.actor=u.username
        else:db.add(ReportDeadline33(year=year,week=week,due=raw,actor=u.username))
        add_audit(db,u.username,'Điều chỉnh hạn báo cáo',f'{year}-T{week:02d}: {old or "chưa đặt"} → {raw or "chưa đặt"}')
        from sqlalchemy.exc import IntegrityError
        try:db.commit()
        except IntegrityError:
            db.rollback();raise HTTPException(409,'Thời hạn vừa thay đổi; tải lại')
    return {'ok':True,'due':raw}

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
    deadline=db.get(ReportDeadline33,(year,week))
    due=deadline.due if deadline else None
    today=(datetime.now(timezone.utc)+timedelta(hours=7)).date().isoformat()
    for r in rows:
        r['due']=due
        r['overdue']=bool(due and today>due and r['status'] in ('missing','draft','rejected'))
        r['deadline_status']='Chưa đặt hạn' if not due else ('Quá hạn chưa gửi/đang bổ sung' if r['overdue'] else ('Đã gửi/duyệt' if r['status'] in ('submitted','approved') else 'Chưa đến hạn hoặc trong ngày hạn'))
    return dict(year=year,week=week,rows=rows,counts=totals,total=len(rows),can_review=u.role=='admin',due=due,overdue_count=sum(r['overdue'] for r in rows))
