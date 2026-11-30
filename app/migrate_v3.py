"""Explicit migration on a stopped, backed-up database; dry run by default."""
import argparse
from sqlalchemy import select
from .main import Base, engine, SessionLocal, Entry, Report, Audit

def migrate(db, apply=False):
    entries=db.scalars(select(Entry).where(Entry.agency=='ADMIN',Entry.code.like('DAN:%'))).all()
    groups={(e.year,e.week) for e in entries}
    for y,w in groups:
        old=db.scalar(select(Report).where(Report.year==y,Report.week==w,Report.agency=='ADMIN'))
        new=db.scalar(select(Report).where(Report.year==y,Report.week==w,Report.agency=='VPUB'))
        if old is None: raise ValueError(f'{y}/T{w}: thiếu báo cáo ADMIN; cần đối chiếu')
        if new and new.status!=old.status: raise ValueError(f'{y}/T{w}: trạng thái ADMIN/VPUB khác nhau; dừng chuyển đổi')
    for e in entries:
        other=db.scalar(select(Entry).where(Entry.year==e.year,Entry.week==e.week,Entry.agency=='VPUB',Entry.code==e.code))
        if other: raise ValueError(f'Trùng mã {e.code} {e.year}/T{e.week}; không ghi đè')
    if apply:
        for y,w in groups:
            old=db.scalar(select(Report).where(Report.year==y,Report.week==w,Report.agency=='ADMIN'))
            new=db.scalar(select(Report).where(Report.year==y,Report.week==w,Report.agency=='VPUB'))
            if not new:
                db.add(Report(year=y,week=w,agency='VPUB',status=old.status,submitted_at=old.submitted_at,reviewed_at=old.reviewed_at,reviewed_by=old.reviewed_by,note=old.note))
            # keep original ADMIN report and revision ledger as historical records
        for e in entries:e.agency='VPUB'
        db.add(Audit(actor='migration-v3',action='Chuyển chủ dữ liệu dân cư',subject=f'{len(entries)} dòng ADMIN sang VPUB; giữ lịch sử cũ'))
        db.commit()
    return len(entries),len(groups)

def main():
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');p.add_argument('--backup-confirmed',action='store_true');a=p.parse_args()
    if a.apply and not a.backup_confirmed:p.error('Phải sao lưu độc lập và dừng ứng dụng trước khi chuyển đổi')
    with SessionLocal() as db:
        print('Dòng, kỳ:',migrate(db,a.apply),'APPLIED' if a.apply else 'DRY RUN')
if __name__=='__main__':main()
