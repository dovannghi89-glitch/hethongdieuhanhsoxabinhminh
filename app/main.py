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
from sqlalchemy.exc import IntegrityError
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
class EntryChange(Base):
    """Durable revision ledger. Deletions remain recoverable from this table."""
    __tablename__='entry_changes'
    id=Column(Integer,primary_key=True)
    year=Column(Integer,nullable=False,index=True)
    week=Column(Integer,nullable=False)
    agency=Column(String(30),nullable=False)
    code=Column(String(100),nullable=False)
    actor=Column(String(100),nullable=False)
    action=Column(String(24),nullable=False)
    reason=Column(String(500),nullable=False)
    before_value=Column(String(120),nullable=True)
    before_note=Column(String(500),nullable=True)
    after_value=Column(String(120),nullable=True)
    after_note=Column(String(500),nullable=True)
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

PRESENTATION_SLIDES=('overview','party','economy','social','security','weekly','alerts','calendar','tasks32')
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
    if not isinstance(slides,list) or not 1<=len(slides)<=len(PRESENTATION_SLIDES) or len(set(str(x) for x in slides))!=len(slides) or not all(type(x) is str and x in PRESENTATION_SLIDES for x in slides):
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
    with SessionLocal() as db:
        if db.scalar(select(Entry.id).where(Entry.agency=='ADMIN',Entry.code.like('DAN:%')).limit(1)) is not None:
            raise RuntimeError('Cần chạy công cụ migrate_v3 trên bản sao đã sao lưu trước khi khởi động V3.')
    seed_admin()

@asynccontextmanager
async def lifespan(app):
    setup()
    yield

app=FastAPI(title='Hệ thống điều hành số Đảng ủy xã Bình Minh',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=HOSTS)
app.add_middleware(SessionMiddleware,secret_key=SESSION_KEY,session_cookie='binhminh_session',same_site='lax',https_only=PRODUCTION,max_age=12*3600)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')

@app.get('/favicon.ico',include_in_schema=False)
def favicon():
    return FileResponse(ROOT/'static/co_dang.png',media_type='image/png',headers={'Cache-Control':'public, max-age=86400'})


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

def entry_state_token(user,year,week,agency,code,entry,report,latest_revision=None):
    """Bind an administrator's edit to the exact row and publication state seen."""
    state=[user.id,year,week,agency,code,
           entry.id if entry else None, entry.value if entry else None,
           entry.note if entry else None,
           entry.modified_at.isoformat() if entry and entry.modified_at else None,
           report.status if report else None,latest_revision.id if latest_revision else None]
    raw=json.dumps(state,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    return hmac.new(SESSION_KEY.encode('utf-8'),raw,hashlib.sha256).hexdigest()


def latest_change(db,year,week,agency,code):
    return db.scalar(select(EntryChange).where(EntryChange.year==year,
                     EntryChange.week==week,EntryChange.agency==agency,
                     EntryChange.code==code).order_by(EntryChange.id.desc()).limit(1))


def save_entry_change(db,u,year,week,agency,code,action,reason,before_value,
                      before_note,after_value,after_note):
    db.add(EntryChange(year=year,week=week,agency=agency,code=code,
                       actor=u.username,action=action,reason=reason[:500],
                       before_value=before_value,before_note=before_note,
                       after_value=after_value,after_note=after_note))


def validated_metric_value(meta,raw):
    from decimal import Decimal, InvalidOperation
    if raw is None:raise HTTPException(422,'Phải nhập giá trị mới, hoặc chọn Xóa số liệu')
    if not isinstance(raw,(int,float,str)) or isinstance(raw,bool):
        raise HTTPException(422,'Giá trị không hợp lệ')
    value=str(raw).strip()
    if not value or len(value)>120:raise HTTPException(422,'Giá trị không được để trống hoặc dài hơn 120 ký tự')
    if meta['rule']!='TRẠNG THÁI':
        try:
            num=Decimal(value.replace(',','.'))
            if not num.is_finite() or abs(num)>10**13:raise ValueError()
            if meta['category'] in ('village','party','staff','meeting') and (num<0 or num!=num.to_integral_value()):raise ValueError()
            if meta.get('unit')=='%' and not (0<=num<=100):raise ValueError()
            value=str(num)
        except (InvalidOperation,ValueError):
            raise HTTPException(422,'Chỉ tiêu phải là số hợp lệ; kiểm tra đơn vị tính, tỷ lệ và dữ liệu đếm')
    return value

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
    if agency not in AGENCY_NAME:raise HTTPException(422,'Đầu mối không tồn tại')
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
    # Exact legacy username first; lowercase fallback for agency accounts.
    exact=db.scalar(select(User).where(User.username==name))
    if exact is None: name=name.lower()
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
    return {'agency':agency,'agencies':[{'code':a,'name':b} for a,b,_ in AGENCIES] if u.role=='admin' else [{'code':u.agency,'name':AGENCY_NAME[u.agency]}], 'metrics':[{k:m.get(k) for k in ('id','name','unit','rule','category','group','status')} for m in METRICS.values() if m['agency_code']==agency and m['id'] not in DERIVED_CODES], 'years':YEARS}

@app.get('/api/entries')
def entries(request:Request,year:int,week:int,agency:str='',input_mode:str='legacy',db=Depends(getdb)):
    u=auth(request,db);checked_period(year,week)
    agency=managed_agency(u,agency or (u.agency if u.role!='admin' else 'VPDU'))
    rows=db.scalars(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==agency)).all()
    report=getreport(db,year,week,agency)
    values={r.code:{'value':r.value,'note':r.note} for r in rows}
    if input_mode=='cumulative':
        from .cumulative33 import cumulative_values
        all_rows=db.scalars(select(Entry).where(Entry.year==year,Entry.agency==agency,Entry.week<=week)).all()
        stored={(r.week,r.code):r.value for r in all_rows}
        for code,item in values.items():
            if METRICS.get(code,{}).get('rule')=='PHÁT SINH':
                item['value']=str(cumulative_values(stored,code)[week])
    elif input_mode!='legacy':raise HTTPException(422,'Chế độ nhập không hợp lệ')
    return {'status':report.status if report else 'draft','review_note':report.note if report else '', 'entries':values}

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
    mode=payload.get('input_mode','legacy')
    if mode not in ('legacy','cumulative'):raise HTTPException(422,'Chế độ nhập không hợp lệ')
    if mode=='cumulative':
        from .cumulative33 import convert
        stored={(e.week,e.code):e.value for e in db.scalars(select(Entry).where(Entry.year==year,Entry.agency==agency)).all()}
        for item in items:
            if not isinstance(item,dict):raise HTTPException(422,'Dữ liệu không hợp lệ')
            code=str(item.get('code',''));m=METRICS.get(code)
            if not m or m['agency_code']!=agency or code in DERIVED_CODES:raise HTTPException(403,'Mã chỉ tiêu không thuộc đơn vị')
            raw=item.get('value')
            if raw is None or not str(raw).strip():continue
            if m['rule']=='PHÁT SINH':
                try:
                    item['value']=convert([(week,code,str(raw).strip().replace(',','.'))],stored,METRICS,[week])[0][2]
                except (ValueError,ArithmeticError) as exc:raise HTTPException(422,str(exc))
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
        if mode=='cumulative' and not value:continue
        before_value=rec.value if rec else None
        before_note=rec.note if rec else None
        after_value=value or None
        after_note=note if value else None
        if (before_value,before_note)!=(after_value,after_note) and (rec or value):
            save_entry_change(db,u,year,week,agency,code,'manual',
                              'Chỉnh sửa trên trang nhập liệu 52 tuần',
                              before_value,before_note,after_value,after_note)
        if not value:
            if rec and mode=='legacy':db.delete(rec)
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
    return {'rows':[{'agency':code,'name':name,'status':by[code].status if code in by else 'missing','submitted_at':by[code].submitted_at.isoformat() if code in by and by[code].submitted_at else None,'note':by[code].note if code in by else '', 'count':len(db.scalars(select(Entry).where(Entry.year==year,Entry.week==week,Entry.agency==code)).all())} for code,name in [(a,b) for a,b,_ in AGENCIES]]}

@app.post('/api/review')
async def review(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    year=int(p.get('year',0));week=int(p.get('week',0));checked_period(year,week)
    agency=str(p.get('agency',''));action=str(p.get('action',''))
    if agency not in AGENCY_NAME:raise HTTPException(422,'Sai cơ quan')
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
    all_reports=db.scalars(select(Report).where(Report.year==year,Report.status=='approved',Report.agency.in_(list(AGENCY_NAME)))).all()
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
    approved=db.scalars(select(Report).where(Report.status=='approved',Report.agency.in_(list(AGENCY_NAME)))).all()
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
    u=admin(request,db);approved=db.scalars(select(Report).where(Report.status=='approved',Report.agency.in_(list(AGENCY_NAME)))).all();key={(r.year,r.week,r.agency) for r in approved}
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
    if u.role not in ('admin','editor','viewer'):return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/plans33.html')

@app.get('/api/targets')
def target_data(request:Request,year:int,db=Depends(getdb)):
    admin(request,db)
    if year not in YEARS:raise HTTPException(422,'Năm ngoài giai đoạn 2025–2030')
    rows=db.scalars(select(Target).where(Target.year==year)).all()
    return {'indicators':[{'id':m['id'],'name':m['name'],'unit':m['unit'],'agency':m['agency']} for m in META['indicators']],'values':{x.code:x.value for x in rows}}

@app.post('/api/targets')
async def save_targets(request:Request,db=Depends(getdb)):
    verify_csrf(request);admin(request,db)
    raise HTTPException(409,'Hãy cập nhật kế hoạch tại trang Chỉ tiêu kế hoạch năm V3.3 để lưu lịch sử.')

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
def agency_template(request:Request,agency:str='',year:int=2026,include_data:bool=False,db=Depends(getdb)):
    u=auth(request,db)
    code=managed_agency(u,agency or (u.agency if u.role!='admin' else 'VPDU'))
    plans33.year_check(year)
    path=ROOT.parent/'agency_templates'/f'BINH_MINH_{code}_52_TUAN_2025_2030.xlsx'
    if not path.exists():raise HTTPException(404,'Chưa có biểu Excel cho đơn vị này')
    targets={}
    entries={}
    if include_data:
        targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()
                 if plans33.eligible(t.code,METRICS.get(t.code)) and METRICS[t.code]['agency_code']==code}
        entries={(e.week,e.code):e.value for e in db.scalars(select(Entry).where(Entry.year==year,Entry.agency==code)).all()}
    try:
        output=plans33_excel.make_workbook(path,code,year,METRICS,targets,entries,plans33.eligible)
    except ValueError as exc:raise HTTPException(422,str(exc))
    filename=f'BINH_MINH_{code}_{year}_V33'+('_DU_LIEU' if include_data else '_TRONG')+'.xlsx'
    return StreamingResponse(output,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition':f'attachment; filename="{filename}"'})

@app.get('/api/excel-agencies')
def excel_agencies(request:Request,db=Depends(getdb)):
    u=auth(request,db)
    if u.role=='viewer':raise HTTPException(403,'Tài khoản chỉ xem')
    entries=[{'code':code,'name':name} for code,name,_ in AGENCIES]
    return {'agencies':entries if u.role=='admin' else [e for e in entries if e['code']==u.agency],
            'role':u.role,'agency':u.agency,'years':YEARS}


def v21_weeks(scope, index):
    from .core import WEEKS
    limits={'all':1,'year':1,'week':52,'month':12,'quarter':4}
    if scope not in limits or type(index)!=int or not 1<=index<=limits[scope]:
        raise HTTPException(422,'Kỳ báo cáo không hợp lệ')
    return [int(w['week']) for w in WEEKS if scope in ('all','year') or int(w[scope])==index]

def v21_import_weeks(form):
    try:index=int(form.get('period_index','1'))
    except (ValueError,TypeError):raise HTTPException(422,'Kỳ không hợp lệ')
    return v21_weeks(str(form.get('period','all')),index)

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
    found=set();entries=[];plan_inputs={}
    plan_col=plans33_excel.plan_column(cells)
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
        if plan_col:
            addr=f'{plan_col}{row}'
            if addr in cells.get('__FORMULAS__',[]):raise HTTPException(422,f'{metric}: không nhập công thức vào kế hoạch')
            raw_plan=cells.get(addr)
            if raw_plan is not None and str(raw_plan).strip():
                if not plans33.eligible(metric,meta):raise HTTPException(422,f'{metric}: không hỗ trợ kế hoạch')
                try:plan_inputs[metric]=plans33.plan_value(raw_plan,meta.get('unit',''))
                except ValueError:raise HTTPException(422,f'{metric}: kế hoạch không hợp lệ')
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
    selected_weeks=v21_import_weeks(form)
    entries=[e for e in entries if e[0] in selected_weeks]
    if not found:raise HTTPException(422,'Không có mã chỉ tiêu hợp lệ trong file Excel')
    missing_codes=[m for m in allowed if m not in found]
    if not entries and not plan_inputs:
        raise HTTPException(422,'File chưa có số liệu tuần hoặc kế hoạch năm')
    prior_targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()}
    plan_changes=[{'code':c,'old':prior_targets.get(c),'new':v} for c,v in plan_inputs.items()
                  if prior_targets.get(c)!=v]
    old=db.scalars(select(Entry).where(Entry.year==year,Entry.agency==code)).all()
    old_map={(r.week,r.code):r for r in old}
    from .cumulative33 import cumulative_input, convert
    try:
        is_cumulative=cumulative_input(cells)
        if is_cumulative:
            entries=convert(entries,{k:v.value for k,v in old_map.items()},allowed,selected_weeks)
    except (ValueError,ArithmeticError) as exc:
        raise HTTPException(422,str(exc))
    reports={r.week:r for r in db.scalars(select(Report).where(Report.year==year,Report.agency==code)).all()}
    changed=[];conflicts=[];blocked=[];unchanged=0
    for week,metric,value in entries:
        prior=old_map.get((week,metric))
        same=prior is not None and prior.value==value
        if prior is not None and not same and allowed[metric]['rule']!='TRẠNG THÁI':
            try:same=Decimal(prior.value)==Decimal(value)
            except InvalidOperation:pass
        if same:
            unchanged+=1;continue
        report=reports.get(week)
        if report and report.status in ('submitted','approved') and u.role!='admin':
            blocked.append(f'T{week:02d} ({report.status})')
        if prior:conflicts.append({'week':week,'code':metric,'old':prior.value,'new':value})
        changed.append((week,metric,value))
    if blocked:
        raise HTTPException(409,'Các tuần đã gửi/duyệt bị khóa: '+', '.join(sorted(set(blocked))[:10])+'. Liên hệ quản trị để mở lại')
    state={'input_mode':'cumulative' if is_cumulative else 'legacy_delta','cumulative_base':[(w,c,r.value) for (w,c),r in sorted(old_map.items()) if is_cumulative and c in {e[1] for e in entries}],'selected_weeks':selected_weeks,'entries':[(w,c,old_map[(w,c)].value if (w,c) in old_map else None,
                       old_map[(w,c)].note if (w,c) in old_map else None,
                       old_map[(w,c)].modified_at.isoformat() if (w,c) in old_map and old_map[(w,c)].modified_at else None)
                      for w,c,_ in entries],
           'reports':[(w,reports[w].status if w in reports else None) for w in sorted({w for w,_,_ in entries})],
           'plans':[(c,prior_targets.get(c)) for c in sorted(plan_inputs)]}
    digest=excel_preview_token(u,raw,state)
    preview={'ok':True,'agency':code,'year':year,'total_nonblank_cells':len(entries),'unchanged_cells':unchanged,
             'changed_cells':len(changed),'overwrite_cells':len(conflicts),
             'affected_weeks':sorted(set(w for w,_,_ in changed)),
             'sample_conflicts':conflicts[:8], 'preview_token':digest,
             'publication':'approved' if u.role=='admin' else 'submitted',
             'missing_codes':len(missing_codes), 'missing_code_examples':missing_codes[:6],
             'targets_changed':len(plan_changes),'target_conflicts':plan_changes,'input_mode':'cumulative' if is_cumulative else 'legacy_delta'}
    action=str(form.get('action','preview'))
    if action=='preview':return preview
    if action!='commit':raise HTTPException(422,'Thao tác không hợp lệ')
    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Chưa xác nhận nạp dữ liệu')
    require_preview_token(form,digest)
    if not changed and not plan_changes:return {**preview,'message':'File không có số liệu mới; dữ liệu đã có được giữ nguyên.'}
    if plan_changes and str(form.get('confirm_plans',''))!='yes':raise HTTPException(422,'Cần xác nhận cập nhật kế hoạch năm')
    for change in plan_changes:
        plans33.apply_target(db,u,year,change['code'],change['new'],change['old'])
    now=datetime.now(timezone.utc)
    for week,metric,value in changed:
        prior=old_map.get((week,metric))
        previous_value=prior.value if prior else None
        previous_note=prior.note if prior else None
        new_note='Cập nhật từ Excel của đơn vị' if prior else 'Nạp Excel của đơn vị'
        save_entry_change(db,u,year,week,code,metric,'excel',
                          'Nạp biểu Excel của đơn vị: '+str(file.filename or '')[:180],
                          previous_value,previous_note,value,new_note)
        if prior:
            prior.value=value;prior.modified_at=now;prior.modified_by=u.id;prior.note=new_note
        else:
            db.add(Entry(year=year,week=week,agency=code,code=metric,value=value,
                         note=new_note,modified_by=u.id))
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
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Dữ liệu vừa thay đổi, kiểm tra lại file')
    message=('Đã cập nhật kế hoạch năm' if not changed else 'Đã nạp và công bố số liệu' if u.role=='admin' else 'Đã nạp số liệu; đang chờ Văn phòng duyệt')
    return {**preview,'message':message}

@app.post('/api/import-xlsx')
async def import_xlsx(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db)
    from .excel_io import read_xlsx
    form=await request.form();file=form.get('file')
    if not file or not getattr(file,'filename','').lower().endswith('.xlsx'):raise HTTPException(422,'Hãy chọn file .xlsx theo mẫu Bình Minh')
    raw=await file.read(10*1024*1024+1)
    try:book=read_xlsx(raw)
    except Exception as ex:raise HTTPException(422,str(ex))
    is_v3='TONG_HOP_QUAN_TRI' in book
    is_cumulative=False
    if is_v3:
        from .v3_helpers import aggregate_rows, aggregate_targets, aggregate_mode
        sheet=book['TONG_HOP_QUAN_TRI']
        year,all_entries=aggregate_rows(sheet)
        is_cumulative=aggregate_mode(sheet)
        selected_weeks=v21_import_weeks(form)
        week=max(selected_weeks);targets=aggregate_targets(sheet)
    else:
        base=book.get('Chỉ tiêu cơ bản') or {}
        if not base:raise HTTPException(422,'Không tìm thấy sheet Chỉ tiêu cơ bản')
        try:year=int(float(base.get('K95','')));week=int(float(base.get('K94','')))
        except ValueError:raise HTTPException(422,'Chưa chọn năm ở K95 hoặc tuần chốt tại K94')
        checked_period(year,week)
        from .core import WEEKS
        selected_weeks=v21_import_weeks(form)
        all_entries=[];targets=[]
        for i,m in enumerate(META['indicators'],start=2):
            if not base.get(f'A{i}'):
                if any(base.get(f'{w["col"]}{i}') is not None for w in WEEKS):raise HTTPException(422,f'Thiếu mã tại A{i}')
                continue
            if base.get(f'A{i}')!=m['id']:raise HTTPException(422,f'Sai thứ tự mã chỉ tiêu tại A{i}: cần {m["id"]}')
            code=m['id'];agency=METRICS[code]['agency_code']
            if str(form.get('period','all'))=='all' and base.get(f'F{i}'):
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
            if not cells:continue
            for idx,item in enumerate(ROSTER[group],start=2):
                if not cells.get(f'A{idx}'):
                    if any(cells.get(f'{col}{idx}') is not None for col,_ in fields):raise HTTPException(422,f'{sheet}!A{idx}: thiếu mã')
                    continue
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
    all_entries=[e for e in all_entries if e[1] in selected_weeks and str(e[3]).strip()!='']
    if is_v3 and not all_entries and not targets:raise HTTPException(422,'Không có dữ liệu trong kỳ đã chọn')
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
                if code.startswith('HN:') and not is_v3:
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
    if is_cumulative:
        from .cumulative33 import convert
        converted=[]
        try:
            for agency in sorted({a for a,_,_,_ in validated}):
                rows=convert([(w,c,v) for a,w,c,v in validated if a==agency],
                             {(w,c):e.value for (a,w,c),e in old_map.items() if a==agency},
                             METRICS,selected_weeks)
                converted.extend((agency,w,c,v) for w,c,v in rows)
        except (ValueError,ArithmeticError) as exc:raise HTTPException(422,str(exc))
        validated=converted
    def differs(a,w,c,v):
        old=old_map.get((a,w,c))
        if old is None:return True
        if METRICS[c]['rule']=='TRẠNG THÁI':return old.value!=v
        try:return Decimal(old.value)!=Decimal(v)
        except ArithmeticError:return old.value!=v
    changes=[(a,w,c,v) for a,w,c,v in validated if differs(a,w,c,v)]
    overwrites=[(a,w,c) for a,w,c,v in changes if (a,w,c) in old_map]
    existing_targets={t.code:t.value for t in db.scalars(select(Target).where(Target.year==year)).all()}
    target_changes=[(code,txt) for code,txt in targets if str(txt).strip() and existing_targets.get(code)!=str(txt).strip()]
    for code,txt in target_changes:
        m=METRICS.get(code)
        if not plans33.eligible(code,m):raise HTTPException(422,f'{code}: chỉ tiêu không hỗ trợ kế hoạch')
        try:plans33.plan_value(txt,m.get('unit',''))
        except ValueError:raise HTTPException(422,f'{code}: kế hoạch không hợp lệ')
    action=str(form.get('action','preview'))
    state={'input_mode':'cumulative' if is_cumulative else 'legacy','cumulative_base':[(a,w,c,e.value) for (a,w,c),e in sorted(old_map.items()) if is_cumulative and (a,c) in {(x[0],x[2]) for x in validated}],'selected_weeks':selected_weeks,'entries':[(a,w,c,old_map[(a,w,c)].value if (a,w,c) in old_map else None,
                       old_map[(a,w,c)].note if (a,w,c) in old_map else None,
                       old_map[(a,w,c)].modified_at.isoformat() if (a,w,c) in old_map and old_map[(a,w,c)].modified_at else None)
                      for a,w,c,_ in validated],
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
        new_note=old.note if old else 'Quản trị nạp Excel tổng hợp'
        save_entry_change(db,u,year,w,agency,code,'excel',
                          'Quản trị nạp Excel tổng hợp: '+str(file.filename or '')[:180],
                          old.value if old else None,old.note if old else None,txt,new_note)
        if old:
            old.value=txt;old.modified_by=u.id;old.modified_at=datetime.now(timezone.utc)
        else:db.add(Entry(year=year,week=w,agency=agency,code=code,value=txt,note=new_note,modified_by=u.id))
    for code,txt in target_changes:
        plans33.apply_target(db,u,year,code,txt,existing_targets.get(code))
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
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Dữ liệu vừa thay đổi, kiểm tra lại file')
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
              and v.get('category') not in ('party','staff','meeting')]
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

# Read-only aggregated education & health panel. Do not expose individual names.
@app.get('/giao-duc-y-te')
def edu_health_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/giao_duc_y_te.html')

@app.get('/api/giao-duc-y-te-tong-hop')
def edu_health_summary(request:Request,year:int=2026,week:int=52,db=Depends(getdb)):
    auth(request,db);checked_period(year,week)
    schools=[('TH_THCS_BINHMINH','Trường TH&THCS Bình Minh','BM.THCSBM',False),
             ('TH_THCS_ANKHUONG','Trường TH&THCS An Khương','BM.THCSAK',False),
             ('MN_BINHMINH','Trường Mầm non Bình Minh','BM.MNBM',True)]
    units=[a for a,_,_,_ in schools]+['TYT_BINHMINH']
    approved=db.scalars(select(Report).where(Report.year==year,Report.week<=week,
                            Report.status=='approved',Report.agency.in_(units))).all()
    ok={(x.week,x.agency) for x in approved}
    raw=db.scalars(select(Entry).where(Entry.year==year,Entry.week<=week,Entry.agency.in_(units))).all()
    series=defaultdict(list)
    for x in raw:
        m=METRICS.get(x.code)
        if m and m['agency_code']==x.agency and (x.week,x.agency) in ok:
            series[x.code].append((x.week,x.value))
    def get(code):
        m=METRICS.get(code)
        if not m:return None
        rows=sorted(series.get(code,[]))
        value=calc_series(rows,m['rule'],week)
        if value is None:return None
        try:return float(value)
        except (ValueError,TypeError):return None
    def total(codes):
        vals=[get(c) for c in codes]
        if any(v is None for v in vals):return None
        return sum(float(v) for v in vals)
    items=[]
    for agency,name,prefix,is_preschool in schools:
        stu=[prefix+f'.HS{i:02d}' for i in range(1,5 if is_preschool else 10)]
        items.append({
            'agency':agency,'name':name,
            'nhan_su':total([prefix+'.NS02',prefix+'.NS03',prefix+'.NS04',prefix+'.HD01',prefix+'.HD02']),
            'vien_chuc':total([prefix+'.NS02',prefix+'.NS03',prefix+'.NS04']),
            'giao_vien':total([prefix+'.NS03',prefix+'.HD01']),
            'giao_vien_hop_dong':get(prefix+'.HD01'),
            'nhan_vien_hop_dong':get(prefix+'.HD02'),
            'hoc_sinh':total(stu),
            'lop':total([prefix+'.LOP01',prefix+'.LOP02']),
            'dang_vien_doi_chieu':total([prefix+'.DANG01',prefix+'.DANG02']),
            'tuan_duyet_cuoi':max((r.week for r in approved if r.agency==agency),default=None)})
    hl='BM.TYT'
    health={
        'agency':'TYT_BINHMINH','name':'Trạm Y tế Bình Minh',
        'nhan_su':total([hl+f'.NS{i:02d}' for i in range(2,8)]+[hl+'.HD01',hl+'.HD02']),
        'vien_chuc':total([hl+f'.NS{i:02d}' for i in range(2,8)]),
        'hop_dong':total([hl+'.HD01',hl+'.HD02']),
        'bac_si':get(hl+'.NS02'),
        'luot_kham_luy_ke':get(hl+'.KCB01'),
        'dang_vien_doi_chieu':total([hl+'.DANG01',hl+'.DANG02']),
        'tuan_duyet_cuoi':max((r.week for r in approved if r.agency=='TYT_BINHMINH'),default=None)}
    def combined(field):
        values=[x[field] for x in items]
        return sum(values) if all(v is not None for v in values) else None
    return {'year':year,'week':week,'schools':items,'health':health,
            'schools_summary':{'so_truong':3,'nhan_su':combined('nhan_su'),
                               'giao_vien':combined('giao_vien'),
                               'hoc_sinh':combined('hoc_sinh'),
                               'vien_chuc':combined('vien_chuc'),
                               'giao_vien_hop_dong':combined('giao_vien_hop_dong')},
            'notes':['Chỉ dùng các kỳ đã duyệt. Ô trống hiển thị chưa đủ dữ liệu, không mặc định bằng 0.',
                     'Giáo viên HĐLĐ là một phần của tổng giáo viên, không cộng hai lần.',
                     'Số đảng viên trường/trạm chỉ dùng đối chiếu với Ban Xây dựng Đảng.',
                     'Biên chế được giao không bao gồm người lao động hợp đồng.']}

# ADMINISTRATOR CORRECTION WORKFLOW: value changes are individually reversible.
# An approved period stays approved; pending reports are never silently published.
@app.get('/quan-ly-du-lieu')
def admin_data_page(request:Request,db=Depends(getdb)):
    u=current(request,db)
    if not u:return RedirectResponse('/dang-nhap',status_code=303)
    if u.role!='admin':return RedirectResponse('/bang-dieu-hanh',status_code=303)
    if u.must_change:return RedirectResponse('/tai-khoan',status_code=303)
    return FileResponse(ROOT/'static/admin_data.html')

@app.get('/api/admin/data-catalog')
def admin_data_catalog(request:Request,agency:str='VPDU',db=Depends(getdb)):
    admin(request,db)
    if agency not in AGENCY_NAME:raise HTTPException(422,'Đơn vị không hợp lệ')
    items=sorted((m for m in METRICS.values() if m['agency_code']==agency
                  and m['id'] not in DERIVED_CODES),
                 key=lambda m:(metric_group(m),m['id']))
    return {'agencies':[{'code':c,'name':name} for c,name,_ in AGENCIES],
            'metrics':[{'code':m['id'],'name':m['name'],'unit':m.get('unit',''),
                        'rule':m['rule'],'group':metric_group(m),
                        'status':m.get('status','')} for m in items], 'years':YEARS}

@app.get('/api/admin/entry')
def admin_data_entry(request:Request,year:int,week:int,agency:str,code:str,db=Depends(getdb)):
    u=admin(request,db);checked_period(year,week)
    metric=METRICS.get(code)
    if (not metric or code in DERIVED_CODES or
        metric['agency_code']!=agency or (agency not in AGENCY_NAME)):
        raise HTTPException(422,'Mã chỉ tiêu không thuộc đơn vị hoặc được hệ thống tự tính')
    entry=db.scalar(select(Entry).where(Entry.year==year,Entry.week==week,
                    Entry.agency==agency,Entry.code==code))
    report=getreport(db,year,week,agency)
    history=db.scalars(select(EntryChange).where(EntryChange.year==year,
                 EntryChange.week==week,EntryChange.agency==agency,
                 EntryChange.code==code).order_by(EntryChange.id.desc()).limit(30)).all()
    return {'metric':{'code':code,'name':metric['name'],'unit':metric.get('unit',''),
                     'rule':metric['rule'],'status':metric.get('status','')},
            'entry':{'value':entry.value,'note':entry.note} if entry else None,
            'report_status':report.status if report else 'missing',
            'token':entry_state_token(u,year,week,agency,code,entry,report,history[0] if history else None),
            'history':[{'id':h.id,'action':h.action,'actor':h.actor,
                        'reason':h.reason,'before_value':h.before_value,
                        'before_note':h.before_note,'after_value':h.after_value,
                        'after_note':h.after_note,'created':h.created.isoformat()} for h in history]}

@app.post('/api/admin/entry-change')
async def admin_data_change(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db)
    p=await request.json()
    try:year=int(p.get('year',0));week=int(p.get('week',0))
    except (ValueError,TypeError):raise HTTPException(422,'Năm hoặc tuần không hợp lệ')
    checked_period(year,week)
    agency=str(p.get('agency',''));code=str(p.get('code',''))
    m=METRICS.get(code)
    if not m or code in DERIVED_CODES or m['agency_code']!=agency or (agency not in AGENCY_NAME):
        raise HTTPException(403,'Chỉ tiêu không thuộc đơn vị hoặc không được nhập trực tiếp')
    if p.get('confirm')!='yes':raise HTTPException(422,'Chưa xác nhận điều chỉnh dữ liệu')
    reason=str(p.get('reason','')).strip()
    if len(reason)<8 or len(reason)>500:raise HTTPException(422,'Ghi lý do rõ ràng từ 8 đến 500 ký tự')
    action=str(p.get('action',''))
    if action not in ('save','delete','restore'):raise HTTPException(422,'Thao tác không hỗ trợ')
    # Lock current report/entry while checking the preview version (PostgreSQL).
    report=db.scalar(select(Report).where(Report.year==year,Report.week==week,
                     Report.agency==agency).with_for_update())
    old=db.scalar(select(Entry).where(Entry.year==year,Entry.week==week,
                 Entry.agency==agency,Entry.code==code).with_for_update())
    latest=latest_change(db,year,week,agency,code)
    expected=entry_state_token(u,year,week,agency,code,old,report,latest)
    supplied=str(p.get('token',''))
    if not supplied or not secrets.compare_digest(supplied,expected):
        raise HTTPException(409,'Dữ liệu đã thay đổi từ lần xem trước. Tải lại số liệu để tránh ghi đè.')
    before_value=old.value if old else None
    before_note=old.note if old else None
    legacy_orphan_count=(len(db.scalars(select(Entry.id).where(Entry.year==year,
                  Entry.week==week,Entry.agency==agency)).all()) if report is None else 0)
    if action=='delete':
        if not old:raise HTTPException(404,'Không còn giá trị để xóa')
        after_value=None;after_note=None
    elif action=='save':
        after_value=validated_metric_value(m,p.get('value'))
        after_note=str(p.get('note','')).strip()[:500]
        if old and before_value==after_value and before_note==after_note:
            raise HTTPException(409,'Giá trị và ghi chú không đổi')
    else:
        if not latest:raise HTTPException(404,'Chưa có lịch sử để khôi phục')
        if p.get('revision_id')!=latest.id:
            raise HTTPException(409,'Chỉ được khôi phục phiên bản gần nhất; hãy tải lại lịch sử')
        if (before_value,before_note)!=(latest.after_value,latest.after_note):
            raise HTTPException(409,'Giá trị đã thay đổi sau bản ghi lịch sử, không thể tự khôi phục')
        after_value,after_note=latest.before_value,latest.before_note
        if (before_value,before_note)==(after_value,after_note):
            raise HTTPException(409,'Không có giá trị trước đó cần khôi phục')
    now=datetime.now(timezone.utc)
    if after_value is None:
        if old:db.delete(old)
    elif old:
        old.value=after_value;old.note=after_note or ''
        old.modified_by=u.id;old.modified_at=now
    else:
        db.add(Entry(year=year,week=week,agency=agency,code=code,
                     value=after_value,note=after_note or '',modified_by=u.id,
                     modified_at=now))
    # A newly entered week can be published without approving another agency's
    # pending report. Never change a pending/draft/rejected period to approved.
    if report is None and after_value is not None:
        # A legacy period might contain entries but no Report. Do not publish
        # those other, previously unreviewed cells merely because admin adds one.
        first_entry_only=(legacy_orphan_count==0)
        report=Report(year=year,week=week,agency=agency,
                      status='approved' if first_entry_only else 'draft',
                      submitted_at=now if first_entry_only else None,
                      reviewed_at=now if first_entry_only else None,
                      reviewed_by=u.id if first_entry_only else None,
                      note='Quản trị bổ sung số liệu có ghi nhận lịch sử' if first_entry_only else
                           'Cần rà soát các số liệu đã có trước khi duyệt')
        db.add(report)
    operation={'save':'Sửa/bổ sung','delete':'Xóa có thể khôi phục','restore':'Khôi phục'}[action]
    save_entry_change(db,u,year,week,agency,code,action,reason,before_value,
                      before_note,after_value,after_note)
    add_audit(db,u.username,operation,f'{agency} {year}-T{week:02d} {code}: {reason[:80]}')
    db.commit()
    return {'ok':True,'message':('Đã '+operation.lower()+'; dữ liệu đã duyệt được tự động tính lại.'
                              if report and report.status=='approved' else
                              'Đã lưu thay đổi; báo cáo vẫn chờ duyệt theo trạng thái hiện có.'),
            'report_status':report.status if report else 'missing'}


# V2.1: scoped reset, backup retained in database, collision-safe restore.
class PeriodBackup(Base):
    __tablename__='period_backups'
    id=Column(Integer,primary_key=True)
    created=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
    actor=Column(String(100),nullable=False)
    reason=Column(String(500),nullable=False)
    payload=Column(Text,nullable=False)
    restored=Column(Boolean,default=False,nullable=False)

def v21_scope(db,p,lock=False):
    scope=str(p.get('period',''))
    try:year=int(p.get('year',0));index=int(p.get('index',1))
    except (ValueError,TypeError):raise HTTPException(422,'Năm/kỳ không hợp lệ')
    agency=str(p.get('agency',''))
    if agency!='ALL' and agency not in AGENCY_NAME:raise HTTPException(422,'Đơn vị không hợp lệ')
    if scope!='all' and year not in YEARS:raise HTTPException(422,'Năm không hợp lệ')
    weeks=v21_weeks(scope,index)
    def rows(model):
        q=select(model).where(model.week.in_(weeks))
        if scope!='all':q=q.where(model.year==year)
        if agency!='ALL':q=q.where(model.agency==agency)
        q=q.order_by(model.id)
        return db.scalars(q.with_for_update() if lock else q).all()
    entries=rows(Entry);reports=rows(Report)
    def pack(r,fields):
        return {f:(getattr(r,f).isoformat() if isinstance(getattr(r,f),datetime) else getattr(r,f)) for f in fields}
    data={'scope':{'period':scope,'year':year,'index':index,'agency':agency,'weeks':weeks},
          'entries':[pack(e,('year','week','agency','code','value','note','modified_by','modified_at')) for e in entries],
          'reports':[pack(r,('year','week','agency','status','submitted_at','reviewed_at','reviewed_by','note')) for r in reports]}
    return data,entries,reports

@app.post('/api/admin/period-reset')
async def v21_reset(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    action=p.get('action','preview')
    if action not in ('preview','commit'):raise HTTPException(422,'Thao tác không hợp lệ')
    data,entries,reports=v21_scope(db,p,action=='commit')
    token=excel_preview_token(u,b'period-reset-v21',data)
    result={'entries':len(entries),'reports':len(reports),'weeks':data['scope']['weeks'],'token':token}
    if action=='preview':return result
    if p.get('confirm')!='XOA DU LIEU':raise HTTPException(422,'Chưa xác nhận xóa')
    reason=str(p.get('reason','')).strip()
    if not 8<=len(reason)<=500:raise HTTPException(422,'Lý do từ 8 đến 500 ký tự')
    try:valid=ph.verify(u.password_hash,str(p.get('password','')))
    except VerificationError:valid=False
    if not valid:raise HTTPException(403,'Mật khẩu không đúng')
    if not secrets.compare_digest(str(p.get('token','')),token):raise HTTPException(409,'Dữ liệu đã thay đổi, xem trước lại')
    if not entries and not reports:return {**result,'message':'Không có dữ liệu cần xóa'}
    backup=PeriodBackup(actor=u.username,reason=reason,payload=json.dumps(data,ensure_ascii=False));db.add(backup);db.flush()
    for e in entries:
        save_entry_change(db,u,e.year,e.week,e.agency,e.code,'delete',reason,e.value,e.note,None,None);db.delete(e)
    for r in reports:db.delete(r)
    add_audit(db,u.username,'Xóa kỳ báo cáo',f'Backup {backup.id}; {len(entries)} ô; {len(reports)} báo cáo')
    db.commit()
    return {**result,'backup_id':backup.id,'message':'Đã xóa đúng phạm vi và lưu bản sao dự phòng'}

@app.get('/api/admin/period-backups')
def v21_backups(request:Request,db=Depends(getdb)):
    admin(request,db)
    rows=db.scalars(select(PeriodBackup).order_by(PeriodBackup.id.desc()).limit(100)).all()
    return {'backups':[{'id':r.id,'actor':r.actor,'created':r.created.isoformat(),'reason':r.reason,'restored':r.restored,'scope':json.loads(r.payload)['scope']} for r in rows]}

@app.get('/api/admin/period-backups/{backup_id}')
def v21_download_backup(backup_id:int,request:Request,db=Depends(getdb)):
    admin(request,db);r=db.get(PeriodBackup,backup_id)
    if not r:raise HTTPException(404,'Không có bản sao')
    return StreamingResponse(io.BytesIO(r.payload.encode('utf8')),media_type='application/json',headers={'Content-Disposition':f'attachment; filename="binhminh-backup-{backup_id}.json"','Cache-Control':'no-store'})

@app.post('/api/admin/period-backups/{backup_id}/restore')
async def v21_restore(backup_id:int,request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    if p.get('confirm')!='KHOI PHUC':raise HTTPException(422,'Chưa xác nhận')
    reason=str(p.get('reason','')).strip()
    if not 8<=len(reason)<=500:raise HTTPException(422,'Lý do từ 8 đến 500 ký tự')
    r=db.scalar(select(PeriodBackup).where(PeriodBackup.id==backup_id).with_for_update())
    if not r or r.restored:raise HTTPException(409,'Bản sao không có hoặc đã khôi phục')
    data=json.loads(r.payload)
    if any(x['agency']=='ADMIN' for x in data['entries']+data['reports']):raise HTTPException(409,'Bản sao cũ ADMIN cần chuyển đổi ngoại tuyến trước khi phục hồi')
    # Restore only an untouched scope; never overwrite new reports or entries.
    _,existing,reports=v21_scope(db,data['scope'],True)
    if existing or reports:raise HTTPException(409,'Phạm vi đã có dữ liệu mới; không ghi đè khi khôi phục')
    for e in data['entries']:
        if e['code'] not in METRICS or METRICS[e['code']]['agency_code']!=e['agency']:raise HTTPException(409,'Danh mục chỉ tiêu đã thay đổi')
        db.add(Entry(year=e['year'],week=e['week'],agency=e['agency'],code=e['code'],value=e['value'],note=e['note'],modified_by=u.id))
        save_entry_change(db,u,e['year'],e['week'],e['agency'],e['code'],'restore',reason,None,None,e['value'],e['note'])
    for item in data['reports']:
        fields=dict(item)
        for field in ('submitted_at','reviewed_at'):
            if fields[field]:fields[field]=datetime.fromisoformat(fields[field])
        db.add(Report(**fields))
    r.restored=True;add_audit(db,u.username,'Khôi phục kỳ báo cáo',f'Backup {backup_id}')
    db.commit();return {'ok':True,'message':'Đã khôi phục bản sao'}


class TypographySetting(Base):
    __tablename__='typography_settings'
    id=Column(Integer,primary_key=True)
    config=Column(Text,nullable=False,default='{}')

def v21_validate_typography(data):
    if not isinstance(data,dict) or set(data)-{'desktop','mobile','tv'}:raise HTTPException(422,'Cấu hình thiết bị không hợp lệ')
    result={}
    for device,items in data.items():
        if not isinstance(items,dict) or len(items)>300:raise HTTPException(422,'Quá nhiều vị trí tùy chỉnh')
        result[device]={}
        for key,style in items.items():
            if not isinstance(key,str) or len(key)>300 or not re.fullmatch(r'[a-zA-Z0-9_:.#> -]+',key):raise HTTPException(422,'Vị trí không hợp lệ')
            if not isinstance(style,dict) or set(style)-{'font','size','weight','color','italic','align','underline','spacing'}:raise HTTPException(422,'Kiểu chữ không hợp lệ')
            for name,value in style.items():
                valid=(name=='font' and value in ('system','Arial','Tahoma','Times New Roman','Verdana','Georgia')) or (name=='size' and type(value)==int and 8<=value<=96) or (name=='weight' and type(value)==int and value in (300,400,500,600,700,800,900)) or (name=='color' and isinstance(value,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',value)) or (name in ('italic','underline') and type(value)==bool) or (name=='align' and value in ('left','center','right')) or (name=='spacing' and type(value)==int and -1<=value<=8)
                if not valid:raise HTTPException(422,'Thuộc tính chữ không hợp lệ: '+name)
            result[device][key]=style
    return result

@app.get('/api/typography')
def v21_typography_get(request:Request,db=Depends(getdb)):
    auth(request,db);r=db.get(TypographySetting,1)
    return {'config':json.loads(r.config) if r else {}}

@app.post('/api/typography')
async def v21_typography_save(request:Request,db=Depends(getdb)):
    verify_csrf(request);u=admin(request,db);p=await request.json()
    data=v21_validate_typography(p.get('config'))
    r=db.get(TypographySetting,1)
    old=json.loads(r.config) if r else {}
    if p.get('previous')!=old:raise HTTPException(409,'Cấu hình đã thay đổi. Tải lại trước khi lưu')
    if not r:r=TypographySetting(id=1);db.add(r)
    r.config=json.dumps(data,ensure_ascii=False)
    add_audit(db,u.username,'Cài đặt kiểu chữ','Cấu hình từng vị trí theo thiết bị')
    db.commit();return {'config':data}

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

# Register additive V3 tables and routes before startup.
from . import v3_routes

from . import excel_export_routes

from . import calendar_routes

from . import calendar_extra

from . import tasks32

from . import plans33
from . import plans33_excel

from . import reminders33

from . import report_monitor33

from . import party_goals33
