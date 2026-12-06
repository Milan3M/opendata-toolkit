"""Tests for CSV and Excel reading and exporting."""

from pathlib import Path

import openpyxl
import pytest

from opendata_toolkit.exceptions import DataExportError, DataReadError
from opendata_toolkit.io import Dataset, export_csv, export_excel, read_csv, read_excel


def test_read_csv_bom_and_whitespace_headers(tmp_path: Path) -> None:
    csv_file = tmp_path / "bom.csv"
    csv_file.write_text("\ufeff  Name , Email , Name \nAlice,a@example.com,A\n", encoding="utf-8")

    ds = read_csv(csv_file)
    assert ds.columns == ["Name", "Email", "Name_2"]
    assert ds.rows == [{"Name": "Alice", "Email": "a@example.com", "Name_2": "A"}]


def test_read_csv_semicolon_delimiter_and_cp1252_fallback(tmp_path: Path) -> None:
    csv_file = tmp_path / "latin.csv"
    csv_file.write_bytes("city;notes\nMünchen;Café\n".encode("cp1252"))

    ds = read_csv(csv_file)
    assert ds.encoding == "cp1252"
    assert ds.columns == ["city", "notes"]
    assert ds.rows[0]["city"] == "München"


def test_read_csv_empty_file_returns_empty_dataset(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")

    ds = read_csv(empty_file)
    assert ds.columns == []
    assert ds.rows == []


def test_read_csv_missing_file_raises_error(tmp_path: Path) -> None:
    with pytest.raises(DataReadError, match="CSV file not found"):
        read_csv(tmp_path / "does_not_exist.csv")


def test_read_excel_and_export_roundtrip(tmp_path: Path) -> None:
    xlsx_in = tmp_path / "input.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Records"
    ws.append(["id", "email"])
    ws.append([1, "user@example.com"])
    ws.append([None, None])  # blank row should be skipped
    ws.append([2, "second@example.com"])
    wb.save(xlsx_in)
    wb.close()

    ds = read_excel(xlsx_in, sheet_name="Records")
    assert ds.columns == ["id", "email"]
    assert len(ds.rows) == 2

    csv_out = export_csv(ds, tmp_path / "out" / "cleaned.csv")
    xlsx_out = export_excel(ds, tmp_path / "out" / "cleaned.xlsx")

    assert csv_out.exists()
    assert xlsx_out.exists()

    reloaded = read_excel(xlsx_out, sheet_name="Cleaned Data")
    assert reloaded.columns == ["id", "email"]
    assert len(reloaded.rows) == 2


def test_read_excel_missing_sheet_and_corrupted_file(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "sheets.xlsx"
    wb = openpyxl.Workbook()
    wb.active.title = "Alpha"
    wb.save(xlsx_path)
    wb.close()

    with pytest.raises(DataReadError, match="Available sheets: Alpha"):
        read_excel(xlsx_path, sheet_name="MissingSheet")

    corrupt = tmp_path / "corrupt.xlsx"
    corrupt.write_text("not actually a zip archive", encoding="utf-8")
    with pytest.raises(DataReadError, match="Unable to read Excel file"):
        read_excel(corrupt)


def test_export_errors_on_empty_or_bad_extension(tmp_path: Path) -> None:
    empty = Dataset(columns=[], rows=[])
    with pytest.raises(DataExportError, match="no columns or rows"):
        export_csv(empty, tmp_path / "empty.csv")

    valid = Dataset(columns=["a"], rows=[{"a": 1}])
    with pytest.raises(DataExportError, match="Unsupported Excel output extension"):
        export_excel(valid, tmp_path / "bad.txt")
