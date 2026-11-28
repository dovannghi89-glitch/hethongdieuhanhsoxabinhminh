"""Feature regression: archived period, yearly cumulative, protected appearance and TV."""
import re
from fastapi.testclient import TestClient
from app.main import app, SessionLocal, User, ph, Entry, Report
from app.core import build_period_shot, reporting_bounds


def sign_in(client, name, password):
    response=client.get('/dang-nhap')
    token=re.search(r'id="csrf" value="([^"]+)"',response.text).group(1)
    r=client.post('/api/login',json={'username':name,'password':password},headers={'X-CSRF-Token':token})
    assert r.status_code==200,r.text
    return client.get('/api/me').json()['csrf']


def test_calculation_week_month_quarter_and_year():
    rows=[(2026,1,'CT003',2),(2026,2,'CT003',3),(2026,9,'CT003',4),
          (2026,9,'CT038',70),(2026,10,'CT038',75)]
    reports=[{'year':2026,'week':w,'status':'approved'} for w in (1,2,9,10)]
    month3=build_period_shot(rows,reports,2026,'month',3)
    assert (month3['start_week'],month3['end_week'])==(9,13)
    assert month3['shot']['values']['CT003']['actual']==4
    quarter1=build_period_shot(rows,reports,2026,'quarter',1)
    assert quarter1['shot']['values']['CT003']['actual']==9
    year=build_period_shot(rows,reports,2026,'year',1)
    assert year['shot']['values']['CT003']['actual']==9
    assert year['latest_week']==10
    # A future period is unavailable; no stale previous quarter data leaks.
    future=build_period_shot(rows,reports,2026,'month',12)
    assert future['available'] is False and future['shot'] is None
    assert (future['start_week'],future['end_week'])==(48,52)
    assert build_period_shot([],[],2027,'month',3)['available'] is False
    try:reporting_bounds('month',13)
    except ValueError:pass
    else:raise AssertionError('Invalid month accepted')


def test_online_period_appearance_roles_and_logo():
    with TestClient(app) as client:
        with SessionLocal() as db:
            db.add(User(username='integrated_admin',display='Kiểm thử quản trị',role='admin',agency=None,
                password_hash=ph.hash('IntegratedTestStrong123!'),must_change=False))
            db.add(User(username='integrated_viewer',display='Xem',role='viewer',agency=None,
                password_hash=ph.hash('IntegratedViewerStrong123!'),must_change=False))
            db.commit()
        token=sign_in(client,'integrated_admin','IntegratedTestStrong123!')
        assert client.get('/api/appearance-settings').json()['config']['font']=='system'
        cfg={'font':'tahoma','fontSize':110,'navSize':120,'cardRadius':24,'headerTone':'blue','headerTitle':'ĐẢNG ỦY XÃ BÌNH MINH'}
        no_csrf=client.post('/api/appearance-settings',json=cfg)
        assert no_csrf.status_code==403
        r=client.post('/api/appearance-settings',json=cfg,headers={'X-CSRF-Token':token})
        assert r.status_code==200,r.text
        assert client.get('/api/appearance-settings').json()['config']==cfg
        bad=client.post('/api/appearance-settings',json={**cfg,'fontSize':200},headers={'X-CSRF-Token':token})
        assert bad.status_code==422
        fake_svg=client.post('/api/header-logo',files={'file':('logo.svg',b'<svg>TEST</svg>','image/svg+xml')},headers={'X-CSRF-Token':token})
        assert fake_svg.status_code==422
        # Test MIME signature and logo ownership without needing an actual user's image.
        tiny_png=b'\x89PNG\r\n\x1a\n'+b'0'*80
        r=client.post('/api/header-logo',files={'file':('logo.png',tiny_png,'image/png')},headers={'X-CSRF-Token':token})
        assert r.status_code==200,r.text
        assert client.get('/api/header-logo').status_code==200
        assert client.get('/api/appearance-settings').json()['hasLogo'] is True
        r=client.delete('/api/header-logo',headers={'X-CSRF-Token':token})
        assert r.status_code==200
        assert client.get('/api/header-logo').status_code==404
        r=client.get('/api/period-view?year=2026&period=month&index=3')
        assert r.status_code==200,r.text
        assert r.json()['available']==False
        assert client.get('/api/period-view?year=2026&period=month&index=13').status_code==422
        board=client.get('/bang-dieu-hanh').text
        assert '/static/period_ui.js' in board and '/static/appearance.js' in board
        assert '/static/extension.css' in board
        tv=client.get('/trinh-chieu').text
        assert '/static/presentation.js' in tv
        assert '/static/period_ui.js' in tv
        viewer=TestClient(app)
        with viewer as vc:
            viewtoken=sign_in(vc,'integrated_viewer','IntegratedViewerStrong123!')
            assert vc.get('/api/appearance-settings').status_code==200
            assert vc.post('/api/appearance-settings',json=cfg,headers={'X-CSRF-Token':viewtoken}).status_code==403
            assert vc.post('/api/header-logo',files={'file':('logo.png',tiny_png,'image/png')},headers={'X-CSRF-Token':viewtoken}).status_code==403
