"""Render calendar files from the same authorized rows as the calendar."""
from io import BytesIO
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
from docx import Document
from docx.shared import Cm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn

HEAD=['Ngày','Thời gian','Nội dung','Chủ trì','Thành phần','Địa điểm','Chuẩn bị','Trạng thái','Ghi chú']
def day_label(d):
    x=date.fromisoformat(d)
    return ['Thứ Hai','Thứ Ba','Thứ Tư','Thứ Năm','Thứ Sáu','Thứ Bảy','Chủ nhật'][x.weekday()]+' '+x.strftime('%d/%m/%Y')
def values(e,labels):
    return [day_label(e['day']),e['start']+' – '+e['end'],e['title'],e['host'],e['people'],e['place'],e['prepare'],labels[e['status']],e['note']]
def export_calendar(rows,start,end,fmt,labels):
    out=BytesIO()
    if fmt=='xlsx':
        wb=Workbook();ws=wb.active;ws.title='LICH_CONG_TAC';ws.append(HEAD)
        for e in rows:
            ws.append(values(e,labels))
            for c in ws[ws.max_row]:c.data_type='s'
        for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='9F242A')
        for i,w in enumerate([26,20,65,30,45,35,35,20,45],1):ws.column_dimensions[get_column_letter(i)].width=w
        for row in ws.iter_rows():
            for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
        ws.freeze_panes='C2';ws.auto_filter.ref=ws.dimensions
        info=wb.create_sheet('PHAM_VI');info.append(['Từ ngày',start]);info.append(['Đến ngày',end]);info.append(['Phạm vi','Lịch được phép phổ biến; không gồm lịch nội bộ, dự kiến hoặc đề xuất'])
        wb.save(out);mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        d=Document();sec=d.sections[0];sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Cm(29.7);sec.page_height=Cm(21);sec.top_margin=Cm(2);sec.bottom_margin=Cm(2);sec.left_margin=Cm(2);sec.right_margin=Cm(2)
        st=d.styles['Normal'];st.font.name='Times New Roman';st.font.size=Pt(12);st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Times New Roman')
        t=d.add_table(rows=1,cols=2)
        for cell,txt in zip(t.rows[0].cells,['ĐẢNG BỘ TỈNH QUẢNG NGÃI\nĐẢNG ỦY XÃ BÌNH MINH\n*','ĐẢNG CỘNG SẢN VIỆT NAM\nBình Minh, ngày ... tháng ... năm ...']):
            p=cell.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run(txt).bold=True
        p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run('LỊCH CÔNG TÁC').bold=True
        p=d.add_paragraph('của Thường trực Đảng ủy\nTừ ngày '+date.fromisoformat(start).strftime('%d/%m/%Y')+' đến ngày '+date.fromisoformat(end).strftime('%d/%m/%Y'));p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        table=d.add_table(rows=1,cols=9);table.style='Table Grid'
        for cell,txt in zip(table.rows[0].cells,HEAD):cell.paragraphs[0].add_run(txt).bold=True
        for e in rows:
            for c,v in zip(table.add_row().cells,values(e,labels)):c.text=v
        if not rows:d.add_paragraph('Chưa có lịch được công bố trong khoảng thời gian đã chọn.')
        d.add_paragraph('Bản xuất từ hệ thống – kiểm tra, hoàn thiện và trình ký trước khi phát hành.')
        d.save(out);mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    out.seek(0);return out,mime
