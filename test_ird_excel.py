import io
import unittest
import pandas as pd
from openpyxl import Workbook
from ird_excel import clean_numbers, read_ird_excel


class TestIRDExcel(unittest.TestCase):
    def test_valid(self):
        cases = [(None, 0), ('', 0), (' \t\n', 0), ('\u00a0\u202f\u200b\ufeff\u2060', 0), (' 125 ', 125), ('1 250', 1250), ('1\u202f250,35', 1250.35), ('12,35', 12.35), (-2.5, -2.5), ('-2.5', -2.5), (0, 0)]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(clean_numbers(pd.Series([value]), 'test').iloc[0], expected)

    def test_invalid(self):
        for value in ['#VALUE!', '#DIV/0!', '#N/A', 'N/A', 'NA', 'NaN', 'abc', '1 2', '1,2.3', '12%', 'inf', float('inf'), True]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    clean_numbers(pd.Series([value], dtype=object), 'test')

    def test_real_excel_errors(self):
        book = Workbook()
        sheet = book.active
        for i, value in enumerate(['  ', '1\u00a0250,35', '#DIV/0!', '#VALUE!', '#N/A', 'NA', None, 42], 1):
            sheet.cell(i, 1, value)
        stream = io.BytesIO()
        book.save(stream)
        raw = read_ird_excel(stream.getvalue(), 'openpyxl')
        self.assertEqual(clean_numbers(raw.iloc[[0, 1, 6, 7], 0], 'test').tolist(), [0, 1250.35, 0, 42])
        for i in [2, 3, 4, 5]:
            with self.assertRaises(ValueError):
                clean_numbers(raw.iloc[[i], 0], 'test')


if __name__ == '__main__':
    unittest.main()
