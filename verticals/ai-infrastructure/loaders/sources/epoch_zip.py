"""Shared reading of Epoch AI's zipped datasets: pick CSV files out of a zip, rename and check their columns."""

from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import date
from pathlib import Path

from loaders.sources.epoch_gpu_clusters import _number
from loaders.sources.http import get

TIMEOUT = 120


def fetch(url: str) -> bytes:
    return get(url, timeout=TIMEOUT).content


def fingerprint(*blobs: bytes) -> str:
    """A short fingerprint of the files' contents, so a load happens whenever Epoch changes one of them."""
    digest = hashlib.sha256()
    for blob in blobs:
        digest.update(hashlib.sha256(blob).digest())
    return digest.hexdigest()[:12]


def member(blob: bytes, name: str) -> str:
    """The text of the CSV file `name` inside the zip, wherever it sits in the zip's folders."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        found = [n for n in archive.namelist() if n.rsplit("/", 1)[-1] == name]
        if not found:
            raise ValueError(f"{name} is not in the zip")
        return archive.read(found[0]).decode("utf-8-sig")


def parse(text: str, columns: dict[str, str], *, numbers: set[str], dates: set[str], label: str) -> list[list[str]]:
    """Rows with the columns renamed by `columns` (raw name: Epoch's heading). Numbers must be plain decimals once
    exponents are expanded, and dates must be ISO dates; a blank is kept as blank. A missing heading stops the load."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [h for h in columns.values() if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"{label}: missing columns: {missing}")
    out = []
    for i, row in enumerate(reader, start=2):
        values = []
        for column, heading in columns.items():
            value = (row[heading] or "").strip()
            where = f"{label} line {i}, {heading}"
            if column in numbers:
                value = _number(value.replace(",", ""), where)
            elif column in dates and value:
                try:
                    value = date.fromisoformat(value[:10]).isoformat()
                except ValueError as error:
                    raise ValueError(f"{where}: {value!r} is not a date") from error
            values.append(value)
        out.append(values)
    return out


def write(rows: list[list[str]], target: Path) -> Path:
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return target
