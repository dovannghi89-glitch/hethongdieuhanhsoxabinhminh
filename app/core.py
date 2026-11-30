"""Catalogue and calculation rules for the Bình Minh dashboard."""
import json
from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict
from decimal import Decimal

HERE=Path(__file__).parent
META=json.loads((HERE/'data/meta.json').read_text(encoding='utf8'))
ROSTER=json.loads((HERE/'data/roster.json').read_text(encoding='utf8'))
WEEKS=json.loads((HERE/'data/week_cols.json').read_text(encoding='utf8'))
YEARS=list(range(2025,2031))
PHAT={3,7,8,12,13,14,15,16,17,23,25,26,27,28,29,34,35,36,38,39,40,41,48,57,62,64,65,70,71,72,73,74,75,78,79,80,81,84,85}
TEXT={4,52,66,67}
AGENCIES=[
 ('VPDU','Văn phòng Đảng ủy','Văn phòng Đảng ủy'),
 ('BXDD','Ban Xây dựng Đảng','Ban Xây dựng Đảng'),
 ('UBKT','Ủy ban Kiểm tra Đảng ủy','Ủy ban Kiểm tra Đảng ủy xã'),
 ('HDND','Thường trực HĐND và các Ban HĐND','Hội đồng nhân dân xã'),
 ('UBND','Lãnh đạo UBND xã','Ủy ban nhân dân xã'),
 ('VPUB','Văn phòng HĐND và UBND','Văn phòng HĐND và UBND xã'),
 ('KINHTE','Phòng Kinh tế','Phòng Kinh tế'),
 ('VHXH','Phòng Văn hóa – Xã hội','Phòng Văn hóa - Xã hội'),
 ('HCC','Trung tâm Phục vụ hành chính công','Trung tâm Phục vụ hành chính công xã'),
 ('MTTQ','Ủy ban MTTQ Việt Nam xã','Ủy ban MTTQ Việt Nam xã'),
 ('CONGAN','Công an xã','Công an xã'),
 ('QUANSU','Ban Chỉ huy Quân sự xã','Ban Chỉ huy quân sự xã'),
 ('TTCUDVC','Trung tâm Cung ứng dịch vụ công','Trung tâm Cung ứng dịch vụ công xã'),
 ('TH_THCS_BINHMINH','Trường TH&THCS Bình Minh','Trường TH&THCS Bình Minh'),
 ('TH_THCS_ANKHUONG','Trường TH&THCS An Khương','Trường TH&THCS An Khương'),
 ('MN_BINHMINH','Trường Mầm non Bình Minh','Trường Mầm non Bình Minh'),
 ('TYT_BINHMINH','Trạm Y tế Bình Minh','Trạm Y tế Bình Minh'),
]
AGENCY_NAME={a:b for a,b,_ in AGENCIES}
PROPOSALS=json.loads((HERE/'data/proposed_metrics.json').read_text(encoding='utf8'))
DERIVED_CODES={'CT005','TT002','TT003','TT004','TT005','TT006','TT009','TT014','TT015'}
STAFF_AGENCY={'NS01':'VPDU','NS02':'BXDD','NS03':'UBKT','NS04':'HDND','NS05':'UBND','NS06':'VPUB','NS07':'KINHTE','NS08':'VHXH','NS09':'HCC','NS10':'MTTQ','NS11':'CONGAN','NS12':'QUANSU','NS13':'VHXH'}

def assigned_agency(name):
    name=name.lower()
    for q,code in [('ban xây dựng đảng','BXDD'),('ủy ban kiểm tra','UBKT'),('ủy ban mttq','MTTQ'),('mặt trận','MTTQ'),('văn phòng đảng ủy','VPDU'),('ban chấp hành, ban thường vụ','VPDU'),('hội đồng nhân dân','HDND'),('văn phòng hđnd','VPUB'),('phòng kinh tế','KINHTE'),('phòng văn hóa','VHXH'),('trung tâm phục vụ','HCC'),('công an xã','CONGAN'),('ban chỉ huy quân sự','QUANSU')]:
        if q in name: return code
    return 'VPDU'

def rule(ind):
    idx=int(ind['id'][2:])
    if idx in TEXT or ';' in ind.get('unit','') or ind.get('mode')=='text': return 'TRẠNG THÁI'
    return 'PHÁT SINH' if idx in PHAT else 'THỜI ĐIỂM'

METRICS={}
for m in META['indicators']:
    METRICS[m['id']]={**m,'agency_code':assigned_agency(m['agency']),'rule':rule(m),'category':'indicator'}
for m in META['general']:
    code = 'VHXH' if m['id'] in ('TT010','TT011','TT012','TT013') else 'VPDU'
    METRICS[m['id']]={**m,'agency_code':code,'rule':'THỜI ĐIỂM' if m['id'] not in ('TT014','TT015','TT016','TT017') else 'PHÁT SINH','category':'general'}

VILLAGE_FIELDS=[('households','Số hộ'),('population','Số khẩu'),('poor','Hộ nghèo'),('nearPoor','Hộ cận nghèo'),('policyHouseholds','Hộ gia đình chính sách'),('minorityHouseholds','Hộ DTTS'),('minorityPopulation','Nhân khẩu DTTS')]
PARTY_FIELDS=[('official','Đảng viên chính thức'),('probationary','Đảng viên dự bị')]
STAFF_FIELDS=[('cadres','Cán bộ'),('civil','Công chức'),('public','Viên chức'),('other','Lực lượng khác'),('quota','Biên chế được giao')]
MEETING_FIELDS=[('regular','Thường kỳ'),('extra','Không thường kỳ')]
for v in ROSTER['villages']:
    for field,title in VILLAGE_FIELDS:
        code=f"DAN:{v['id']}:{field}"
        METRICS[code]={'id':code,'name':f"{v['name']} – {title}",'agency_code':'ADMIN','unit':'hộ' if 'household' in field.lower() or field in ('poor','nearPoor','policyHouseholds') else 'người','rule':'THỜI ĐIỂM','category':'village','group_id':v['id'],'field':field}
for v in ROSTER['organizations']:
    for field,title in PARTY_FIELDS:
        code=f"DANG:{v['id']}:{field}"
        METRICS[code]={'id':code,'name':f"{v['name']} – {title}",'agency_code':'BXDD','unit':'đảng viên','rule':'THỜI ĐIỂM','category':'party','group_id':v['id'],'field':field}
for v in ROSTER['staff']:
    for field,title in STAFF_FIELDS:
        code=f"NS:{v['id']}:{field}"
        METRICS[code]={'id':code,'name':f"{v['name']} – {title}",'agency_code':STAFF_AGENCY[v['id']],'unit':'người','rule':'THỜI ĐIỂM','category':'staff','group_id':v['id'],'field':field}
for typ,label in [('btv','Ban Thường vụ'),('bch','Ban Chấp hành')]:
    for field,title in MEETING_FIELDS:
        code=f'HN:{typ}:{field}'
        METRICS[code]={'id':code,'name':f'Hội nghị {label} – {title}','agency_code':'VPDU','unit':'hội nghị','rule':'PHÁT SINH','category':'meeting','group_id':typ,'field':field}

# Bổ sung chỉ tiêu chuyên ngành có kiểm soát; tất cả là đề xuất chờ cơ quan xác nhận.
# Không đổi mã CT/TT, không chuyển chủ sở hữu các bản ghi đã có.
for code,agency,group,name,unit,typ in PROPOSALS['indicators']:
    if code in METRICS:raise ValueError(f'Mã chuyên ngành bị trùng: {code}')
    if agency not in AGENCY_NAME:raise ValueError(f'Mã cơ quan chưa tồn tại: {agency}')
    METRICS[code]={
        'id':code,'agency_code':agency,'name':name,'unit':unit,'rule':typ,
        'category':'specialized','group':group,'status':'DE_XUAT',
        'source_note':'Cần xác nhận theo chức năng, nhiệm vụ và chế độ báo cáo của đơn vị.'
    }

# V3: catalogue supplied with the draft workbooks. Preserve original derived codes.
V3_ROWS=json.loads((HERE/'data/catalog_v3.json').read_text(encoding='utf8'))
LEGACY_PARTY_CODES=set()
for code,group,name,unit,kind,old,agency,status,note,source in V3_ROWS:
    if old and old!=agency and not code.startswith('DAN:'):
        LEGACY_PARTY_CODES.add(code)
        continue  # historical school/health comparison, not editable
    if code in METRICS:
        METRICS[code]['agency_code']=agency
    else:
        METRICS[code]={'id':code,'name':name,'unit':unit,'rule':kind,'agency_code':agency,
                       'category':'specialized','group':group,'status':'DE_XUAT','source_note':note}
DERIVED_CODES.update(LEGACY_PARTY_CODES)

def metric_group(metric):
    if metric.get('group'):return metric['group']
    return {'indicator':'Chỉ tiêu cơ bản','general':'Thông tin chung',
       'party':'Tổ chức Đảng','staff':'Nhân sự','meeting':'Hội nghị','village':'11 thôn'
    }.get(metric.get('category'),'Chuyên ngành')

def to_number(value):
    if value is None or value=='':return None
    try:
        n=Decimal(str(value))
        return float(n) if n.is_finite() else None
    except Exception: return None

def calc_series(records,rule_,week):
    eligible=[(w,v) for w,v in records if w<=week and v is not None]
    if not eligible:return None
    if rule_=='PHÁT SINH':
        return sum(to_number(v) or 0 for _,v in eligible)
    return eligible[-1][1]

def week_end(year,week):
    d=date(year,1,1)+timedelta(days=week*7-1)
    return min(d,date(year,12,31)).isoformat()

def sum_complete(rows,field):
    vals=[to_number(r.get(field)) for r in rows]
    return sum(vals) if vals and all(v is not None for v in vals) else None

def build_shots(approved_rows, submissions):
    # approved_rows: (year,week,code,value); all assigned scoped agency approved
    year_map=defaultdict(lambda:defaultdict(list))
    for y,w,code,v in approved_rows:
        if code in METRICS and y in YEARS:
            year_map[y][code].append((w,v))
    shots=[]
    for year in YEARS:
        subs=[s for s in submissions if s['year']==year and s['status']=='approved']
        if not subs: continue
        last_week=max(s['week'] for s in subs)
        for week in sorted(set(s['week'] for s in subs)):
            val={}
            for code,m in METRICS.items():
                if m['category'] not in ('indicator','general'):continue
                recs=sorted(year_map[year].get(code,[]))
                v=calc_series(recs,m['rule'],week)
                val[code]={'actual':v,'target':None}
            details={}
            for key,prefix in [('villages','DAN'),('organizations','DANG'),('staff','NS')]:
                fields=dict({'villages':VILLAGE_FIELDS,'organizations':PARTY_FIELDS,'staff':STAFF_FIELDS}[key])
                rows=[]
                for item in ROSTER[key]:
                    row=dict(item)
                    for field in fields:
                        code=f'{prefix}:{item["id"]}:{field}'
                        row[field]=calc_series(sorted(year_map[year].get(code,[])),METRICS[code]['rule'],week)
                    rows.append(row)
                details[key]=rows
            meetings={}
            for typ in ('btv','bch'):
                regular=calc_series(sorted(year_map[year].get(f'HN:{typ}:regular',[])),'PHÁT SINH',week)
                extra=calc_series(sorted(year_map[year].get(f'HN:{typ}:extra',[])),'PHÁT SINH',week)
                meetings[typ]={'regular':regular,'extra':extra,'total':regular+extra if regular is not None and extra is not None else None}
            details['meetings']=meetings
            villages=details['villages']; orgs=details['organizations']; staff=details['staff']
            official=sum_complete(orgs,'official'); prob=sum_complete(orgs,'probationary'); cadres=sum_complete(staff,'cadres'); civil=sum_complete(staff,'civil'); public=sum_complete(staff,'public')
            summary={'households':sum_complete(villages,'households'),'population':sum_complete(villages,'population'),'poor':sum_complete(villages,'poor'),'nearPoor':sum_complete(villages,'nearPoor'),'policyHouseholds':sum_complete(villages,'policyHouseholds'),'minorityHouseholds':sum_complete(villages,'minorityHouseholds'),'minorityPopulation':sum_complete(villages,'minorityPopulation'),'official':official,'probationary':prob,'partyMembers':official+prob if official is not None and prob is not None else None,'partyOrganizations':26,'staffCadres':cadres,'staffCivil':civil,'staffPublic':public,'staffOther':sum_complete(staff,'other'),'staffCbCcVc':cadres+civil+public if None not in (cadres,civil,public) else None}
            h=summary['households'];p=summary['poor'];summary['povertyRate']=round(p/h*100,2) if p is not None and h not in (None,0) else None
            # Prefer full detail sums; never overwrite with partial totals.
            for code,field in [('TT002','population'),('TT003','households'),('TT005','minorityHouseholds'),('TT006','minorityPopulation'),('CT005','partyMembers')]:
                val[code]['actual']=summary.get(field)
            val['TT004']['actual']=11
            val['TT009']['actual']=26
            for code,typ in [('TT014','btv'),('TT015','bch')]:
                val[code]['actual']=meetings[typ]['total']
            weekly={'week':week,'year':year,'warnings':[],'rows':[]}
            for m in META['indicators']:
                code=m['id']; recs=sorted(year_map[year].get(code,[]))
                weekly['rows'].append({'id':code,'agency':m['agency'],'name':m['name'],'unit':m['unit'],'rule':METRICS[code]['rule'],'entries':[[w,v] for w,v in recs]})
            shots.append({'year':year,'date':week_end(year,week),'savedAt':year*100+week,'source':f'Số liệu đã duyệt – Tuần {week}','values':val,'details':details,'summary':summary,'weekly':weekly})
    return shots


# Bộ lọc trực tiếp cho toàn bộ Dashboard: tính duy nhất từ báo cáo đã duyệt.
# Tháng/quý dùng ánh xạ chu kỳ quản trị 4-4-5 đã được thống nhất với mẫu Excel.
def reporting_bounds(period, index):
    choices={'week':52,'month':12,'quarter':4,'half':1,'nine':1,'year':1}
    if period not in choices or not isinstance(index,int) or isinstance(index,bool) or not 1<=index<=choices[period]:
        raise ValueError('Kỳ báo cáo không hợp lệ')
    weeks=[int(w['week']) for w in WEEKS if
           period=='year' or
           (period=='week' and int(w['week'])==index) or
           (period=='month' and int(w['month'])==index) or
           (period=='quarter' and int(w['quarter'])==index) or
           (period=='half' and int(w['quarter'])<=2) or
           (period=='nine' and int(w['quarter'])<=3)]
    if not weeks:raise ValueError('Không tìm thấy tuần tương ứng')
    title={'week':f'Tuần {index:02d}','month':f'Tháng {index} (4-4-5)',
           'quarter':f'Quý {index}','half':'6 tháng đầu năm',
           'nine':'9 tháng đầu năm','year':'Lũy kế năm'}[period]
    return min(weeks),max(weeks),title


def build_period_shot(approved_rows, approved_reports, year, period, index, targets=None):
    """Trả về một snapshot theo kỳ; không tự tạo số 0 cho ô chưa báo cáo.

    Chỉ các dòng thuộc báo cáo approved được truyền vào. PHÁT SINH lấy số
    tuần nằm trong kỳ; THỜI ĐIỂM / TRẠNG THÁI lấy số gần nhất đến cuối kỳ.
    """
    if year not in YEARS:raise ValueError('Năm không hợp lệ')
    start,end,label=reporting_bounds(period,index)
    records=[(int(y),int(w),code,val) for y,w,code,val in approved_rows
             if int(y)==year and int(w)<=end and code in METRICS]
    reports=[r for r in approved_reports if int(r['year'])==year and int(r['week'])<=end and r['status']=='approved']
    shots=build_shots(records,reports)
    current=shots[-1] if shots else None
    latest_week=int(current['weekly']['week']) if current else None
    # A period with no submitted+approved report must not inherit stock values
    # from earlier weeks and look as if that period had already been reported.
    if current is None or (period!='year' and not any(start<=int(r['week'])<=end for r in reports)):
        return {'available':False,'period':period,'index':index,'label':label,'year':year,
                'start_week':start,'end_week':end,'latest_week':None,'shot':None}
    by_code=defaultdict(list)
    for y,w,code,v in records:by_code[code].append((w,v))
    for code in by_code:by_code[code].sort(key=lambda r:r[0])
    # All base metrics including the special derived CT/TT metrics must be available.
    for code,info in current['values'].items():
        m=METRICS.get(code)
        if not m:continue
        series=by_code.get(code,[])
        if m['rule']=='PHÁT SINH':
            within=[v for w,v in series if start<=w<=end]
            val=sum(to_number(v) for v in within) if within and all(to_number(v) is not None for v in within) else None
        else:
            val=calc_series(series,m['rule'],end)
        # Numbers derived from detail tables have no direct input code.
        if code in DERIVED_CODES and m['rule']!='PHÁT SINH':
            val=current['values'][code]['actual']
        current['values'][code]['actual']=val
        if targets is not None and code in targets:current['values'][code]['target']=targets[code]
    # Meeting totals are an aggregate of separate regular/extra weekly entries.
    for typ,tt in [('btv','TT014'),('bch','TT015')]:
        meeting={}
        for field in ('regular','extra'):
            vals=[to_number(v) for w,v in by_code.get(f'HN:{typ}:{field}',[]) if start<=w<=end]
            meeting[field]=sum(vals) if vals and all(v is not None for v in vals) else None
        meeting['total']=sum((meeting['regular'],meeting['extra'])) if None not in (meeting['regular'],meeting['extra']) else None
        current['details']['meetings'][typ]=meeting
        current['values'][tt]['actual']=meeting['total']
    # Preserve all raw series through the last approved week for Weekly/Period pages.
    # These pages use current latest snapshot, not this filtered one, in the UI.
    return {'available':True,'period':period,'index':index,'label':label,'year':year,
            'start_week':start,'end_week':end,'latest_week':latest_week,'shot':current}
