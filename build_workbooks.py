"""Build proposal-only XLSX artefacts with artifact_tool; preserve 52-week import format."""
from pathlib import Path
import sys,json,collections
from artifact_tool import Workbook,SpreadsheetFile
ROOT=Path('/mnt/data/BINH_MINH_NANG_CAP_2026_11_28')
sys.path.insert(0,str(ROOT))
from app.core import METRICS,AGENCIES,AGENCY_NAME,metric_group,DERIVED_CODES,PROPOSALS,YEARS
DEST=ROOT/'agency_templates';DEST.mkdir(exist_ok=True)
SORT={'indicator':0,'general':1,'specialized':2,'party':3,'staff':4,'meeting':5,'village':6}
NAVY='#193F68';DARK='#0B2D50';TEAL='#117B77';PALE='#E6F3FB';CREAM='#FFF4D9';WHITE='#FFFFFF';GREY='#63768A';GREEN='#E7F7EC';BORDER='#DDE7F0'

def xcol(n):
 s=''
 while n:n,r=divmod(n-1,26);s=chr(65+r)+s
 return s

def sort_metrics(agency):
 return sorted([(k,m) for k,m in METRICS.items() if m['agency_code']==agency and k not in DERIVED_CODES],
     key=lambda km:(SORT.get(km[1].get('category'),10),km[0]))

def style_title(r):
 r.format={'fill':DARK,'font':{'bold':True,'color':WHITE,'size':15},'row_height':31,'vertical_alignment':'center'}

def style_header(r):
 r.format={'fill':NAVY,'font':{'bold':True,'color':WHITE,'size':10},'row_height':31,'vertical_alignment':'center','wrap_text':True,'horizontal_alignment':'center'}

def make_one(code,label):
 items=sort_metrics(code);end=7+len(items)
 book=Workbook.create();sheet=book.worksheets.add('NHAP_LIEU_52_TUAN');sumsh=book.worksheets.add('TONG_HOP');catalog=book.worksheets.add('DANH_MUC');guide=book.worksheets.add('HUONG_DAN')
 sheet.merge_cells('A1:K1');sheet.get_range('A1').values=[['ĐẢNG ỦY XÃ BÌNH MINH | BIỂU NHẬP LIỆU 52 TUẦN']];style_title(sheet.get_range('A1:K1'))
 sheet.get_range('A2').values=[['NĂM BÁO CÁO']];sheet.get_range('E2').values=[[2026]];sheet.get_range('E2').format={'fill':CREAM,'font':{'bold':True,'color':DARK,'size':13},'horizontal_alignment':'center'}
 sheet.get_range('A3').values=[['MÃ ĐƠN VỊ']];sheet.get_range('B3').values=[[code]];sheet.get_range('B3').format={'font':{'bold':True,'color':TEAL,'size':12}}
 sheet.get_range('C3').values=[['ĐƠN VỊ']];sheet.merge_cells('D3:L3');sheet.get_range('D3').values=[[label]]
 sheet.merge_cells('A4:N4');sheet.get_range('A4').values=[['NHẬP VÀO Ô VÀNG NHẠT. Ô TRỐNG = CHƯA BÁO CÁO; 0 = ĐÃ BÁO CÁO KHÔNG PHÁT SINH.']]
 sheet.get_range('A4:N4').format={'font':{'bold':True,'color':'#895D10','size':10},'row_height':24}
 sheet.merge_cells('A5:N5');sheet.get_range('A5').values=[['Lưu file trên máy cơ quan và cập nhật đúng cột tuần. KHÔNG đổi mã chỉ tiêu, tên sheet, cấu trúc cột. Số chuyên ngành mới là ĐỀ XUẤT, cần đơn vị xác nhận.']]
 sheet.get_range('A5:N5').format={'font':{'color':'#45627C','size':10},'row_height':22}
 head=['Mã chỉ tiêu','Nhóm','Tên chỉ tiêu / số liệu cần theo dõi','Đơn vị tính','Cách tính']+[f'T{x:02d}' for x in range(1,53)]
 sheet.get_range('A7:BE7').values=[head];style_header(sheet.get_range('A7:BE7'))
 matrix=[[k,metric_group(m),m['name'],m.get('unit',''),m['rule']]+[None]*52 for k,m in items]
 if matrix:sheet.get_range(f'A8:BE{end}').values=matrix
 sheet.get_range(f'F8:BE{end}').format.fill=CREAM
 sheet.get_range(f'A8:A{end}').format={'font':{'bold':True,'color':NAVY},'column_width':23}
 sheet.get_range('A1:A7').format.column_width=23;sheet.get_range('B1:B7').format.column_width=22
 sheet.get_range(f'B8:B{end}').format.column_width=22
 sheet.get_range(f'C8:C{end}').format={'column_width':53,'wrap_text':True,'row_height':27}
 sheet.get_range('C7').format.column_width=53
 sheet.get_range(f'D8:D{end}').format.column_width=16
 sheet.get_range('D7').format.column_width=16
 sheet.get_range(f'E8:E{end}').format.column_width=16
 sheet.get_range('E7').format.column_width=16
 sheet.get_range(f'F7:BE{end}').format.column_width=10
 sheet.get_range(f'F8:BE{end}').set_number_format('0.##')
 for row,(k,m) in enumerate(items,8):
  if m.get('status')=='DE_XUAT':sheet.get_range(f'A{row}:E{row}').format.fill='#EAF2FE'
 sheet.freeze_panes.freeze_rows(7);sheet.freeze_panes.freeze_columns(5)
 # Header category and source for audit of proposed vs original metrics.
 catalog.merge_cells('A1:H1');catalog.get_range('A1').values=[['DANH MỤC CHỈ TIÊU VÀ CĂN CỨ RÀ SOÁT']];style_title(catalog.get_range('A1:H1'))
 catalog.get_range('A3:H3').values=[['Mã','Cơ quan','Nhóm nhiệm vụ','Tên chỉ tiêu','Đơn vị','Cách tổng hợp','Trạng thái','Nguồn đối chiếu']];style_header(catalog.get_range('A3:H3'))
 rows=[]
 for k,m in items:
  suggested=m.get('status')=='DE_XUAT'
  rows.append([k,label,metric_group(m),m['name'],m.get('unit',''),m['rule'],
               'ĐỀ XUẤT – CHƯA XÁC NHẬN' if suggested else 'ĐANG CÓ TRONG DASHBOARD',
               'Cần quyết định phân công và biểu báo cáo chuyên ngành' if suggested else 'Bộ Excel chỉ tiêu cơ bản đã chọn'])
 if rows:catalog.get_range(f'A4:H{3+len(rows)}').values=rows
 for col,w in [('A',22),('B',25),('C',22),('D',62),('E',15),('F',20),('G',26),('H',65)]:catalog.get_range(f'{col}:{col}').format.column_width=w
 catalog.get_range(f'D4:D{3+len(rows)}').format.wrap_text=True
 catalog.get_range(f'H4:H{3+len(rows)}').format.wrap_text=True
 catalog.freeze_panes.freeze_rows(3)
 # Summary uses 4-4-5 week groups for 52 weeks. Different from actual calendar months.
 sumsh.merge_cells('A1:N1');sumsh.get_range('A1').values=[['BÌNH MINH | TỔNG HỢP TỰ ĐỘNG 52 TUẦN']];style_title(sumsh.get_range('A1:N1'))
 sumsh.get_range('A3').values=[['Năm báo cáo']];sumsh.get_range('B3').formulas=[['=NHAP_LIEU_52_TUAN!E2']]
 sumsh.merge_cells('A4:N4');sumsh.get_range('A4').values=[['LƯU Ý: 12 kỳ tháng quản trị theo 4–4–5 tuần/quý, KHÔNG phải tháng dương lịch. Báo cáo hành chính theo tháng cần xác định theo ngày thực tế.']]
 sumsh.get_range('A4:N4').format={'fill':'#FFF1CF','font':{'color':'#755316','bold':True},'row_height':24}
 labels=['Mã chỉ tiêu','Nhóm','Tên chỉ tiêu','Đơn vị tính','Cách tính']+[f'Tháng {i}' for i in range(1,13)]+[f'Quý {i}' for i in ['I','II','III','IV']]+['6 tháng','9 tháng','Cả năm']
 assert len(labels)==24
 sumsh.get_range('A7:X7').values=[labels];style_header(sumsh.get_range('A7:X7'))
 sumsh.get_range(f'A8:E{end}').values=[[k,metric_group(m),m['name'],m.get('unit',''),m['rule']] for k,m in items]
 ranges=[];start=1
 for length in [4,4,5]*4:
  ranges.append((start,start+length-1));start+=length
 def agg_formula(row,metric_rule,w1,w2):
  lo=xcol(5+w1);hi=xcol(5+w2)
  ref=f"'NHAP_LIEU_52_TUAN'!{lo}{row}:{hi}{row}"
  if metric_rule=='PHÁT SINH':return f'=IF(COUNT({ref})=0,"",SUM({ref}))'
  # LOOKUP from last non-empty input; accepts 0; supports text labels as well.
  return f'=IF(COUNTA({ref})=0,"",LOOKUP(2,1/({ref}<>""),{ref}))'
 formulas=[]
 for r,(code_m,m) in enumerate(items,8):
  out=[]
  for a,b in ranges:out.append(agg_formula(r,m['rule'],a,b))
  for q in range(4):out.append(agg_formula(r,m['rule'],q*13+1,(q+1)*13))
  out.extend([agg_formula(r,m['rule'],1,26),agg_formula(r,m['rule'],1,39),agg_formula(r,m['rule'],1,52)])
  formulas.append(out)
 if formulas:sumsh.get_range(f'F8:X{end}').formulas=formulas
 sumsh.get_range('A:A').format.column_width=23;sumsh.get_range('B:B').format.column_width=22;sumsh.get_range('C:C').format.column_width=53
 sumsh.get_range('D:E').format.column_width=16;sumsh.get_range('F:X').format.column_width=14
 sumsh.get_range(f'F8:Q{end}').format.fill=PALE
 sumsh.get_range(f'R8:U{end}').format.fill='#F1E7FA'
 sumsh.get_range(f'V8:X{end}').format.fill=GREEN
 sumsh.freeze_panes.freeze_rows(7)
 guide.merge_cells('A1:G1');guide.get_range('A1').values=[['HƯỚNG DẪN DÙNG BIỂU EXCEL CƠ QUAN']];style_title(guide.get_range('A1:G1'))
 instructions=[
  ['01','Lưu file vào máy đơn vị; mở cùng file suốt năm báo cáo. Không đổi tên sheet NHAP_LIEU_52_TUAN.'],
  ['02','Chọn năm tại ô E2 của sheet NHAP_LIEU_52_TUAN. Tới cuối tuần nào chỉ nhập cột tuần tương ứng.'],
  ['03','PHÁT SINH = nhập số phát sinh riêng của tuần, Dashboard cộng lũy kế từ đầu năm.'],
  ['04','THỜI ĐIỂM = nhập số hiện có ở tuần chốt, Dashboard lấy số mới nhất, không cộng các tuần.'],
  ['05','TRẠNG THÁI = nhập trạng thái của kỳ; tránh nhập dữ liệu có thông tin cá nhân, bí mật.'],
  ['06','Nhập số 0 nếu đã báo cáo nhưng không phát sinh; để trống nếu chưa có thông tin.'],
  ['07','Nhấn Ctrl+S lưu file, mở Dashboard → Nạp Excel → chọn file → Kiểm tra → Xác nhận.'],
  ['08','Cơ quan nạp dữ liệu sẽ CHỜ DUYỆT. Tài khoản quản trị sau xác nhận mới công bố trực tiếp.'],
  ['09','File chỉ tổng hợp theo chu kỳ quản trị 4–4–5 tuần / quý. Đó không phải 12 tháng dương lịch.'],
  ['10','Đối với các chỉ tiêu ĐỀ XUẤT, cần đơn vị xác nhận chức năng, nguồn số liệu trước khi sử dụng để báo cáo chính thức.'],
  ['11','Nếu chỉ tiêu không thuộc đơn vị, không nhập số; liên hệ Văn phòng để điều chỉnh phân công mã trên Dashboard.'],
  ['12','Tránh gửi file có dữ liệu công vụ chưa được phép lên máy chủ ngoài phạm vi được duyệt.']
 ]
 guide.get_range(f'A3:B{2+len(instructions)}').values=instructions
 guide.get_range('A:A').format.column_width=9;guide.get_range('B:B').format.column_width=113
 guide.get_range(f'B3:B{2+len(instructions)}').format.wrap_text=True
 guide.get_range(f'A3:B{2+len(instructions)}').format.row_height=32
 path=DEST/f'BINH_MINH_{code}_52_TUAN_2025_2030.xlsx';SpreadsheetFile.export_xlsx(book).save(str(path))
 return {'agency':code,'name':label,'all_codes':len(items),'specialized':sum(m.get('status')=='DE_XUAT' for _,m in items),'path':str(path)}

manifest=[]
for code,name,_ in AGENCIES:
 out=make_one(code,name);manifest.append(out);print('DONE',out['agency'],out['all_codes'],flush=True)
out=make_one('ADMIN','Văn phòng Đảng ủy – số liệu 11 thôn');manifest.append(out);print('DONE ADMIN',out['all_codes'])
# Master workbook with consolidated catalogue for director approval (not a source of truth for import).
b=Workbook.create();sheet=b.worksheets.add('DANH_MUC_TOAN_XA');sheet.merge_cells('A1:H1');sheet.get_range('A1').values=[['ĐẢNG ỦY XÃ BÌNH MINH – DANH MỤC CHỈ TIÊU RÀ SOÁT 2025–2030']];style_title(sheet.get_range('A1:H1'))
sheet.get_range('A3:H3').values=[['Đơn vị','Mã chỉ tiêu','Nhóm','Tên chỉ tiêu','Đơn vị tính','Cách tính','Trạng thái','Ghi chú / nguồn đối chiếu']];style_header(sheet.get_range('A3:H3'))
master=[]
for a,n,_ in AGENCIES:
 for key,m in sort_metrics(a):
  if m.get('category') not in ('indicator','general','specialized'):continue
  proposed=m.get('status')=='DE_XUAT';master.append([n,key,metric_group(m),m['name'],m.get('unit',''),m['rule'],'CẦN ĐỐI CHIẾU' if proposed else 'ĐANG CÓ TRONG BIỂU',
 'Đề xuất theo chức năng, nhiệm vụ; xin cơ quan xác nhận' if proposed else 'Mã giữ nguyên từ mẫu chỉ tiêu cơ bản'])
sheet.get_range(f'A4:H{3+len(master)}').values=master
for col,w in [('A',35),('B',23),('C',25),('D',70),('E',17),('F',18),('G',20),('H',66)]:sheet.get_range(f'{col}:{col}').format.column_width=w
sheet.freeze_panes.freeze_rows(3)
ref=b.worksheets.add('CAN_CU');ref.get_range('A1:C1').values=[['Văn bản tham khảo','Đường dẫn','Giới hạn áp dụng']];style_header(ref.get_range('A1:C1'))
ref.get_range('A2:C4').values=[[i['name'],i['url'],'Văn bản khung; phải đối chiếu quyết định xã và các quy định mới'] for i in PROPOSALS['legal_references']]
ref.get_range('A:A').format.column_width=50;ref.get_range('B:B').format.column_width=120;ref.get_range('C:C').format.column_width=70
ref.get_range('A6').values=[['Ưu tiên tài liệu xã: Quy định chức năng/nhiệm vụ; quy chế làm việc; thông báo phân công; kế hoạch, chỉ tiêu được giao; báo cáo chuyên ngành.']]
tasks=b.worksheets.add('THEO_DOI_NHIEM_VU');tasks.get_range('A1:H1').values=[['Mã nhiệm vụ','Đơn vị chủ trì','Nhiệm vụ / đầu việc','Ngày giao','Hạn hoàn thành','Trạng thái','Kết quả / minh chứng','Ghi chú']];style_header(tasks.get_range('A1:H1'))
for col,w in [('A',18),('B',33),('C',70),('D',18),('E',18),('F',22),('G',50),('H',45)]:tasks.get_range(f'{col}:{col}').format.column_width=w
tasks.get_range('A2').values=[['(Nhập khi đã được giao nhiệm vụ chính thức)']]
tasks.get_range('A4').values=[['LƯU Ý: Bảng theo dõi nhiệm vụ hỗ trợ rà soát, chưa đồng bộ tự động vào Dashboard.']]
tasks.freeze_panes.freeze_rows(1)
masterpath=ROOT/'DANH_MUC_CHI_TIEU_DIEU_HANH_BINH_MINH_RA_SOAT.xlsx'
SpreadsheetFile.export_xlsx(b).save(str(masterpath))
(ROOT/'MANIFEST.json').write_text(json.dumps({'files':manifest,'master':masterpath.name,'note':PROPOSALS['status']},ensure_ascii=False,indent=2),encoding='utf8')
print('MASTER',len(master),'DONE')
