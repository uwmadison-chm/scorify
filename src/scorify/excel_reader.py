from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from openpyxl.worksheet.worksheet import Worksheet


class ExcelReader:
    """
    Reads rows from a worksheet as lists of strings. Like csv.reader, line_num
    is the 1-based number of the row most recently returned.
    """

    def __init__(self, sheet: "Worksheet") -> None:
        self.line_num = 0
        self.iterator = sheet.iter_rows(values_only=True)

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> list[str]:
        row = next(self.iterator)
        self.line_num += 1
        return ["" if cell is None else str(cell) for cell in row]
