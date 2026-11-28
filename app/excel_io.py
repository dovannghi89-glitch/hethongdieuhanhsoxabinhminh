"""Safe, read-only OOXML cell extraction from the retained 52-week template.
No workbook editing and no macro/external link execution.
"""
from io import BytesIO
from zipfile import ZipFile,BadZipFile
from xml.etree import ElementTree as ET
from pathlib import PurePosixPath

NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}

def read_xlsx(content):
    if len(content)>10*1024*1024:raise ValueError('Tệp Excel vượt giới hạn 10 MB')
    try:z=ZipFile(BytesIO(content))
    except BadZipFile:raise ValueError('Tệp không phải định dạng XLSX hợp lệ')
    with z:
        names=z.namelist()
        if any('vbaProject' in x for x in names):raise ValueError('Không hỗ trợ tệp có macro')
        if sum(i.file_size for i in z.infolist())>60*1024*1024:raise ValueError('Tệp quá lớn sau giải nén')
        if 'xl/workbook.xml' not in names:raise ValueError('Tệp thiếu cấu trúc bảng tính')
        workbook=ET.fromstring(z.read('xl/workbook.xml'))
        relations=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        targets={x.attrib['Id']:x.attrib['Target'] for x in relations}
        shared=[]
        if 'xl/sharedStrings.xml' in names:
            root=ET.fromstring(z.read('xl/sharedStrings.xml'))
            shared=[''.join(x.text or '' for x in item.findall('.//m:t',NS)) for item in root.findall('m:si',NS)]
        result={}
        for sh in workbook.findall('.//m:sheets/m:sheet',NS):
            name=sh.get('name');target=targets.get(sh.get('{'+NS['r']+'}id'),'')
            path=('xl/'+target.lstrip('/')) if not target.startswith('/') else target.lstrip('/')
            if path not in names:continue
            root=ET.fromstring(z.read(path));data={}
            for row in root.findall('.//m:sheetData/m:row',NS):
                for c in row.findall('m:c',NS):
                    addr=c.get('r');value=c.findtext('m:v',None,NS)
                    if c.find('m:f',NS) is not None:data.setdefault('__FORMULAS__',[]).append(addr)
                    if c.get('t')=='s' and value is not None:value=shared[int(value)]
                    elif c.get('t')=='inlineStr':value=''.join(x.text or '' for x in c.findall('.//m:t',NS))
                    elif c.get('t')=='b' and value is not None:value='1' if value=='1' else '0'
                    if value is not None and str(value).strip()!='':data[addr]=str(value).strip()
            result[name]=data
        return result
