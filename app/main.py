"""Bình Minh online service: scoped accounts, weekly entry, review and published dashboard."""
from __future__ import annotations
import os, re, json, secrets, csv, io, hashlib, hmac
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager
from collections import defaultdict
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey, UniqueConstraint, select, delete
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from .core import META,ROSTER,METRICS,AGENCIES,AGENCY_NAME,YEARS,build_shots,build_period_shot,DERIVED_CODES,calc_series,metric_group

ROOT=Path(__file__).parent
PRODUCTION=os.getenv('APP_ENV','development').lower()=='production'
SESSION_KEY=os.getenv('SESSION_SECRET','')
if PRODUCTION and len(SESSION_KEY)<48:raise RuntimeError('Cần SESSION_SECRET ngẫu nhiên tối thiểu 48 ký tự cho môi trường online.')
if not SESSION_KEY:SESSION_KEY=secrets.token_urlsafe(64)   # local process only; restarts invalidate session
HOSTS=[x.strip() for x in os.getenv('ALLOWED_HOSTS', '* ' if not PRODUCTION else '').split(',') if x.strip()]
if not HOSTS:raise RuntimeError('Phải chỉ rõ ALLOWED_HOSTS khi triển khai online.')
DB_URL=os.getenv('DATABASE_URL', 'sqlite:///./binhminh.sqlite3')
if DB_URL.startswith('postgres://'):DB_URL=DB_URL.replace('postgres://','postgresql+psycopg://',1)
if DB_URL.startswith('postgresql://'):DB_URL=DB_URL.replace('postgresql://','postgresql+psycopg://',1)
if PRODUCTION and DB_URL.startswith('sqlite') and not os.getenv('ALLOW_SQLITE_VOLUME'):
    raise RuntimeError('Cần PostgreSQL lưu dữ liệu bền vững hoặc SQLite volume với ALLOW_SQLITE_VOLUME=1.')
engine=create_engine(DB_URL,connect_args={'check_same_thread':False} if DB_URL.startswith('sqlite') else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine, expire_on_commit=False)
ph=PasswordHasher(time_cost=3,memory_cost=32768,parallelism=2)

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id=Column(Integer,primary_key=True)
    username=Column(String(70),nullable=False,unique=True)
    display=Column(String(160),nullable=False)
    role=Column(String(14),nullable=False)
    agency=Column(String(30),nullable=True)
    password_hash=Column(String(255),nullable=False)
    active=Column(Boolean,default=True,nullable=False)
    must_change=Column(Boolean,default=True,nullable=False)
    session_rev=Column(Integer,default=1,nullable=False)
class Entry(Base):
    __tablename__='entries'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    week=Column(Integer,nullable=False)
    agency=Column(String(30),nullable=False)
    code=Column(String(100),nullable=False)
    value=Column(String(120),nullable=False)
    note=Column(String(500),nullable=False,default='')
    modified_by=Column(Integer,nullable=False)
    modified_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    __table_args__=(UniqueConstraint('year','week','agency','code',name='unique_entry_week'),)
class Report(Base):
    __tablename__='reports'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    week=Column(Integer,nullable=False)
    agency=Column(String(30),nullable=False)
    status=Column(String(15),nullable=False,default='draft')
    submitted_at=Column(DateTime(timezone=True),nullable=True)
    reviewed_at=Column(DateTime(timezone=True),nullable=True)
    reviewed_by=Column(Integer,nullable=True)
    note=Column(String(500),nullable=False,default='')
    __table_args__=(UniqueConstraint('year','week','agency',name='unique_report_week'),)
class Audit(Base):
    __tablename__='audit'
    id=Column(Integer,primary_key=True)
    actor=Column(String(100),nullable=False)
    action=Column(String(100),nullable=False)
    subject=Column(String(160),nullable=False)
    created=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class Failure(Base):
    __tablename__='login_failures'
    id=Column(Integer,primary_key=True)
    subject=Column(String(100),nullable=False,index=True)
    created=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class PresentationSetting(Base):
    """Shared read-only TV slideshow settings, editable only by administrators."""
    __tablename__='presentation_settings'
    id=Column(Integer,primary_key=True)
    config=Column(Text,nullable=False)
    updated_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)

PRESENTATION_SLIDES=('overview','party','economy','social','security','weekly','alerts')
PRESENTATION_DEFAULT={
    'enabled':True,'interval':30,'loop':True,'showClock':True,
    'showPeriod':True,'slides':list(PRESENTATION_SLIDES)
}

def presentation_config(db):
    record=db.get(PresentationSetting,1)
    if not record:return dict(PRESENTATION_DEFAULT)
    try:
        payload=json.loads(record.config)
        return validate_presentation_config(payload)
    except (ValueError, TypeError, KeyError):
        return dict(PRESENTATION_DEFAULT)

def validate_presentation_config(payload):
    if not isinstance(payload,dict):raise ValueError('Cấu hình trình chiếu không hợp lệ')
    wanted=('enabled','interval','loop','showClock','showPeriod','slides')
    if not all(k in payload for k in wanted):raise ValueError('Cấu hình còn thiếu trường')
    for key in ('enabled','loop','showClock','showPeriod'):
        if type(payload[key]) is not bool:raise ValueError('Giá trị bật/tắt không hợp lệ: '+key)
    n=payload['interval']
    if type(n) is not int or n not in (15,30,45,60,90,120):
        raise ValueError('Thời gian phải là 15, 30, 45, 60, 90 hoặc 120 giây')
    slides=payload['slides']
    if not isinstance(slides,list) or not 1<=len(slides)<=7 or len(set(str(x) for x in slides))!=len(slides) or not all(type(x) is str and x in PRESENTATION_SLIDES for x in slides):
        raise ValueError('Phải chọn ít nhất một màn hình và không lặp màn hình')
    return {key:payload[key] for key in wanted}

class AppearanceSetting(Base):
    """Centralised dashboard typography, header emblem and layout preferences."""
    __tablename__='appearance_settings'
    id=Column(Integer,primary_key=True)
    config=Column(Text,nullable=False,default='{}')
    logo=Column(Text,nullable=True)
    updated_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)

APPEARANCE_DEFAULT={'font':'system','fontSize':100,'navSize':100,'cardRadius':16,'headerTone':'navy','headerTitle':'ĐẢNG ỦY XÃ BÌNH MINH'}
FONT_VALUES={'system','arial','tahoma','serif'}

def validate_appearance(payload):
    if not isinstance(payload,dict):raise ValueError('Cấu hình giao diện không hợp lệ')
    result=dict(APPEARANCE_DEFAULT)
    if set(payload)-set(result):raise ValueError('Thông số giao diện không hỗ trợ')
    if 'font' in payload:
        if not isinstance(payload['font'],str) or payload['font'] not in FONT_VALUES:raise ValueError('Phông chữ không hợp lệ')
        result['font']=payload['font']
    for field,minn,maxx in [('fontSize',85,125),('navSize',85,125),('cardRadius',4,28)]:
        if field in payload:
            val=payload[field]
            if type(val)!=int or not minn<=val<=maxx:raise ValueError('Giá trị kích thước không hợp lệ: '+field)
            result[field]=val
    if 'headerTone' in payload:
        if payload['headerTone'] not in ('navy','ink','blue','burgundy'):raise ValueError('Màu thanh trên không hợp lệ')
        result['headerTone']=payload['headerTone']
    if 'headerTitle' in payload:
        label=payload['headerTitle']
        if not isinstance(label,str) or not 6<=len(label.strip())<=85 or any(ord(ch)<32 for ch in label):raise ValueError('Tên hiển thị phải từ 6 đến 85 ký tự')
        result['headerTitle']=label.strip()
    return result

class Target(Base):
    __tablename__='targets'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False)
    code=Column(String(30),nullable=False)
    value=Column(String(80),nullable=False)
    __table_args__=(UniqueConstraint('year','code',name='unique_target'),)

def seed_admin():
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.role=='admin')):return
        pwd=os.getenv('ADMIN_INITIAL_PASSWORD','')
        if pwd and len(pwd)>=12:
            username=os.getenv('ADMIN_USERNAME','quantri').strip()
            db.add(User(username=username,display='Quản trị Văn phòng Đảng ủy',role='admin',agency=None,password_hash=ph.hash(pwd),must_change=True))
            db.commit()

def setup():
    Base.metadata.create_all(engine)
    seed_admin()

@asynccontextmanager
async def lifespan(app):
    setup()
    yield

app=FastAPI(title='Trung tâm điều hành số Đảng ủy xã Bình Minh',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=HOSTS)
app.add_middleware(SessionMiddleware,secret_key=SESSION_KEY,session_cookie='binhminh_session',same_site='lax',https_only=PRODUCTION,max_age=12*3600)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')

@app.middleware('http')
async def response_security(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='private, no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if PRODUCTION:response.headers['Strict-Transport-Security']='max-age=31536000; includeSubDomains'
    return response

def getdb():
    with SessionLocal() as db:yield db

def current(request,db):
    uid=request.session.get('uid')
    user=db.get(User,uid) if isinstance(uid,int) else None
    if not user or not user.active or user.session_rev!=request.session.get('rev'):
        request.session.clear();return None
    return user

def auth(request,db):
    u=current(request,db)
    if not u:raise HTTPException(401,'Cần đăng nhập')
    if u.must_change and request.url.path not in ('/tai-khoan','/api/password','/api/me','/api/logout'):
        raise HTTPException(403,'Cần đổi mật khẩu ban đầu')
    return u

def admin(request,db):
    u=auth(request,db)
    if u.role!='admin':raise HTTPException(403,'Chỉ tài khoản quản trị được thực hiện')
    return u

def csrf(request):
    t=request.session.get('csrf')
    if not t:t=secrets.token_urlsafe(32);request.session['csrf']=t
    return t

def verify_csrf(request):
    header=request.headers.get('x-csrf-token','')
    if not header or not request.session.get('csrf') or not secrets.compare_digest(header,str(request.session.get('csrf',''))):
        raise HTTPException(403,'Phiên bảo mật hết hạn hoặc không hợp lệ')

def checked_period(year,week):
    if year not in YEARS or not 1<=week<=52:raise HTTPException(422,'Chọn năm 2025–2030 và tuần 01–52')

def add_audit(db,actor,action,subject): db.add(Audit(actor=actor,action=action,subject=subject))

def getreport(db,year,week,agency):
    return db.scalar(select(Report).where(Report.year==year,Report.week==week,Report.agency==agency))

def excel_preview_token(user, file_bytes, serializable_state):
    # Client receives only an opaque digest. A commit is accepted only while the
    # file, user and all relevant previously saved values/statuses remain identical.
    blob=json.dumps(serializable_state,sort_keys=True,ensure_ascii=False,separators=(',',':'))
    msg=f'{user.id}|{hashlib.sha256(file_bytes).hexdigest()}|{blob}'.encode('utf-8')
    return hmac.new(SESSION_KEY.encode('utf-8'),msg,hashlib.sha256).hexdigest()

def require_preview_token(form, expected):
    supplied=str(form.get('preview_token',''))
    if not supplied or not secrets.compare_digest(supplied,expected):
        raise HTTPException(409,'File hoặc số liệu trên hệ thống đã thay đổi. Hãy bấm KIỂM TRA lại trước khi nạp.')

def managed_agency(user,agency):
    if user.role=='viewer':raise HTTPException(403,'Tài khoản chỉ xem không được nhập dữ liệu')
    if agency!='ADMIN' and agency not in AGENCY_NAME:raise HTTPException(422,'Đầu mối không tồn tại')
    if user.role!='admin' and user.agency!=agency:raise HTTPException(403,'Không được nhập số liệu của cơ quan khác')
    return agency

@app.get('/health')
def health():
    return {'status':'ok'}

@app.get('/')
def index(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    return RedirectResponse('/tai-khoan' if u.must_change else '/bang-dieu-hanh',status_code=303)

@app.get('/dang-nhap')
def login_page(request:Request,db=Depends(getdb)):
    if current(request,db):return RedirectResponse('/',status_code=303)
    html=(ROOT/'static/login.html').read_text(encoding='utf8').replace('__CSRF__',csrf(request))
    return HTMLResponse(html)

@app.post('/api/login')
async def login(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    body=await request.json();name=str(body.get('username','')).strip()[:70];pwd=str(body.get('password',''))
    src=(request.client.host if request.client else '')+':'+name
    prior=db.scalars(select(Failure).where(Failure.subject==src,Failure.created>datetime.now(timezone.utc)-timedelta(minutes=20))).all()
    if len(prior)>=7:raise HTTPException(429,'Đã vượt quá số lần đăng nhập. Vui lòng thử lại sau.')
    u=db.scalar(select(User).where(User.username==name,User.active.is_(True)))
    try:valid=bool(u and ph.verify(u.password_hash,pwd))
    except VerificationError:valid=False
    if not valid:
        db.add(Failure(subject=src));db.commit()
        raise HTTPException(401,'Tên đăng nhập hoặc mật khẩu không đúng')
    db.execute(delete(Failure).where(Failure.subject==src))
    db.commit();request.session.clear()
    request.session['uid']=u.id;request.session['rev']=u.session_rev;request.session['csrf']=secrets.token_urlsafe(32)
    return {'ok':True,'redirect':'/tai-khoan' if u.must_change else '/bang-dieu-hanh'}

@app.post('/api/logout')
def logout(request:Request):
    verify_csrf(request);request.session.clear();return {'ok':True}

@app.get('/api/me')
def me(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:raise HTTPException(401)
    return {'username':u.username,'display':u.display,'role':u.role,'agency':u.agency,'must_change':u.must_change,'csrf':csrf(request)}

@app.get('/tai-khoan')
def account_page(request:Request,db=Depends(getdb)):
    if not current(request,db):return RedirectResponse('/dang-nhap',status_code=303)
    return FileResponse(ROOT/'static/account.html')

@app.post('/api/password')
async def password_change(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=current(request,db)
    if not u:raise HTTPException(401)
    x=await request.json();old=str(x.get('old',''));new=str(x.get('new',''))
    try:valid=ph.verify(u.password_hash,old)
    except VerificationError:valid=False
    if not valid:raise HTTPException(400,'Mật khẩu hiện tại không đúng')
    if len(new)<12 or len(new)>128 or new==old:raise HTTPException(422,'Mật khẩu mới cần từ 12 ký tự và khác mật khẩu cũ')
    u.password_hash=ph.hash(new);u.must_change=False;u.session_rev+=1
    add_audit(db,u.username,'Đổi mật khẩu',u.username)
    db.commit();request.session.clear()
    return {'ok':True,'redirect':'/dang-nhap'}

@app.get('/bang-dieu-hanh')
def board(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'board.html')

@app.get('/trinh-chieu')
def presentation_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    html=(ROOT/'board.html').read_text(encoding='utf-8')
    html=html.replace('</head>', '<link rel="stylesheet" href="/static/presentation.css"></head>',1)
    html=html.replace('</body>', '<script src="/static/presentation.js"></script></body>',1)
    return HTMLResponse(html)

@app.get('/api/presentation-settings')
def get_presentation_settings(request:Request,db=Depends(getdb)):
    auth(request,db)
    return presentation_config(db)

@app.post('/api/presentation-settings')
async def save_presentation_settings(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    u=admin(request,db)
    try:
        payload=validate_presentation_config(await request.json())
    except (ValueError,TypeError,KeyError) as ex:
        raise HTTPException(422,str(ex))
    row=db.get(PresentationSetting,1)
    if row is None:
        row=PresentationSetting(id=1,config='{}');db.add(row)
    row.config=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    row.updated_at=datetime.now(timezone.utc)
    add_audit(db,u.username,'presentation.settings',f'interval={payload["interval"]};slides={"/".join(payload["slides"])}')
    db.commit()
    return {'ok':True,'settings':payload}

@app.get('/nhap-lieu')
def input_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    if u.role=='viewer':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    return FileResponse(ROOT/'static/entry.html')

@app.get('/phe-duyet')
def reviews_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role!='admin':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/reviews.html')

@app.get('/nguoi-dung')
def users_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role!='admin':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/users.html')

@app.get('/api/catalog')
def catalog(request:Request,agency:str='',db=Depends(getdb)):
    u=auth(request,db)
    agency=managed_agency(u,agency or (u.agency if u.role!='admin' else 'VPDU'))
    return {'agency':agency,'agencies':[{'code':'ADMIN','name':'Văn phòng Đảng ủy – số liệu thôn'}]+[{'code':a,'name':b} for a,b,_ in AGENCIES] if u.role=='admin' else [{'code':u.agency,'name':AGENCY_NAME[u.agency]}], 'metrics':[{k:m.get(k) for k in ('id','name','unit','rule','category','group','status')} for m in METRICS.values() if m['agency_code']==agency and m['id'] not in DERIVED_CODES], 'years':YEARS}

@app.get('/api/entries')
def entries(request:Request,year:int,week:int,agency:str='',db=Depends(getdb)):
    u=auth(request,db);checked_period(year,week)
    agency=managed_agency(u,agency or (u.agency if u.role!='admin' else 'VPDU'))
    rows=db.scalars(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==agency)).all()
    report=getreport(db,year,week,agency)
    return {'status':report.status if report else 'draft','review_note':report.note if report else '', 'entries':{r.code:{'value':r.value,'note':r.note} for r in rows}}

@app.post('/api/entries')
async def save_entries(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db)
    payload=await request.json();year=int(payload.get('year',0));week=int(payload.get('week',0));checked_period(year,week)
    agency=managed_agency(u,str(payload.get('agency') or u.agency or 'VPDU'))
    report=getreport(db,year,week,agency)
    if report and report.status in ('submitted','approved'):
        raise HTTPException(409,'Kỳ đã gửi hoặc đã duyệt. Văn phòng cần trả lại để chỉnh sửa.')
    items=payload.get('entries')
    if not isinstance(items,list) or len(items)>240:raise HTTPException(422,'Danh sách số liệu không hợp lệ')
    if len({e.get('code') for e in items if isinstance(e,dict)})!=len(items):raise HTTPException(422,'Có mã chỉ tiêu trùng trong dữ liệu gửi')
    for item in items:
        if not isinstance(item,dict):raise HTTPException(422)
        code=str(item.get('code',''))
        m=METRICS.get(code)
        if not m or m['agency_code']!=agency or code in DERIVED_CODES:raise HTTPException(403,f'Mã {code} không được nhập trực tiếp; số liệu được tính từ bảng chi tiết')
        raw=item.get('value')
        value=str(raw).strip() if raw is not None else ''
        note=str(item.get('note',''))[:500]
        if len(value)>120:raise HTTPException(422,f'{code}: dữ liệu quá dài')
        if value:
            if m['rule']!='TRẠNG THÁI':
                try:
                    from decimal import Decimal
                    d=Decimal(value.replace(',','.'))
                    if not d.is_finite() or abs(d)>10**13 or (m['category'] in ('village','party','staff','meeting') and (d<0 or d!=d.to_integral_value())):raise ValueError('bad')
                    if m['unit']=='%' and (d<0 or d>100):raise ValueError('percent')
                    value=str(d)
                except Exception:raise HTTPException(422,f'{code}: yêu cầu nhập số hợp lệ, không âm với dữ liệu đếm và tỷ lệ 0–100%')
        rec=db.scalar(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==agency,Entry.code==code))
        if not value:
            if rec:db.delete(rec)
        elif rec:
            rec.value=value;rec.note=note;rec.modified_by=u.id;rec.modified_at=datetime.now(timezone.utc)
        else:
            db.add(Entry(year=year,week=week,agency=agency,code=code,value=value,note=note,modified_by=u.id))
    if not report:db.add(Report(year=year,week=week,agency=agency,status='draft'))
    elif report.status=='rejected':report.status='draft'
    add_audit(db,u.username,'Lưu số liệu',f'{agency} {year}-T{week:02d} ({len(items)} chỉ tiêu)')
    db.commit();return {'ok':True,'message':'Đã lưu số liệu của tuần'}

@app.post('/api/submit')
async def submit(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=auth(request,db);p=await request.json()
    year=int(p.get('year',0));week=int(p.get('week',0));checked_period(year,week)
    agency=managed_agency(u,str(p.get('agency') or u.agency or 'VPDU'))
    report=getreport(db,year,week,agency)
    if report and report.status in ('approved','submitted'):raise HTTPException(409,'Kỳ đã gửi hoặc được duyệt')
    count=len(db.scalars(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==agency)).all())
    if not count and not p.get('unchanged'):raise HTTPException(422,'Chưa có số liệu. Nếu không biến động, đánh dấu xác nhận không thay đổi.')
    if not report:report=Report(year=year,week=week,agency=agency);db.add(report)
    report.status='submitted';report.submitted_at=datetime.now(timezone.utc);report.note=''
    add_audit(db,u.username,'Gửi kỳ báo cáo',f'{agency} {year}-T{week:02d}')
    db.commit();return {'ok':True}

@app.get('/api/reviews')
def reviews(request:Request,year:int=2027,week:int=1,db=Depends(getdb)):
    admin(request,db);checked_period(year,week)
    rows=db.scalars(select(Report).where(Report.year==year,Report.week==week)).all()
    by={r.agency:r for r in rows}
    return {'rows':[{'agency':code,'name':name,'status':by[code].status if code in by else 'missing','submitted_at':by[code].submitted_at.isoformat() if code in by and by[code].submitted_at else None,'note':by[code].note if code in by else '', 'count':len(db.scalars(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==code)).all())} for code,name in [('ADMIN','11 thôn – Văn phòng Đảng ủy')]+[(a,b) for a,b,_ in AGENCIES]]}

@app.post('/api/review')
async def review(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    year=int(p.get('year',0));week=int(p.get('week',0));checked_period(year,week)
    agency=str(p.get('agency',''));action=str(p.get('action',''))
    if agency!='ADMIN' and agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
    if action not in ('approve','reject','reopen'):raise HTTPException(422,'Sai thao tác')
    r=getreport(db,year,week,agency)
    if not r:raise HTTPException(404,'Chưa có báo cáo')
    if action=='approve' and r.status!='submitted':raise HTTPException(409,'Chỉ duyệt được báo cáo đã gửi')
    if action=='reopen' and r.status!='approved':raise HTTPException(409,'Chỉ mở lại được báo cáo đã duyệt')
    if action=='reject' and r.status not in ('submitted','approved'):raise HTTPException(409,'Không thể trả lại báo cáo này')
    r.status={'approve':'approved','reject':'rejected','reopen':'rejected'}[action]
    r.reviewed_by=u.id;r.reviewed_at=datetime.now(timezone.utc)
    r.note=str(p.get('note','')).strip()[:500]
    if action!='approve' and not r.note:raise HTTPException(422,'Cần ghi lý do trả lại hoặc mở khóa')
    add_audit(db,u.username,{'approve':'Duyệt','reject':'Trả lại','reopen':'Mở lại'}[action],f'{agency} {year}-T{week:02d}')
    db.commit();return {'ok':True}

@app.get('/api/period-view')
def period_view(request:Request,year:int,period:str='year',index:int=1,db=Depends(getdb)):
    auth(request,db)
    if year not in YEARS:raise HTTPException(422,'Năm phải từ 2025 đến 2030')
    all_reports=db.scalars(select(Report).where(Report.year==year,Report.status=='approved')).all()
    allowed={(r.year,r.week,r.agency) for r in all_reports}
    all_entries=db.scalars(select(Entry).where(Entry.year==year)).all()
    records=[(r.year,r.week,r.code,r.value if METRICS.get(r.code,{}).get('rule')=='TRẠNG THÁI' else float(r.value))
             for r in all_entries if (r.year,r.week,r.agency) in allowed and r.code in METRICS]
    reports=[{'year':r.year,'week':r.week,'status':r.status} for r in all_reports]
    targets=db.scalars(select(Target).where(Target.year==year)).all()
    t={}
    for x in targets:
        try:t[x.code]=float(x.value)
        except ValueError:t[x.code]=x.value
    try:return build_period_shot(records,reports,year,period,index,t)
    except ValueError as ex:raise HTTPException(422,str(ex))

@app.get('/api/appearance-settings')
def get_appearance(request:Request,db=Depends(getdb)):
    auth(request,db)
    row=db.get(AppearanceSetting,1)
    try:cfg=validate_appearance(json.loads(row.config)) if row else dict(APPEARANCE_DEFAULT)
    except (ValueError,TypeError,KeyError):cfg=dict(APPEARANCE_DEFAULT)
    return {'config':cfg,'hasLogo':bool(row and row.logo)}

@app.post('/api/appearance-settings')
async def save_appearance(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    u=admin(request,db)
    try:cfg=validate_appearance(await request.json())
    except (ValueError,TypeError,KeyError) as ex:raise HTTPException(422,str(ex))
    row=db.get(AppearanceSetting,1)
    if row is None:row=AppearanceSetting(id=1);db.add(row)
    row.config=json.dumps(cfg,ensure_ascii=False,separators=(',',':'))
    row.updated_at=datetime.now(timezone.utc)
    add_audit(db,u.username,'Cài đặt giao diện','Phông chữ, thanh trên và nút chức năng')
    db.commit()
    return {'ok':True,'config':cfg}

@app.get('/api/header-logo')
def read_header_logo(request:Request,db=Depends(getdb)):
    auth(request,db)
    row=db.get(AppearanceSetting,1)
    if not row or not row.logo:raise HTTPException(404,'Chưa có logo riêng')
    import base64
    mime,encoded=row.logo.split(';base64,',1)
    raw=base64.b64decode(encoded)
    return StreamingResponse(io.BytesIO(raw),media_type=mime.replace('data:',''),headers={'Cache-Control':'private, no-store'})

@app.post('/api/header-logo')
async def save_header_logo(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    u=admin(request,db)
    form=await request.form()
    image=form.get('file')
    if image is None:raise HTTPException(422,'Chưa chọn ảnh')
    raw=await image.read(512*1024+1)
    if len(raw)>512*1024 or len(raw)<16:raise HTTPException(422,'Ảnh cần nhỏ hơn 512 KB')
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):mime='image/png'
    elif raw.startswith(b'\xff\xd8\xff'):mime='image/jpeg'
    elif raw.startswith(b'RIFF') and raw[8:12]==b'WEBP':mime='image/webp'
    else:raise HTTPException(422,'Chỉ nhận ảnh PNG, JPEG hoặc WebP; không nhận SVG')
    import base64
    row=db.get(AppearanceSetting,1)
    if row is None:row=AppearanceSetting(id=1,config=json.dumps(APPEARANCE_DEFAULT));db.add(row)
    row.logo='data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')
    row.updated_at=datetime.now(timezone.utc)
    add_audit(db,u.username,'Thay ảnh thanh tiêu đề',mime+' '+str(len(raw))+' bytes')
    db.commit();return {'ok':True,'hasLogo':True}

@app.delete('/api/header-logo')
def delete_header_logo(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    u=admin(request,db)
    row=db.get(AppearanceSetting,1)
    if row:row.logo=None;add_audit(db,u.username,'Xóa ảnh thanh tiêu đề','Dùng cờ Đảng mặc định');db.commit()
    return {'ok':True}

@app.get('/api/snapshots')
def snapshots(request:Request,db=Depends(getdb)):
    auth(request,db)
    approved=db.scalars(select(Report).where(Report.status=='approved')).all()
    aw={(x.year,x.week,x.agency) for x in approved}
    rows=db.scalars(select(Entry)).all()
    data=[(r.year,r.week,r.code,r.value if METRICS.get(r.code,{}).get('rule')=='TRẠNG THÁI' else float(r.value)) for r in rows if (r.year,r.week,r.agency) in aw and r.code in METRICS]
    shots=build_shots(data,[{'year':s.year,'week':s.week,'status':s.status} for s in approved])
    targets=db.scalars(select(Target)).all();by={(t.year,t.code):t.value for t in targets}
    for s in shots:
        for code,record in s['values'].items():
            if (s['year'],code) in by:
                try:record['target']=float(by[(s['year'],code)])
                except ValueError:record['target']=by[(s['year'],code)]
    return {'shots':shots,'server_time':datetime.now(timezone.utc).isoformat(),'approved_reports':len(approved)}

@app.get('/api/users')
def users(request:Request,db=Depends(getdb)):
    admin(request,db)
    allusers=db.scalars(select(User).order_by(User.username)).all()
    return {'users':[{'id':u.id,'username':u.username,'display':u.display,'agency':u.agency,'role':u.role,'active':u.active,'must_change':u.must_change} for u in allusers], 'missing_agencies':[{'code':a,'name':b} for a,b,_ in AGENCIES if not any(u.agency==a and u.role=='editor' for u in allusers)]}

@app.post('/api/users/provision')
async def provision(request:Request,db=Depends(getdb)):
    verify_csrf(request);me=admin(request,db)
    body=await request.json();agency=str(body.get('agency',''))
    if agency!='VIEWER' and agency not in AGENCY_NAME:raise HTTPException(422,'Cơ quan không có trong danh mục')
    if agency!='VIEWER' and db.scalar(select(User).where(User.agency==agency,User.role=='editor')):raise HTTPException(409,'Cơ quan đã có tài khoản')
    name=re.sub(r'[^a-z0-9_]','',str(body.get('username','')).lower().strip())
    if len(name)<4 or len(name)>40 or db.scalar(select(User).where(User.username==name)):raise HTTPException(422,'Tên tài khoản không hợp lệ hoặc đã tồn tại')
    password=secrets.token_urlsafe(18)
    is_viewer=agency=='VIEWER'
    display=(str(body.get('display','')).strip()[:100] or 'Lãnh đạo – chỉ xem Dashboard') if is_viewer else AGENCY_NAME[agency]
    db.add(User(username=name,display=display,role='viewer' if is_viewer else 'editor',agency=None if is_viewer else agency,password_hash=ph.hash(password),must_change=True))
    add_audit(db,me.username,'Tạo tài khoản',agency);db.commit()
    return {'ok':True,'username':name,'initial_password':password,'warning':'Mật khẩu chỉ hiện một lần; chuyển riêng cho cơ quan và yêu cầu đổi ngay khi đăng nhập.'}

@app.post('/api/users/reset')
async def reset(request:Request,db=Depends(getdb)):
    verify_csrf(request);me=admin(request,db)
    p=await request.json();uid=int(p.get('user_id',0));u=db.get(User,uid)
    if not u or u.role=='admin':raise HTTPException(403,'Không đặt lại quản trị qua chức năng này')
    pwd=secrets.token_urlsafe(18);u.password_hash=ph.hash(pwd);u.must_change=True;u.session_rev+=1
    add_audit(db,me.username,'Đặt lại mật khẩu',u.username);db.commit()
    return {'ok':True,'username':u.username,'initial_password':pwd}

@app.get('/api/export')
def export(request:Request,db=Depends(getdb)):
    u=admin(request,db);approved=db.scalars(select(Report).where(Report.status=='approved')).all();key={(r.year,r.week,r.agency) for r in approved}
    rows=db.scalars(select(Entry).order_by(Entry.year,Entry.week,Entry.agency)).all()
    buf=io.StringIO();writer=csv.writer(buf);writer.writerow(['Năm','Tuần','Đơn vị','Mã','Giá trị','Ghi chú'])
    def csv_safe(value):
        txt=str(value)
        if txt.lstrip().startswith(('=','+','-','@')):
            from decimal import Decimal
            try:Decimal(txt)
            except: return '\''+txt
        return txt
    for r in rows:
        if (r.year,r.week,r.agency) in key:writer.writerow([r.year,r.week,csv_safe(r.agency),csv_safe(r.code),csv_safe(r.value),csv_safe(r.note)])
    add_audit(db,u.username,'Xuất dữ liệu đã duyệt','CSV');db.commit()
    return StreamingResponse(iter([buf.getvalue().encode('utf-8-sig')]),headers={'Content-Disposition':'attachment; filename="Binh_Minh_so_lieu_da_duyet.csv"'},media_type='text/csv; charset=utf-8')

@app.get('/api/audit')
def audit(request:Request,db=Depends(getdb)):
    admin(request,db)
    rows=db.scalars(select(Audit).order_by(Audit.id.desc()).limit(100)).all()
    return {'events':[{'actor':a.actor,'action':a.action,'subject':a.subject,'at':a.created.isoformat()} for a in rows]}

@app.get('/chi-tieu-ke-hoach')
def targets_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role!='admin':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/targets.html')

@app.get('/api/targets')
def target_data(request:Request,year:int,db=Depends(getdb)):
    admin(request,db)
    if year not in YEARS:raise HTTPException(422,'Năm ngoài giai đoạn 2025–2030')
    rows=db.scalars(select(Target).where(Target.year==year)).all()
    return {'indicators':[{'id':m['id'],'name':m['name'],'unit':m['unit'],'agency':m['agency']} for m in META['indicators']],'values':{x.code:x.value for x in rows}}

@app.post('/api/targets')
async def save_targets(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json();year=int(p.get('year',0))
    if year not in YEARS:raise HTTPException(422)
    inputs=p.get('values')
    if not isinstance(inputs,dict) or len(inputs)>100:raise HTTPException(422,'Danh sách kế hoạch không hợp lệ')
    for code,value in inputs.items():
        if code not in METRICS or METRICS[code]['category']!='indicator':raise HTTPException(403,'Mã kế hoạch không hợp lệ')
        v=str(value).strip()
        if v:
            try:
                from decimal import Decimal
                n=Decimal(v.replace(',','.'))
                if not n.is_finite() or abs(n)>10**13:raise ValueError()
                v=str(n)
            except:raise HTTPException(422,f'{code}: chỉ tiêu kế hoạch phải là số')
        old=db.scalar(select(Target).where(Target.year==year,Target.code==code))
        if not v:
            if old:db.delete(old)
        elif old:old.value=v
        else:db.add(Target(year=year,code=code,value=v))
    add_audit(db,u.username,'Cập nhật kế hoạch',str(year))
    db.commit();return {'ok':True}

@app.get('/nhap-excel')
def import_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role=='viewer':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/import.html')


# One XLSX file per agency: retained on the agency's own PC, uploaded weekly.
# All validation is performed against the server-side METRICS catalogue; Excel
# workbook claims about agency, metric ownership and column labels are untrusted.
@app.get('/api/mau-excel-don-vi')
def agency_template(request:Request,agency:str='',db=Depends(getdb)):
    u=auth(request,db)
    code=managed_agency(u,agency or (u.agency if u.role!='admin' else 'VPDU'))
    path=ROOT.parent/'agency_templates'/f'BINH_MINH_{code}_52_TUAN_2025_2030.xlsx'
    if not path.exists():raise HTTPException(404,'Chưa có biểu Excel cho đơn vị này')
    return FileResponse(path,filename=path.name,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.get('/api/excel-agencies')
def excel_agencies(request:Request,db=Depends(getdb)):
    u=auth(request,db)
    if u.role=='viewer':raise HTTPException(403,'Tài khoản chỉ xem')
    entries=[{'code':code,'name':name} for code,name,_ in AGENCIES]
    entries.append({'code':'ADMIN','name':'Văn phòng Đảng ủy – 11 thôn'})
    return {'agencies':entries if u.role=='admin' else [e for e in entries if e['code']==u.agency],
            'role':u.role,'agency':u.agency,'years':YEARS}

@app.post('/api/import-don-vi')
async def import_agency_xlsx(request:Request,db=Depends(getdb)):
    verify_csrf(request)
    u=auth(request,db)
    if u.role not in ('admin','editor'):
        raise HTTPException(403,'Tài khoản chỉ xem không được nạp Excel')
    from .excel_io import read_xlsx
    from decimal import Decimal,InvalidOperation
    form=await request.form()
    file=form.get('file')
    if not file or not getattr(file,'filename','').lower().endswith('.xlsx'):
        raise HTTPException(422,'Chỉ nhận file Excel .xlsx của đơn vị')
    raw=await file.read(10*1024*1024+1)
    if len(raw)>10*1024*1024:raise HTTPException(422,'Tệp quá 10 MB')
    try:book=read_xlsx(raw)
    except Exception as exc:raise HTTPException(422,str(exc))
    cells=book.get('NHAP_LIEU_52_TUAN')
    if not cells:raise HTTPException(422,'Biểu không có sheet NHAP_LIEU_52_TUAN')
    code=str(cells.get('B3','')).strip()
    code=managed_agency(u,code)
    try:year=int(str(cells.get('E2','')).strip())
    except:raise HTTPException(422,'Chưa chọn năm ở ô E2')
    if year not in YEARS:raise HTTPException(422,'Chỉ nhận năm 2025–2030')
    from .core import METRICS
    permitted=sorted((k,v) for k,v in METRICS.items() if v['agency_code']==code and k not in DERIVED_CODES)
    sortorder={'indicator':0,'general':1,'specialized':2,'party':3,'staff':4,'meeting':5,'village':6}
    permitted.sort(key=lambda pair:(sortorder.get(pair[1].get('category'),9),pair[0]))
    for w in range(1,53):
        col=''
        x=5+w
        while x: x,r=divmod(x-1,26);col=chr(65+r)+col
        if cells.get(f'{col}7')!=f'T{w:02d}':raise HTTPException(422,f'Cột {col} chưa đúng mã tuần T{w:02d}')
    # Accept both updated agency workbooks and older agency workbooks that are
    # missing newly proposed metrics. Match by code in column A, not by row:
    # adding a metric must never force agencies to retype historical weekly cells.
    allowed=dict(permitted)
    found=set();entries=[]
    row_keys=sorted(((int(k[1:]),str(v).strip()) for k,v in cells.items()
                    if re.fullmatch(r'A[1-9][0-9]*',k) and int(k[1:])>=8 and int(k[1:])<=1500),
                    key=lambda x:x[0])
    for row,metric in row_keys:
        if metric not in allowed:
            if metric in METRICS:
                raise HTTPException(403,f'Mã {metric} thuộc đơn vị khác hoặc không được nhập trực tiếp')
            # Free-form note/footer is allowed only if the row has zero week data.
            for week in range(1,53):
                x=5+week;col=''
                while x:x,r=divmod(x-1,26);col=chr(65+r)+col
                if cells.get(f'{col}{row}') not in (None,''):
                    raise HTTPException(422,f'Ô A{row}: mã chỉ tiêu không có trong danh mục. Hãy tải biểu mới.')
            continue
        if metric in found:raise HTTPException(422,f'Mã {metric} xuất hiện nhiều lần trong file')
        found.add(metric)
        meta=allowed[metric]
        for week in range(1,53):
            x=5+week;col=''
            while x:x,r=divmod(x-1,26);col=chr(65+r)+col
            value=cells.get(f'{col}{row}')
            if value is None or str(value).strip()=='':continue
            if f'{col}{row}' in cells.get('__FORMULAS__',[]):raise HTTPException(422,f'{metric} – tuần {week}: không được nhập công thức vào ô tuần')
            val=str(value).strip()
            if len(val)>120:raise HTTPException(422,f'{metric} – tuần {week}: dữ liệu quá dài')
            if meta['rule']!='TRẠNG THÁI':
                try:
                    n=Decimal(val.replace(',','.'))
                    if not n.is_finite() or abs(n)>10**13:raise ValueError()
                    if meta['category'] in ('village','party','staff','meeting') and (n<0 or n!=n.to_integral_value()):raise ValueError()
                    if meta.get('unit')=='%' and not (0<=n<=100):raise ValueError()
                    val=str(n)
                except (ValueError,InvalidOperation):
                    raise HTTPException(422,f'{metric} – tuần {week}: số không hợp lệ')
            entries.append((week,metric,val))
    if not found:raise HTTPException(422,'Không có mã chỉ tiêu hợp lệ trong file Excel')
    missing_codes=[m for m in allowed if m not in found]
    if not entries:
        raise HTTPException(422,'File chưa có dữ liệu nào trong các ô tuần')
    old=db.scalars(select(Entry).where(Entry.year==year,Entry.agency==code)).all()
    old_map={(r.week,r.code):r for r in old}
    reports={r.week:r for r in db.scalars(select(Report).where(Report.year==year,Report.agency==code)).all()}
    changed=[];conflicts=[];blocked=[];unchanged=0
    for week,metric,value in entries:
        prior=old_map.get((week,metric))
        if prior and prior.value==value:
            unchanged+=1;continue
        report=reports.get(week)
        if report and report.status in ('submitted','approved') and u.role!='admin':
            blocked.append(f'T{week:02d} ({report.status})')
        if prior:conflicts.append({'week':week,'code':metric,'old':prior.value,'new':value})
        changed.append((week,metric,value))
    if blocked:
        raise HTTPException(409,'Các tuần đã gửi/duyệt bị khóa: '+', '.join(sorted(set(blocked))[:10])+'. Liên hệ quản trị để mở lại')
    state={'entries':[(w,c,old_map[(w,c)].value if (w,c) in old_map else None) for w,c,_ in entries],
           'reports':[(w,reports[w].status if w in reports else None) for w in sorted({w for w,_,_ in entries})]}
    digest=excel_preview_token(u,raw,state)
    preview={'ok':True,'agency':code,'year':year,'total_nonblank_cells':len(entries),'unchanged_cells':unchanged,
             'changed_cells':len(changed),'overwrite_cells':len(conflicts),
             'affected_weeks':sorted(set(w for w,_,_ in changed)),
             'sample_conflicts':conflicts[:8], 'preview_token':digest,
             'publication':'approved' if u.role=='admin' else 'submitted',
             'missing_codes':len(missing_codes), 'missing_code_examples':missing_codes[:6]}
    action=str(form.get('action','preview'))
    if action=='preview':return preview
    if action!='commit':raise HTTPException(422,'Thao tác không hợp lệ')
    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Chưa xác nhận nạp dữ liệu')
    require_preview_token(form,digest)
    if not changed:return {**preview,'message':'File không có số liệu mới; dữ liệu đã có được giữ nguyên.'}
    now=datetime.now(timezone.utc)
    for week,metric,value in changed:
        prior=old_map.get((week,metric))
        if prior:
            prior.value=value;prior.modified_at=now;prior.modified_by=u.id;prior.note='Cập nhật từ Excel của đơn vị'
        else:
            db.add(Entry(year=year,week=week,agency=code,code=metric,value=value,
                         note='Nạp Excel của đơn vị',modified_by=u.id))
    for week in sorted(set(w for w,_,_ in changed)):
        report=reports.get(week)
        if not report:
            report=Report(year=year,week=week,agency=code)
            db.add(report)
        if u.role=='admin':
            report.status='approved';report.reviewed_by=u.id;report.reviewed_at=now
        else:
            report.status='submitted';report.reviewed_by=None;report.reviewed_at=None
        report.submitted_at=now;report.note='Nạp Excel đơn vị'
    add_audit(db,u.username,'Nạp Excel đơn vị',f'{code} {year}, file {file.filename[:60]}, {len(changed)} ô, {len(set(w for w,_,_ in changed))} tuần, ghi đè {len(conflicts)}')
    db.commit()
    return {**preview,'message':('Đã nạp và công bố số liệu' if u.role=='admin' else 'Đã nạp thành công; đang chờ Văn phòng duyệt')}

@app.post('/api/import-xlsx')
async def import_xlsx(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db)
    from .excel_io import read_xlsx
    form=await request.form();file=form.get('file')
    if not file or not getattr(file,'filename','').lower().endswith('.xlsx'):raise HTTPException(422,'Hãy chọn file .xlsx theo mẫu Bình Minh')
    raw=await file.read(10*1024*1024+1)
    try:book=read_xlsx(raw)
    except Exception as ex:raise HTTPException(422,str(ex))
    base=book.get('Chỉ tiêu cơ bản') or {}
    if not base:raise HTTPException(422,'Không tìm thấy sheet Chỉ tiêu cơ bản')
    try:year=int(float(base.get('K95','')));week=int(float(base.get('K94','')))
    except ValueError:raise HTTPException(422,'Chưa chọn năm ở K95 hoặc tuần chốt tại K94')
    checked_period(year,week)
    from .core import WEEKS
    all_entries=[];targets=[]
    for i,m in enumerate(META['indicators'],start=2):
        if base.get(f'A{i}')!=m['id']:raise HTTPException(422,f'Sai thứ tự mã chỉ tiêu tại A{i}: cần {m["id"]}')
        code=m['id'];agency=METRICS[code]['agency_code']
        if base.get(f'F{i}'):
            targets.append((code,base[f'F{i}']))
        for weekcol in WEEKS:
            value=base.get(f'{weekcol["col"]}{i}')
            if value is not None:all_entries.append((agency,weekcol['week'],code,value))
    for i,m in enumerate(META['general'],start=2):
        code=m['id'];value=(book.get('Thông tin chung') or {}).get(f'D{i}')
        if value and code not in ('TT002','TT003','TT004','TT005','TT006','TT009','TT014','TT015'):
            all_entries.append((METRICS[code]['agency_code'],week,code,value))
    # Detailed sheets are a snapshot at the selected week, not 52 separate entries.
    detail=[('Dân cư 11 thôn','villages','DAN',[('C','households'),('D','population'),('E','poor'),('F','nearPoor'),('G','minorityHouseholds'),('H','minorityPopulation'),('I','policyHouseholds')]),
            ('Tổ chức Đảng','organizations','DANG',[('D','official'),('E','probationary')]),
            ('Nhân sự cơ quan','staff','NS',[('D','cadres'),('E','civil'),('F','public'),('G','other'),('I','quota')])]
    for sheet,group,prefix,fields in detail:
        cells=book.get(sheet) or {}
        for idx,item in enumerate(ROSTER[group],start=2):
            if cells.get(f'A{idx}')!=item['id']:raise HTTPException(422,f'{sheet}!A{idx}: mã đơn vị không đúng')
            for col,field in fields:
                value=cells.get(f'{col}{idx}')
                if value is not None:
                    code=f'{prefix}:{item["id"]}:{field}';all_entries.append((METRICS[code]['agency_code'],week,code,value))
    # Meetings sheet is year-to-date; subtract earlier entered totals, so it does not double count.
    conf=book.get('Hội nghị BTV BCH') or {}
    for line,typ in ((2,'btv'),(3,'bch')):
        for col,field in [('C','regular'),('D','extra')]:
            value=conf.get(f'{col}{line}')
            if value is not None:
                code=f'HN:{typ}:{field}';all_entries.append(('VPDU',week,code,value))
    # Admin-only aggregate upload: preview then explicit confirm; the admin's
    # successful commit publishes immediately, whereas editor uploads still wait.
    groups={(a,w) for a,w,_,_ in all_entries}
    from decimal import Decimal
    validated=[]
    for agency,w,code,val in all_entries:
        m=METRICS[code];txt=str(val).strip()
        if m['rule']!='TRẠNG THÁI':
            try:
                num=Decimal(txt.replace(',','.'))
                if not num.is_finite() or abs(num)>10**13:raise ValueError()
                if m['category'] in ('village','party','staff','meeting') and (num<0 or num!=num.to_integral_value()):raise ValueError()
                if m['unit']=='%' and (num<0 or num>100):raise ValueError()
                # meeting from Excel cumulative: convert to this week's increment
                if code.startswith('HN:'):
                    previous=db.scalars(select(Entry).where(Entry.year==year,Entry.week<week,Entry.agency==agency,Entry.code==code)).all()
                    old=sum(Decimal(e.value) for e in previous)
                    num-=old
                    if num<0:raise HTTPException(422,f'{code}: tổng hội nghị hiện nhỏ hơn lũy kế đã nhập trước đó')
                txt=str(num)
            except HTTPException:raise
            except Exception:raise HTTPException(422,f'{code}, tuần {w}: số không hợp lệ')
        validated.append((agency,w,code,txt))
    existing=db.scalars(select(Entry).where(Entry.year==year)).all()
    old_map={(e.agency,e.week,e.code):e for e in existing}
    changes=[(a,w,c,v) for a,w,c,v in validated if (a,w,c) not in old_map or old_map[(a,w,c)].value!=v]
    overwrites=[(a,w,c) for a,w,c,v in changes if (a,w,c) in old_map]
    existing_targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()}
    target_changes=[(code,txt) for code,txt in targets if str(txt).strip() and existing_targets.get(code)!=str(txt).strip()]
    action=str(form.get('action','preview'))
    state={'entries':[(a,w,c,old_map[(a,w,c)].value if (a,w,c) in old_map else None) for a,w,c,_ in validated],
           'reports':[(a,w,(getreport(db,year,w,a).status if getreport(db,year,w,a) else None)) for a,w in sorted(groups)],
           'targets':[(c,existing_targets.get(c)) for c,_ in targets]}
    digest=excel_preview_token(u,raw,state)
    preview={'ok':True,'year':year,'week':week,'cells':len(validated),'reports':len(groups),
             'changed_cells':len(changes),'overwrite_cells':len(overwrites),
             'targets_changed':len(target_changes),'preview_token':digest,'affected_weeks':sorted(set(w for _,w,_,_ in changes))}
    if action=='preview':return preview
    if action!='commit':raise HTTPException(422,'Thao tác không hợp lệ')
    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Cần xác nhận công bố số liệu từ Excel')
    require_preview_token(form,digest)
    for agency,w,code,txt in changes:
        old=old_map.get((agency,w,code))
        if old:
            old.value=txt;old.modified_by=u.id;old.modified_at=datetime.now(timezone.utc)
        else:db.add(Entry(year=year,week=w,agency=agency,code=code,value=txt,note='Quản trị nạp Excel tổng hợp',modified_by=u.id))
    for code,txt in target_changes:
        try:value=str(Decimal(str(txt)))
        except:raise HTTPException(422,f'{code}: chỉ tiêu kế hoạch không hợp lệ')
        t=db.scalar(select(Target).where(Target.year==year,Target.code==code))
        if t:t.value=value
        else:db.add(Target(year=year,code=code,value=value))
    now=datetime.now(timezone.utc)
    # All periods with values in the confirmed import are made public by admin.
    for agency,w in groups:
        report=getreport(db,year,w,agency)
        if not report:
            report=Report(year=year,week=w,agency=agency)
            db.add(report)
        report.status='approved';report.submitted_at=now;report.reviewed_at=now;report.reviewed_by=u.id
        report.note='Quản trị nạp và công bố từ Excel tổng hợp'
    add_audit(db,u.username,'Quản trị nạp/công bố Excel tổng hợp',f'{year}: {len(changes)} ô thay đổi, {len(groups)} kỳ/đơn vị, {len(overwrites)} ô ghi đè, {len(target_changes)} chỉ tiêu kế hoạch')
    db.commit()
    return {**preview,'message':f'Đã cập nhật và công bố {len(changes)} ô; {len(groups)} kỳ/đơn vị được duyệt trên Dashboard.'}


@app.get('/chi-tiet-co-quan')
def agency_details_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/agency_details.html')

@app.get('/api/chi-tiet-co-quan')
def agency_details(request:Request,year:int=2026,week:int=52,agency:str='',db=Depends(getdb)):
    u=auth(request,db);checked_period(year,week)
    if u.role=='editor':
        agency=u.agency
    elif agency and agency not in AGENCY_NAME:
        raise HTTPException(422,'Đơn vị không có trong danh mục')
    assigned=[(k,v) for k,v in METRICS.items()
              if v['agency_code'] in ([agency] if agency else AGENCY_NAME.keys()) and k not in DERIVED_CODES
              and v.get('category') not in ('village','party','staff','meeting')]
    want={k for k,_ in assigned}
    approved=db.scalars(select(Report).where(Report.year==year,Report.week<=week,Report.status=='approved')).all()
    ok={(r.week,r.agency) for r in approved}
    rows=db.scalars(select(Entry).where(Entry.year==year,Entry.week<=week)).all()
    series=defaultdict(list)
    for x in rows:
        if x.code in want and (x.week,x.agency) in ok and METRICS[x.code]['agency_code']==x.agency:
            series[x.code].append((x.week,x.value))
    results=[]
    for code,m in assigned:
        vals=sorted(series.get(code,[]))
        amount=calc_series(vals,m['rule'],week)
        results.append({'code':code,'name':m['name'],'agency':m['agency_code'],
           'agency_name':AGENCY_NAME[m['agency_code']],'group':metric_group(m),
           'rule':m['rule'],'unit':m.get('unit',''),'actual':amount,
           'last_week':vals[-1][0] if vals else None,
           'status':m.get('status','Đang theo dõi')})
    return {'year':year,'week':week,'rows':results,
       'agencies':[{'code':k,'name':v} for k,v in AGENCY_NAME.items()] if u.role!='editor' else [{'code':u.agency,'name':AGENCY_NAME[u.agency]}]}

@app.get('/nhat-ky')
def audit_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role!='admin':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/audit.html')

@app.get('/tai-mau-excel')
def download_excel(request:Request,db=Depends(getdb)):
    auth(request,db)
    path=ROOT.parent/'MAU_EXCEL_BINH_MINH_52_TUAN.xlsx'
    if not path.exists():raise HTTPException(404,'Chưa có biểu Excel kèm theo')
    return FileResponse(path,filename='MAU_EXCEL_BINH_MINH_52_TUAN.xlsx',media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.post('/api/users/toggle')
async def toggle_user(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db)
    p=await request.json()
    try:target_id=int(p.get('user_id',0))
    except (TypeError,ValueError):raise HTTPException(422)
    item=db.get(User,target_id)
    if not item or item.role=='admin':raise HTTPException(403,'Chỉ được khóa hoặc mở tài khoản cơ quan và chỉ xem')
    item.active=not item.active
    item.session_rev+=1
    add_audit(db,u.username,'Kích hoạt tài khoản' if item.active else 'Khóa tài khoản',item.username)
    db.commit()
    return {'ok':True,'active':item.active}
