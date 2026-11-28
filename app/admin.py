"""Create/reset admin locally or via secure server console. Never prints a password."""
import getpass,sys
from sqlalchemy import select
from .main import setup,SessionLocal,User,ph

def main():
    setup()
    name=input('Tên tài khoản quản trị [quantri]: ').strip() or 'quantri'
    pwd=getpass.getpass('Mật khẩu mới (>=12 ký tự): ')
    if len(pwd)<12:raise SystemExit('Mật khẩu quá ngắn')
    with SessionLocal() as db:
        u=db.scalar(select(User).where(User.username==name))
        if u and u.role!='admin':raise SystemExit('Tên này đã thuộc tài khoản cơ quan')
        if u:
            u.password_hash=ph.hash(pwd);u.must_change=False;u.session_rev+=1
        else:
            u=User(username=name,display='Quản trị Văn phòng Đảng ủy',role='admin',password_hash=ph.hash(pwd),must_change=False)
            db.add(u)
        db.commit()
    print('Đã thiết lập tài khoản quản trị. Không lưu mật khẩu vào gói phần mềm.')
if __name__=='__main__':main()
