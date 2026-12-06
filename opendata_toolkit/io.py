"""CSV and Excel file extraction and export utilities."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping, Sequence
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from .exceptions import DataExportError, DataReadError

DEFAULT_FALLBACK_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


@dataclass
class Dataset:
    """In-memory tabular dataset extracted from CSV or Excel files."""

    columns: list[str]
    rows: list[dict[str, Any]] = field(default_factory=list)
    source: str | None = None
    encoding: str | None = None
    sheet_name: str | None = None

    def __len__(self) -> int:
        return len(self.rows)

    def copy(self) -> "Dataset":
        """Return a shallow-copied Dataset with copied row dicts."""
        return Dataset(
            columns=list(self.columns),
            rows=[dict(row) for row in self.rows],
            source=self.source,
            encoding=self.encoding,
            sheet_name=self.sheet_name,
        )


def _deduplicate_header_sequence(raw_headers: Sequence[Any], strip_headers: bool) -> list[str]:
    """Ensure header names are non-empty strings and unique so no column is overwritten."""
    seen: dict[str, int] = {}
    result: list[str] = []

    for idx, raw in enumerate(raw_headers, start=1):
        name = "" if raw is None else str(raw)
        if strip_headers:
            name = name.strip()
        if not name:
            name = f"column_{idx}"

        count = seen.get(name, 0) + 1
        seen[name] = count
        if count == 1:
            result.append(name)
        else:
            candidate = f"{name}_{count}"
            while candidate in seen:
                count += 1
                candidate = f"{name}_{count}"
            seen[candidate] = 1
            result.append(candidate)

    return result


def _detect_delimiter(sample: str) -> str:
    """Detect CSV delimiter safely, defaulting to comma for single-column or ambiguous input."""
    if not sample.strip():
        return ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        return ","


def read_csv(
    path: str | Path,
    *,
    encoding: str | None = None,
    fallback_encodings: Sequence[str] = DEFAULT_FALLBACK_ENCODINGS,
    delimiter: str | None = None,
    strip_headers: bool = True,
) -> Dataset:
    """Read a CSV/TSV file into a Dataset with encoding fallback and clear errors."""
    file_path = Path(path)
    if not file_path.exists():
        raise DataReadError(f"CSV file not found: {file_path}")
    if not file_path.is_file():
        raise DataReadError(f"Expected a file path, got directory or special file: {file_path}")

    encodings_to_try = [encoding] if encoding else list(fallback_encodings)
    raw_text: str | None = None
    used_encoding: str | None = None
    last_decode_error: UnicodeDecodeError | None = None

    for enc in encodings_to_try:
        try:
            raw_text = file_path.read_text(encoding=enc)
            used_encoding = enc
            break
        except UnicodeDecodeError as exc:
            last_decode_error = exc
        except OSError as exc:
            raise DataReadError(f"Unable to read CSV file '{file_path}': {exc}") from exc

    if raw_text is None:
        raise DataReadError(
            f"Unable to decode CSV file '{file_path}' using encodings {encodings_to_try}: "
            f"{last_decode_error}"
        )

    if not raw_text.strip():
        return Dataset(columns=[], rows=[], source=str(file_path), encoding=used_encoding)

    chosen_delimiter = delimiter if delimiter is not None else _detect_delimiter(raw_text[:4096])

    try:
        reader = csv.reader(raw_text.splitlines(), delimiter=chosen_delimiter)
        raw_rows = list(reader)
    except csv.Error as exc:
        raise DataReadError(f"Failed to parse CSV file '{file_path}': {exc}") from exc

    if not raw_rows:
        return Dataset(columns=[], rows=[], source=str(file_path), encoding=used_encoding)

    columns = _deduplicate_header_sequence(raw_rows[0], strip_headers=strip_headers)
    rows: list[dict[str, Any]] = []

    for row_values in raw_rows[1:]:
        # Skip completely blank lines in CSV files
        if not row_values or all(cell == "" for cell in row_values):
            continue

        row_dict: dict[str, Any] = {}
        for index, col_name in enumerate(columns):
            row_dict[col_name] = row_values[index] if index < len(row_values) else ""

        if len(row_values) > len(columns):
            for extra_idx in range(len(columns), len(row_values)):
                extra_col = f"extra_column_{extra_idx + 1}"
                if extra_col not in columns:
                    columns.append(extra_col)
                row_dict[extra_col] = row_values[extra_idx]

        rows.append(row_dict)

    # Ensure earlier rows also contain any dynamically discovered extra columns
    if any(len(r) < len(columns) for r in rows):
        for r in rows:
            for col in columns:
                r.setdefault(col, "")

    return Dataset(
        columns=columns,
        rows=rows,
        source=str(file_path),
        encoding=used_encoding,
    )


def read_excel(
    path: str | Path,
    *,
    sheet_name: str | None = None,
    header_row: int = 1,
    strip_headers: bool = True,
) -> Dataset:
    """Read an Excel (.xlsx/.xlsm) worksheet into a Dataset."""
    if header_row < 1:
        raise ValueError("header_row must be >= 1")

    file_path = Path(path)
    if not file_path.exists():
        raise DataReadError(f"Excel file not found: {file_path}")
    if not file_path.is_file():
        raise DataReadError(f"Expected a file path, got directory or special file: {file_path}")

    wb = None
    try:
        wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
        available_sheets = wb.sheetnames
        if not available_sheets:
            raise DataReadError(f"Excel workbook '{file_path}' contains no worksheets.")

        target_sheet = sheet_name or available_sheets[0]
        if target_sheet not in available_sheets:
            raise DataReadError(
                f"Sheet '{target_sheet}' not found in '{file_path}'. "
                f"Available sheets: {', '.join(available_sheets)}"
            )

        ws = wb[target_sheet]
        rows_iter = ws.iter_rows(min_row=header_row, values_only=True)
        raw_header = next(rows_iter, None)
        if raw_header is None or all(cell is None or str(cell).strip() == "" for cell in raw_header):
            return Dataset(columns=[], rows=[], source=str(file_path), sheet_name=target_sheet)

        # Trim trailing empty header cells
        header_list = list(raw_header)
        while header_list and (header_list[-1] is None or str(header_list[-1]).strip() == ""):
            header_list.pop()

        columns = _deduplicate_header_sequence(header_list, strip_headers=strip_headers)
        rows: list[dict[str, Any]] = []

        for raw_row in rows_iter:
            if raw_row is None or all(
                cell is None or (isinstance(cell, str) and cell.strip() == "") for cell in raw_row
            ):
                continue

            row_dict: dict[str, Any] = {}
            for idx, col_name in enumerate(columns):
                val = raw_row[idx] if idx < len(raw_row) else None
                row_dict[col_name] = val
            rows.append(row_dict)

        return Dataset(
            columns=columns,
            rows=rows,
            source=str(file_path),
            sheet_name=target_sheet,
        )
    except DataReadError:
        raise
    except (InvalidFileException, BadZipFile, KeyError, OSError) as exc:
        raise DataReadError(f"Unable to read Excel file '{file_path}': {exc}") from exc
    finally:
        if wb is not None:
            wb.close()


def _extract_columns_and_rows(
    data: Dataset | Sequence[Mapping[str, Any]],
    columns: Sequence[str] | None = None,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Normalize Dataset or sequence of mappings into (columns, row_dicts)."""
    if isinstance(data, Dataset):
        rows = [dict(r) for r in data.rows]
        inferred_cols = list(columns) if columns is not None else list(data.columns)
    else:
        rows = [dict(r) for r in data]
        if columns is not None:
            inferred_cols = list(columns)
        else:
            inferred_cols = []
            seen: set[str] = set()
            for row in rows:
                for key in row.keys():
                    key_str = str(key)
                    if key_str not in seen:
                        seen.add(key_str)
                        inferred_cols.append(key_str)
    return inferred_cols, rows


def _serialize_csv_value(value: Any) -> str:
    """Convert Python values into clean CSV string representations."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def export_csv(
    data: Dataset | Sequence[Mapping[str, Any]],
    path: str | Path,
    *,
    columns: Sequence[str] | None = None,
    encoding: str = "utf-8",
    include_bom: bool = False,
) -> Path:
    """Export records or a Dataset to a CSV file."""
    out_path = Path(path)
    cols, rows = _extract_columns_and_rows(data, columns=columns)

    if not cols and not rows:
        raise DataExportError("Cannot export CSV: dataset has no columns or rows.")

    actual_encoding = "utf-8-sig" if include_bom and encoding.lower() == "utf-8" else encoding

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding=actual_encoding, newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(cols)
            for row in rows:
                writer.writerow([_serialize_csv_value(row.get(col)) for col in cols])
    except OSError as exc:
        raise DataExportError(f"Failed to write CSV file '{out_path}': {exc}") from exc

    return out_path


def export_excel(
    data: Dataset | Sequence[Mapping[str, Any]],
    path: str | Path,
    *,
    sheet_name: str = "Cleaned Data",
    columns: Sequence[str] | None = None,
    freeze_header: bool = True,
    auto_filter: bool = True,
) -> Path:
    """Export records or a Dataset to an Excel (.xlsx) workbook."""
    out_path = Path(path)
    cols, rows = _extract_columns_and_rows(data, columns=columns)

    if not cols and not rows:
        raise DataExportError("Cannot export Excel workbook: dataset has no columns or rows.")

    if out_path.suffix.lower() not in {".xlsx", ".xlsm"}:
        raise DataExportError(
            f"Unsupported Excel output extension '{out_path.suffix}'. Use '.xlsx'."
        )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31] if sheet_name else "Sheet1"

    ws.append(cols)
    for row in rows:
        ws.append([row.get(col) for col in cols])

    if freeze_header and cols:
        ws.freeze_panes = "A2"

    if auto_filter and cols:
        last_col = get_column_letter(len(cols))
        last_row = max(len(rows) + 1, 1)
        ws.auto_filter.ref = f"A1:{last_col}{last_row}"

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(out_path)
    except OSError as exc:
        raise DataExportError(f"Failed to write Excel file '{out_path}': {exc}") from exc
    finally:
        wb.close()

    return out_path
