"""Tests for column cleaning, missing value handling, formatting, and deduplication."""

import pytest

from opendata_toolkit.cleaners import (
    clean_column_name,
    clean_column_names,
    clean_formatting,
    find_duplicates,
    handle_missing_values,
    normalize_columns,
    remove_duplicates,
)
from opendata_toolkit.io import Dataset


def test_clean_column_names_snake_case_and_uniqueness() -> None:
    assert clean_column_name("  First Name (UTC) ") == "first_name_utc"
    assert clean_column_name("userEmailAddress") == "user_email_address"
    assert clean_column_names(["Name", "name ", "", ""]) == [
        "name",
        "name_2",
        "column_3",
        "column_4",
    ]


def test_normalize_columns_updates_dataset() -> None:
    ds = Dataset(
        columns=["Order ID", "Customer Email"],
        rows=[{"Order ID": "1", "Customer Email": "a@b.com"}],
    )
    normalized = normalize_columns(ds)
    assert normalized.columns == ["order_id", "customer_email"]
    assert normalized.rows == [{"order_id": "1", "customer_email": "a@b.com"}]


def test_handle_missing_values_strategies() -> None:
    rows = [
        {"name": "Alice", "country": "NA", "age": ""},
        {"name": "Bob", "country": "US", "age": "30"},
        {"name": None, "country": "null", "age": "N/A"},
    ]

    filled = handle_missing_values(
        rows,
        strategy="fill",
        fill_value="missing",
        column_fills={"country": "Unknown"},
    )
    assert filled[0]["country"] == "Unknown"
    assert filled[0]["age"] == "missing"

    dropped_any = handle_missing_values(rows, strategy="drop_row", drop_how="any")
    assert len(dropped_any) == 1
    assert dropped_any[0]["name"] == "Bob"

    dropped_all = handle_missing_values(rows, strategy="drop_row", drop_how="all")
    assert len(dropped_all) == 2

    normalized = handle_missing_values(rows, strategy="normalize")
    assert normalized[0]["country"] is None
    assert normalized[0]["age"] is None


def test_handle_missing_values_unknown_column_raises() -> None:
    with pytest.raises(ValueError, match="Unknown columns"):
        handle_missing_values([{"a": "1"}], columns=["nonexistent"])


def test_clean_formatting_whitespace_dates_numbers_and_casing() -> None:
    rows = [
        {
            "name": "  Alice   Smith ",
            "email": " ALICE@EXAMPLE.COM ",
            "joined": "02-14-2025",
            "amount": "1,250.50",
        },
        {
            "name": "Bob",
            "email": "bob@example.org",
            "joined": "2025/03/01",
            "amount": "42",
        },
    ]

    cleaned = clean_formatting(
        rows,
        date_columns=["joined"],
        numeric_columns=["amount"],
        lowercase_columns=["email"],
    )

    assert cleaned[0]["name"] == "Alice Smith"
    assert cleaned[0]["email"] == "alice@example.com"
    assert cleaned[0]["joined"] == "2025-02-14"
    assert cleaned[0]["amount"] == 1250.5
    assert cleaned[1]["joined"] == "2025-03-01"
    assert cleaned[1]["amount"] == 42


def test_find_and_remove_duplicates() -> None:
    rows = [
        {"id": 1, "email": "Alice@example.com"},
        {"id": 2, "email": "bob@example.com"},
        {"id": 3, "email": "alice@example.com"},
    ]

    dupes = find_duplicates(rows, subset=["email"], case_sensitive=False)
    assert len(dupes) == 1
    assert dupes[0]["id"] == 3

    keep_first = remove_duplicates(rows, subset=["email"], keep="first", case_sensitive=False)
    assert [r["id"] for r in keep_first] == [1, 2]

    keep_last = remove_duplicates(rows, subset=["email"], keep="last", case_sensitive=False)
    assert [r["id"] for r in keep_last] == [2, 3]

    keep_none = remove_duplicates(rows, subset=["email"], keep="none", case_sensitive=False)
    assert [r["id"] for r in keep_none] == [2]
