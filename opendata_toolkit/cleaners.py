"""Data cleaning, normalization, missing value handling, and deduplication utilities."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any, Mapping, Sequence, overload

from .io import Dataset

DEFAULT_MISSING_MARKERS: tuple[str, ...] = (
    "",
    "na",
    "n/a",
    "null",
    "none",
    "nan",
    "-",
)

DEFAULT_DATE_INPUT_FORMATS: tuple[str, ...] = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%m-%d-%Y",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y-%m-%d %H:%M:%S",
    "%b %d, %Y",
    "%b %d %Y",
    "%d %b %Y",
)

_NON_ALNUM_RE = re.compile(r"[^0-9a-zA-Z]+")
_MULTI_SPACE_RE = re.compile(r"\s+")


def clean_column_name(name: str, *, case: str = "snake") -> str:
    """Normalize a single column header string into a clean identifier."""
    text = str(name).strip()
    if case == "snake":
        # Split camelCase / PascalCase boundaries before replacing punctuation
        text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
        text = _NON_ALNUM_RE.sub("_", text).strip("_").lower()
        return text or "column"
    if case == "lower":
        return _MULTI_SPACE_RE.sub(" ", text).lower() or "column"
    if case == "title":
        return _MULTI_SPACE_RE.sub(" ", text).title() or "Column"
    raise ValueError(f"Unsupported column case '{case}'. Expected 'snake', 'lower', or 'title'.")


def clean_column_names(columns: Sequence[str], *, case: str = "snake") -> list[str]:
    """Normalize a list of column headers while preserving uniqueness."""
    cleaned: list[str] = []
    seen: dict[str, int] = {}

    for idx, col in enumerate(columns, start=1):
        base = clean_column_name(col, case=case)
        if base == "column" and not str(col).strip():
            base = f"column_{idx}"

        count = seen.get(base, 0) + 1
        seen[base] = count
        if count == 1:
            cleaned.append(base)
        else:
            candidate = f"{base}_{count}"
            while candidate in seen:
                count += 1
                candidate = f"{base}_{count}"
            seen[candidate] = 1
            cleaned.append(candidate)

    return cleaned


@overload
def normalize_columns(data: Dataset, *, case: str = "snake") -> Dataset: ...


@overload
def normalize_columns(
    data: Sequence[Mapping[str, Any]], *, case: str = "snake"
) -> list[dict[str, Any]]: ...


def normalize_columns(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    case: str = "snake",
) -> Dataset | list[dict[str, Any]]:
    """Normalize all column names across a Dataset or list of row mappings."""
    if isinstance(data, Dataset):
        old_cols = list(data.columns)
        new_cols = clean_column_names(old_cols, case=case)
        mapping = dict(zip(old_cols, new_cols))
        new_rows = [{mapping.get(k, k): v for k, v in row.items()} for row in data.rows]
        return Dataset(
            columns=new_cols,
            rows=new_rows,
            source=data.source,
            encoding=data.encoding,
            sheet_name=data.sheet_name,
        )

    rows = [dict(r) for r in data]
    if not rows:
        return []
    raw_cols: list[str] = []
    seen: set[str] = set()
    for r in rows:
        for k in r.keys():
            ks = str(k)
            if ks not in seen:
                seen.add(ks)
                raw_cols.append(ks)
    new_cols = clean_column_names(raw_cols, case=case)
    mapping = dict(zip(raw_cols, new_cols))
    return [{mapping.get(str(k), str(k)): v for k, v in row.items()} for row in rows]


def is_missing(
    value: Any,
    *,
    missing_markers: Sequence[str] = DEFAULT_MISSING_MARKERS,
) -> bool:
    """Return True if value represents a missing or empty entry."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str):
        normalized = value.strip().lower()
        markers = {m.strip().lower() for m in missing_markers}
        return normalized in markers
    return False


@overload
def handle_missing_values(
    data: Dataset,
    *,
    strategy: str = "fill",
    fill_value: Any = "",
    column_fills: Mapping[str, Any] | None = None,
    columns: Sequence[str] | None = None,
    drop_how: str = "any",
    missing_markers: Sequence[str] = DEFAULT_MISSING_MARKERS,
) -> Dataset: ...


@overload
def handle_missing_values(
    data: Sequence[Mapping[str, Any]],
    *,
    strategy: str = "fill",
    fill_value: Any = "",
    column_fills: Mapping[str, Any] | None = None,
    columns: Sequence[str] | None = None,
    drop_how: str = "any",
    missing_markers: Sequence[str] = DEFAULT_MISSING_MARKERS,
) -> list[dict[str, Any]]: ...


def handle_missing_values(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    strategy: str = "fill",
    fill_value: Any = "",
    column_fills: Mapping[str, Any] | None = None,
    columns: Sequence[str] | None = None,
    drop_how: str = "any",
    missing_markers: Sequence[str] = DEFAULT_MISSING_MARKERS,
) -> Dataset | list[dict[str, Any]]:
    """Handle missing values across rows using 'fill', 'drop_row', or 'normalize'."""
    if strategy not in {"fill", "drop_row", "normalize"}:
        raise ValueError(
            f"Unsupported missing-value strategy '{strategy}'. "
            "Use 'fill', 'drop_row', or 'normalize'."
        )
    if drop_how not in {"any", "all"}:
        raise ValueError("drop_how must be 'any' or 'all'.")

    is_dataset = isinstance(data, Dataset)
    rows = [dict(r) for r in (data.rows if is_dataset else data)]
    all_cols = list(data.columns) if is_dataset else (list(rows[0].keys()) if rows else [])
    target_cols = list(columns) if columns is not None else all_cols

    unknown_cols = [c for c in target_cols if all_cols and c not in all_cols]
    if unknown_cols:
        raise ValueError(f"Unknown columns specified for missing value handling: {unknown_cols}")

    fills = dict(column_fills or {})
    cleaned_rows: list[dict[str, Any]] = []

    for row in rows:
        cols_to_check = target_cols if target_cols else list(row.keys())
        missing_flags = [
            is_missing(row.get(col), missing_markers=missing_markers) for col in cols_to_check
        ]

        if strategy == "drop_row":
            should_drop = any(missing_flags) if drop_how == "any" else all(missing_flags)
            if not should_drop:
                cleaned_rows.append(row)
            continue

        updated = dict(row)
        for col in cols_to_check:
            if is_missing(updated.get(col), missing_markers=missing_markers):
                if strategy == "normalize":
                    updated[col] = None
                else:
                    updated[col] = fills.get(col, fill_value)
        cleaned_rows.append(updated)

    if is_dataset:
        return Dataset(
            columns=list(data.columns),
            rows=cleaned_rows,
            source=data.source,
            encoding=data.encoding,
            sheet_name=data.sheet_name,
        )
    return cleaned_rows


def _parse_date_value(
    value: Any,
    *,
    input_formats: Sequence[str] = DEFAULT_DATE_INPUT_FORMATS,
    output_format: str = "%Y-%m-%d",
) -> Any:
    """Attempt to standardize date/datetime values to output_format string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime(output_format)
    if isinstance(value, date):
        return value.strftime(output_format)
    if not isinstance(value, str):
        return value

    text = value.strip()
    if not text:
        return ""

    # Try ISO 8601 first
    try:
        parsed_iso = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed_iso.strftime(output_format)
    except ValueError:
        pass

    for fmt in input_formats:
        try:
            return datetime.strptime(text, fmt).strftime(output_format)
        except ValueError:
            continue

    return text


def _parse_numeric_value(value: Any) -> Any:
    """Convert clean numeric strings (including commas) into int or float when valid."""
    if value is None or isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    if not isinstance(value, str):
        return value

    text = value.strip()
    if not text:
        return ""

    normalized = text.replace(",", "")
    if re.fullmatch(r"[+-]?\d+", normalized):
        try:
            return int(normalized)
        except ValueError:
            return text
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)", normalized):
        try:
            return float(normalized)
        except ValueError:
            return text
    return text


@overload
def clean_formatting(
    data: Dataset,
    *,
    trim_whitespace: bool = True,
    collapse_spaces: bool = True,
    date_columns: Sequence[str] | None = None,
    date_format: str = "%Y-%m-%d",
    date_input_formats: Sequence[str] = DEFAULT_DATE_INPUT_FORMATS,
    numeric_columns: Sequence[str] | None = None,
    lowercase_columns: Sequence[str] | None = None,
    uppercase_columns: Sequence[str] | None = None,
) -> Dataset: ...


@overload
def clean_formatting(
    data: Sequence[Mapping[str, Any]],
    *,
    trim_whitespace: bool = True,
    collapse_spaces: bool = True,
    date_columns: Sequence[str] | None = None,
    date_format: str = "%Y-%m-%d",
    date_input_formats: Sequence[str] = DEFAULT_DATE_INPUT_FORMATS,
    numeric_columns: Sequence[str] | None = None,
    lowercase_columns: Sequence[str] | None = None,
    uppercase_columns: Sequence[str] | None = None,
) -> list[dict[str, Any]]: ...


def clean_formatting(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    trim_whitespace: bool = True,
    collapse_spaces: bool = True,
    date_columns: Sequence[str] | None = None,
    date_format: str = "%Y-%m-%d",
    date_input_formats: Sequence[str] = DEFAULT_DATE_INPUT_FORMATS,
    numeric_columns: Sequence[str] | None = None,
    lowercase_columns: Sequence[str] | None = None,
    uppercase_columns: Sequence[str] | None = None,
) -> Dataset | list[dict[str, Any]]:
    """Standardize whitespace, casing, dates, and numeric formatting across rows."""
    is_dataset = isinstance(data, Dataset)
    rows = [dict(r) for r in (data.rows if is_dataset else data)]

    date_cols = set(date_columns or [])
    num_cols = set(numeric_columns or [])
    lower_cols = set(lowercase_columns or [])
    upper_cols = set(uppercase_columns or [])

    formatted_rows: list[dict[str, Any]] = []
    for row in rows:
        updated: dict[str, Any] = {}
        for col, val in row.items():
            new_val = val
            if isinstance(new_val, str):
                if trim_whitespace:
                    new_val = new_val.strip()
                if collapse_spaces and new_val:
                    new_val = _MULTI_SPACE_RE.sub(" ", new_val)
                if col in lower_cols:
                    new_val = new_val.lower()
                elif col in upper_cols:
                    new_val = new_val.upper()

            if col in date_cols:
                new_val = _parse_date_value(
                    new_val,
                    input_formats=date_input_formats,
                    output_format=date_format,
                )
            if col in num_cols:
                new_val = _parse_numeric_value(new_val)

            updated[col] = new_val
        formatted_rows.append(updated)

    if is_dataset:
        return Dataset(
            columns=list(data.columns),
            rows=formatted_rows,
            source=data.source,
            encoding=data.encoding,
            sheet_name=data.sheet_name,
        )
    return formatted_rows


def _build_dedup_key(
    row: Mapping[str, Any],
    key_columns: Sequence[str],
    *,
    case_sensitive: bool,
) -> tuple[Any, ...]:
    """Create a hashable comparison key for duplicate detection."""
    parts: list[Any] = []
    for col in key_columns:
        val = row.get(col)
        if isinstance(val, str):
            val = val.strip()
            if not case_sensitive:
                val = val.lower()
        parts.append((type(val).__name__, val))
    return tuple(parts)


def find_duplicates(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    subset: Sequence[str] | None = None,
    case_sensitive: bool = True,
) -> list[dict[str, Any]]:
    """Return all rows that duplicate an earlier record based on subset columns."""
    rows = data.rows if isinstance(data, Dataset) else list(data)
    if not rows:
        return []

    available_cols = data.columns if isinstance(data, Dataset) else list(rows[0].keys())
    key_cols = list(subset) if subset is not None else list(available_cols)

    unknown = [c for c in key_cols if c not in available_cols]
    if unknown:
        raise ValueError(f"Unknown columns in duplicate subset: {unknown}")

    seen: set[tuple[Any, ...]] = set()
    duplicates: list[dict[str, Any]] = []

    for row in rows:
        key = _build_dedup_key(row, key_cols, case_sensitive=case_sensitive)
        if key in seen:
            duplicates.append(dict(row))
        else:
            seen.add(key)

    return duplicates


@overload
def remove_duplicates(
    data: Dataset,
    *,
    subset: Sequence[str] | None = None,
    keep: str = "first",
    case_sensitive: bool = True,
) -> Dataset: ...


@overload
def remove_duplicates(
    data: Sequence[Mapping[str, Any]],
    *,
    subset: Sequence[str] | None = None,
    keep: str = "first",
    case_sensitive: bool = True,
) -> list[dict[str, Any]]: ...


def remove_duplicates(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    subset: Sequence[str] | None = None,
    keep: str = "first",
    case_sensitive: bool = True,
) -> Dataset | list[dict[str, Any]]:
    """Remove duplicate records using keep='first', 'last', or 'none'."""
    if keep not in {"first", "last", "none"}:
        raise ValueError(f"Unsupported keep mode '{keep}'. Use 'first', 'last', or 'none'.")

    is_dataset = isinstance(data, Dataset)
    rows = [dict(r) for r in (data.rows if is_dataset else data)]
    if not rows:
        return data.copy() if is_dataset else []

    available_cols = data.columns if is_dataset else list(rows[0].keys())
    key_cols = list(subset) if subset is not None else list(available_cols)

    unknown = [c for c in key_cols if c not in available_cols]
    if unknown:
        raise ValueError(f"Unknown columns in duplicate subset: {unknown}")

    keys = [_build_dedup_key(row, key_cols, case_sensitive=case_sensitive) for row in rows]
    cleaned: list[dict[str, Any]] = []

    if keep == "first":
        seen: set[tuple[Any, ...]] = set()
        for row, key in zip(rows, keys):
            if key not in seen:
                seen.add(key)
                cleaned.append(row)
    elif keep == "last":
        last_index: dict[tuple[Any, ...], int] = {}
        for idx, key in enumerate(keys):
            last_index[key] = idx
        for idx, (row, key) in enumerate(zip(rows, keys)):
            if last_index[key] == idx:
                cleaned.append(row)
    else:  # keep == "none"
        counts: dict[tuple[Any, ...], int] = {}
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
        for row, key in zip(rows, keys):
            if counts[key] == 1:
                cleaned.append(row)

    if is_dataset:
        return Dataset(
            columns=list(data.columns),
            rows=cleaned,
            source=data.source,
            encoding=data.encoding,
            sheet_name=data.sheet_name,
        )
    return cleaned
