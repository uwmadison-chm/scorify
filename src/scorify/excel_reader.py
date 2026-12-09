from typing import Self

from openpyxl.worksheet.worksheet import Worksheet


class ExcelReader:
    """
    We need to mimic csv.Reader's line_num property on row_values

    NOTE: This is not working correctly yet
    """

    def __init__(self, sheet: Worksheet) -> None:
        self.sheet = sheet
        self.line_num = -1
        self.iterator = sheet.iter_rows(values_only=True)

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> list[str]:
        self.line_num += 1
        if self.line_num >= self.sheet.max_row:
            raise StopIteration()

        def xstr(s: object) -> str:
            if s is None:
                return ""
            return str(s)

        # list, because openpyxl seems to build a tuple
        return list(map(xstr, next(self.iterator)))
