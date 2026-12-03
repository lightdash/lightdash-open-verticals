"""An in-memory stand-in for the BigQuery wrapper, used by loader tests."""

from __future__ import annotations

import csv
from pathlib import Path


class FakeWarehouse:
    def __init__(self):
        self.tables: dict[str, list[list[str]]] = {}
        self.log: list[dict] = []

    def load_file(self, table, file: Path, schema, *, skip_leading_rows=0, encoding="UTF-8"):
        with Path(file).open(newline="", encoding=encoding) as handle:
            rows = list(csv.reader(handle))[skip_leading_rows:]
        self.tables[table] = rows
        return len(rows)

    def row_count(self, table):
        return len(self.tables[table]) if table in self.tables else None

    def replace_with(self, source, target):
        self.tables[target] = self.tables.pop(source)

    def drop(self, table):
        self.tables.pop(table, None)

    def append_log(self, row):
        self.log.append(row)

    def read_log(self):
        return list(self.log)
