"""TV slide settings: permissions, safe persistence, default layout and authentication."""
import re
from fastapi.testclient import TestClient
from app.main import app,SessionLocal,User,ph


def sign_in(client,username,password):
    page=client.get('/dang-nhap')
    token=re.search(r'id="csrf" value="([^"]+)"',page.text).group(1)
    result=client.post('/api/login',json={'username':username,'password':password},headers={'X-CSRF-Token':token})
    assert result.status_code==200,result.text
    return client.get('/api/me').json()['csrf']


def test_defaults_admin_save_and_viewer_protection():
    with TestClient(app) as admin:
        assert admin.get('/trinh-chieu',follow_redirects=False).status_code==303
        with SessionLocal() as db:
            db.add(User(username='admin_present_test',display='Quản trị',role='admin',agency=None,password_hash=ph.hash('LongPasswordTest!123'),must_change=False))
            db.add(User(username='viewer_present_test',display='Lãnh đạo',role='viewer',agency=None,password_hash=ph.hash('OtherPasswordTest!456'),must_change=False))
            db.commit()
        csrf=sign_in(admin,'admin_present_test','LongPasswordTest!123')
        defaults=admin.get('/api/presentation-settings').json()
        assert defaults=={'enabled':True,'interval':30,'loop':True,'showClock':True,'showPeriod':True,'slides':['overview','party','economy','social','security','weekly','alerts']}
        html=admin.get('/trinh-chieu')
        assert html.status_code==200
        assert '/static/presentation.js' in html.text and '/static/presentation.css' in html.text
        cfg={'enabled':True,'interval':60,'loop':False,'showClock':False,'showPeriod':True,'slides':['weekly','overview']}
        ok=admin.post('/api/presentation-settings',json=cfg,headers={'X-CSRF-Token':csrf})
        assert ok.status_code==200,ok.text
        assert admin.get('/api/presentation-settings').json()==cfg
        assert admin.post('/api/presentation-settings',json={**cfg,'slides':['weekly','weekly']},headers={'X-CSRF-Token':csrf}).status_code==422
        assert admin.post('/api/presentation-settings',json={**cfg,'interval':0},headers={'X-CSRF-Token':csrf}).status_code==422
        assert admin.post('/api/presentation-settings',json=cfg).status_code==403
        with TestClient(app) as viewer:
            sign_in(viewer,'viewer_present_test','OtherPasswordTest!456')
            assert viewer.get('/trinh-chieu').status_code==200
            assert viewer.get('/api/presentation-settings').json()==cfg
            viewer_csrf=viewer.get('/api/me').json()['csrf']
            assert viewer.post('/api/presentation-settings',json=defaults,headers={'X-CSRF-Token':viewer_csrf}).status_code==403
        assert admin.get('/api/presentation-settings').json()==cfg
