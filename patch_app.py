from pathlib import Path
base=Path(__file__).parent
p=base/'app/main.py';s=p.read_text()
s=s.replace('import os, re, json, secrets, csv, io', 'import os, re, json, secrets, csv, io, hashlib, hmac')
s=s.replace('from .core import META,ROSTER,METRICS,AGENCIES,AGENCY_NAME,YEARS,build_shots,DERIVED_CODES', 'from .core import META,ROSTER,METRICS,AGENCIES,AGENCY_NAME,YEARS,build_shots,DERIVED_CODES,calc_series,metric_group')
# Show group to frontend for readability
s=s.replace("('id','name','unit','rule','category')", "('id','name','unit','rule','category','group','status')")
# error-proof template import; always verify server-side metric ownership
s=s.replace("sortorder={'indicator':0,'general':1,'party':2,'staff':3,'meeting':4,'village':5}","sortorder={'indicator':0,'general':1,'specialized':2,'party':3,'staff':4,'meeting':5,'village':6}")
s=s.replace("if cells.get(f'A{row}')!=metric:\n            raise HTTPException(422,f'Ô A{row} phải là {metric} theo biểu đã cấp')", "if cells.get(f'A{row}')!=metric:\n            raise HTTPException(422,f'Ô A{row} phải là {metric} theo biểu mới của đơn vị. Vui lòng tải mẫu Excel cập nhật ở Dashboard; file cũ vẫn giữ trên máy.')")
s=s.replace("if value is None or str(value).strip()=='':continue\n            val=str(value).strip()", "if value is None or str(value).strip()=='':continue\n            if f'{col}{row}' in cells.get('__FORMULAS__',[]):raise HTTPException(422,f'{metric} – tuần {week}: không được nhập công thức vào ô tuần')\n            val=str(value).strip()")
# prevent mid-preview race, ensure preview hash bound to current database state and to current user, file hash
needle="def managed_agency(user,agency):"
assert needle in s
s=s.replace(needle,"""def excel_preview_token(user, file_bytes, serializable_state):
    # Client receives only an opaque digest. A commit is accepted only while the
    # file, user and all relevant previously saved values/statuses remain identical.
    blob=json.dumps(serializable_state,sort_keys=True,ensure_ascii=False,separators=(',',':'))
    msg=f'{user.id}|{hashlib.sha256(file_bytes).hexdigest()}|{blob}'.encode('utf-8')
    return hmac.new(SESSION_KEY.encode('utf-8'),msg,hashlib.sha256).hexdigest()

def require_preview_token(form, expected):
    supplied=str(form.get('preview_token',''))
    if not supplied or not secrets.compare_digest(supplied,expected):
        raise HTTPException(409,'File hoặc số liệu trên hệ thống đã thay đổi. Hãy bấm KIỂM TRA lại trước khi nạp.')

"""+needle)
# agency token: state of ALL cells in file and statuses, not just changed (avoid TOCTOU)
needle="    preview={'ok':True,'agency':code,'year':year,'total_nonblank_cells':len(entries),'unchanged_cells':unchanged,"
assert needle in s
s=s.replace(needle,"""    state={'entries':[(w,c,old_map[(w,c)].value if (w,c) in old_map else None) for w,c,_ in entries],
           'reports':[(w,reports[w].status if w in reports else None) for w in sorted({w for w,_,_ in entries})]}
    digest=excel_preview_token(u,raw,state)
"""+needle)
s=s.replace("'sample_conflicts':conflicts[:8],\n             'publication'", "'sample_conflicts':conflicts[:8], 'preview_token':digest,\n             'publication'")
s=s.replace("    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Chưa xác nhận nạp dữ liệu')\n    if not changed:return", "    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Chưa xác nhận nạp dữ liệu')\n    require_preview_token(form,digest)\n    if not changed:return")
# admin aggregate token, note legacy import can still read all original codes unchanged.
needle="    preview={'ok':True,'year':year,'week':week,'cells':len(validated),'reports':len(groups),"
assert needle in s
s=s.replace(needle,"""    state={'entries':[(a,w,c,old_map[(a,w,c)].value if (a,w,c) in old_map else None) for a,w,c,_ in validated],
           'reports':[(a,w,(getreport(db,year,w,a).status if getreport(db,year,w,a) else None)) for a,w in sorted(groups)],
           'targets':[(c,existing_targets.get(c)) for c,_ in targets]}
    digest=excel_preview_token(u,raw,state)
"""+needle)
s=s.replace("'targets_changed':len(target_changes),'affected_weeks'", "'targets_changed':len(target_changes),'preview_token':digest,'affected_weeks'")
s=s.replace("    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Cần xác nhận công bố số liệu từ Excel')", "    if str(form.get('confirm',''))!='yes':raise HTTPException(422,'Cần xác nhận công bố số liệu từ Excel')\n    require_preview_token(form,digest)")
# admin snapshot only approved; specialized trends source in separate endpoint
needle="@app.get('/nhat-ky')"
assert needle in s
s=s.replace(needle,"""@app.get('/chi-tiet-co-quan')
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

"""+needle)
p.write_text(s)
# Parser: reject formula in editable cells while allowing formulas in TONG_HOP. Detect macros already forbidden.
p=base/'app/excel_io.py';s=p.read_text()
s=s.replace("addr=c.get('r');value=c.findtext('m:v',None,NS)","addr=c.get('r');value=c.findtext('m:v',None,NS)\n                    if c.find('m:f',NS) is not None:data.setdefault('__FORMULAS__',[]).append(addr)")
p.write_text(s)
# frontend: keep digest from preview, include during commit
p=base/'app/static/import.js';s=p.read_text()
s=s.replace("send.append('confirm','yes');", "send.append('confirm','yes');send.append('preview_token',data.preview_token);")
s=s.replace("const fetchImport=async action=>{", "let previewToken='';\n  const fetchImport=async action=>{")
s=s.replace("if(action==='commit')form.append('confirm','yes');", "if(action==='commit'){form.append('confirm','yes');form.append('preview_token',previewToken);}")
s=s.replace("let p=await fetchImport('preview');", "let p=await fetchImport('preview');previewToken=p.preview_token;")
p.write_text(s)
# change role agency, video front nav
p=base/'app/static/users.js';s=p.read_text().replace("QUANSU:'quansu'", "QUANSU:'quansu',TTCUDVC:'trungtamcungung'");p.write_text(s)
p=base/'app/static/online.js';s=p.read_text();s=s.replace("let links=onlineUser?.role==='viewer'?'':`<a href=\"/nhap-lieu\"", "let links=onlineUser?.role==='viewer'?'':`<a href=\"/nhap-excel\" class=\"online-menu-item\">⇧ NẠP EXCEL CỦA ĐƠN VỊ</a><a href=\"/nhap-lieu\"")
s=s.replace("links+=`<a href=\"/tai-khoan\"", "links+=`<a href=\"/chi-tiet-co-quan\" class=\"online-menu-item\">▤ CHỈ TIÊU THEO ĐƠN VỊ</a><a href=\"/tai-khoan\"")
s=s.replace("${onlineUser.role!=='viewer'?'<a href=\"/nhap-lieu\">Nhập liệu theo tuần</a>':''}", "${onlineUser.role!=='viewer'?'<a href=\"/nhap-excel\">Nạp Excel đơn vị</a>':''}<a href=\"/chi-tiet-co-quan\">Chỉ tiêu cơ quan</a>")
p.write_text(s)
print('patched main',len((base/'app/main.py').read_text()))
