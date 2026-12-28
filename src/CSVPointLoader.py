import csv
import os
from typing import Any, Dict, Iterator, List, Tuple, Union

from src.Plane import InvalidPlane, Plane


class CSVPointLoader:
    """
    Reads planes from a CSV file. After the header, each row is one plane:
    the number of its points, and x, y, z of each point. Rows that start with # are ignored.
    """

    def __init__(self, file_path: str):
        self.file_path = file_path

    def _rows(self) -> Iterator[Tuple[int, List[str]]]:
        """The line number and the values of each row, without the header, comments and empty rows."""
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"CSV file not found at: {self.file_path}")

        with open(self.file_path, mode='r', encoding='utf-8') as file:
            for line_number, row in enumerate(csv.reader(file), 1):
                values = [item.strip() for item in row if item.strip()]
                if line_number > 1 and values and not values[0].startswith('#'):
                    yield line_number, values

    @staticmethod
    def _read_points(values: List[str]) -> List[Tuple[float, float, float]]:
        """Converts the values of one row to points."""
        try:
            count = int(values[0])
        except ValueError:
            raise ValueError(f"The number of points '{values[0]}' is not an integer.") from None
        if len(values) - 1 != count * 3:
            raise ValueError(f"Expected {count} points ({count * 3} values), but received {len(values) - 1} values.")
        numbers = []
        for value in values[1:]:
            try:
                numbers.append(float(value))
            except ValueError:
                raise ValueError(f"'{value}' is not a number.") from None
        return list(zip(numbers[0::3], numbers[1::3], numbers[2::3]))

    def load_points(self) -> List[Dict[str, Any]]:
        """The points of all the rows. Raises a ValueError with the line number if a row cannot be read."""
        rows_data = []
        for line_number, values in self._rows():
            try:
                points = self._read_points(values)
            except ValueError as error:
                raise ValueError(f"Line {line_number}: {error}") from None
            rows_data.append({"point_count": len(points), "points": points})
        return rows_data

    def load_planes(self) -> List[Union[Plane, InvalidPlane]]:
        """One item for each row, in the order of the file. A bad row does not stop the others."""
        planes = []
        for line_number, values in self._rows():
            try:
                planes.append(Plane(self._read_points(values)))
            except ValueError as error:
                planes.append(InvalidPlane(line_number, str(error)))
        return planes
