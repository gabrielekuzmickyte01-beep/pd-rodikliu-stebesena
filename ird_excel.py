import io
import math
import re
from numbers import Real

import pandas as pd

INVISIBLE = str.maketrans('', '', '\u200b\u2060\ufeff')
NUMBER = re.compile(r'[+-]?(?:[0-9]+|[0-9]{1,3}(?: [0-9]{3})+)(?:[.,][0-9]+)?\Z')


def clean_numbers(series, label):
    def parse(value):
        if pd.isna(value):
            return 0.0
        if isinstance(value, Real) and not isinstance(value, bool):
            number = float(value)
        elif isinstance(value, str):
            text = re.sub(r'\s+', ' ', value.translate(INVISIBLE)).strip()
            if not text:
                return 0.0
            if not NUMBER.fullmatch(text):
                raise ValueError(f'{label}: neteisingas skaičius {value!r}')
            number = float(text.replace(' ', '').replace(',', '.'))
        else:
            raise ValueError(f'{label}: neteisingas skaičius {value!r}')
        if not math.isfinite(number):
            raise ValueError(f'{label}: nebaigtinis skaičius {value!r}')
        return number
    return series.map(parse).astype(float)


def read_ird_excel(content, engine):
    # pandas can turn genuine Excel error cells into NaN even with keep_default_na=False.
    raw = pd.read_excel(io.BytesIO(content), header=None, engine=engine, keep_default_na=False, dtype=object)
    errors = []
    if engine == 'openpyxl':
        from openpyxl import load_workbook
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            for row in book.worksheets[0].iter_rows():
                for cell in row:
                    if cell.data_type == 'e':
                        errors.append((cell.row - 1, cell.column - 1, str(cell.value)))
        finally:
            book.close()
    elif engine == 'xlrd':
        import xlrd
        book = xlrd.open_workbook(file_contents=content)
        try:
            sheet = book.sheet_by_index(0)
            for r in range(sheet.nrows):
                for c in range(sheet.row_len(r)):
                    cell = sheet.cell(r, c)
                    if cell.ctype == xlrd.XL_CELL_ERROR:
                        errors.append((r, c, xlrd.error_text_from_code.get(cell.value, '#EXCEL_ERROR!')))
        finally:
            book.release_resources()
    else:
        raise ValueError(f'Neatpažintas Excel variklis: {engine}')
    if errors:
        raw = raw.reindex(index=range(max(len(raw), max(r for r, _, _ in errors) + 1)), columns=range(max(raw.shape[1], max(c for _, c, _ in errors) + 1)), fill_value='')
        for r, c, error in errors:
            raw.iat[r, c] = error
    return raw
