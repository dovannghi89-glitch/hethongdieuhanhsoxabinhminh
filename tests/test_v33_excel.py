import unittest
from pathlib import Path
from decimal import Decimal
from openpyxl import load_workbook
from app.core import AGENCIES, METRICS, DERIVED_CODES
from app.cumulative33 import convert, cumulative_input, cumulative_values
from app.plans33_excel import make_workbook, plan_column
from app.excel_io import read_xlsx
from app.plans33_rules import progress

ROOT=Path(__file__).resolve().parents[1]
def eligible(c,m):
    return c not in DERIVED_CODES and len(c)<=30 and m['rule']!='TRẠNG THÁI'

class CumulativeTests(unittest.TestCase):
    def test_conversion(self):
        m={'X':{'rule':'PHÁT SINH'}}
        self.assertEqual(convert([(1,'X','2'),(2,'X','5'),(4,'X','10')],{},m,[1,2,3,4]),[(1,'X','2'),(2,'X','3'),(4,'X','5')])
        self.assertEqual(convert([(2,'X','5')],{(1,'X'):'2'},m,[2]),[(2,'X','3')])
        self.assertEqual(convert([(2,'X','2')],{(1,'X'):'2'},m,[2]),[(2,'X','0')])
        with self.assertRaises(ValueError):convert([(2,'X','1')],{(1,'X'):'2'},m,[2])
        with self.assertRaises(ValueError):convert([(1,'X','3')],{(1,'X'):'2',(2,'X'):'3'},m,[1])
        self.assertEqual(cumulative_values({(1,'X'):'2',(2,'X'):'3'},'X'),{1:Decimal(2),2:Decimal(5)})
    def test_progress(self):
        self.assertEqual(progress('20','25','higher')['percent'],'80.0')
        self.assertEqual(progress('2.8','3','lower')['status'],'met')
        self.assertIsNone(progress('0','0','higher')['percent'])
        self.assertEqual(progress(None,'25','higher')['status'],'missing')
    def test_all_agency_templates(self):
        self.assertEqual(len(AGENCIES),17)
        for agency,_,_ in AGENCIES:
            with self.subTest(agency=agency):
                path=ROOT/'agency_templates'/f'BINH_MINH_{agency}_52_TUAN_2025_2030.xlsx'
                self.assertTrue(path.is_file(),str(path))
                original=load_workbook(path)
                ws=original['NHAP_LIEU_52_TUAN']
                codes=[str(ws.cell(i,1).value or '').strip() for i in range(8,ws.max_row+1)]
                available=[c for c in codes if c in METRICS and METRICS[c]['agency_code']==agency and eligible(c,METRICS[c])]
                self.assertTrue(available)
                code=available[0]
                out=make_workbook(path,agency,2027,METRICS,{code:'25'},{(1,code):'2',(2,code):'3'},eligible)
                cells=read_xlsx(out.getvalue())['NHAP_LIEU_52_TUAN']
                self.assertEqual(cells['B3'],agency)
                self.assertEqual(cells['E2'],'2027')
                self.assertTrue(cumulative_input(cells))
                col=plan_column(cells)
                self.assertIsNotNone(col)
                row=codes.index(code)+8
                self.assertEqual(cells[f'{col}{row}'],'25')
                self.assertEqual(cells[f'F{row}'],'2')
                self.assertEqual(cells[f'G{row}'],'5' if METRICS[code]['rule']=='PHÁT SINH' else '3')
                for w in range(1,53):
                    from openpyxl.utils import get_column_letter
                    self.assertEqual(cells[f'{get_column_letter(w+5)}7'],f'T{w:02d}')

if __name__=='__main__':unittest.main()
