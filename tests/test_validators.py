"""Tests for email, URL, and record validation."""

from opendata_toolkit.io import Dataset
from opendata_toolkit.validators import is_valid_email, is_valid_url, validate_records


def test_email_validation() -> None:
    assert is_valid_email("alice.smith@example.com") is True
    assert is_valid_email("user+tag@sub.domain.co.uk") is True

    assert is_valid_email("not-an-email") is False
    assert is_valid_email("a..b@example.com") is False
    assert is_valid_email(".alice@example.com") is False
    assert is_valid_email("alice@localhost") is False
    assert is_valid_email("alice@example.123") is False
    assert is_valid_email("alice @example.com") is False
    assert is_valid_email(123) is False


def test_url_validation() -> None:
    assert is_valid_url("https://example.com/path?q=1") is True
    assert is_valid_url("http://localhost:8080/health") is True
    assert is_valid_url("https://192.168.1.10/api") is True

    assert is_valid_url("ftp://example.com/file") is False
    assert is_valid_url("example.com") is False
    assert is_valid_url("not a url") is False
    assert is_valid_url("https://example.com:99999") is False
    assert is_valid_url(None) is False


def test_validate_records_catches_invalid_and_inconsistent_rows() -> None:
    ds = Dataset(
        columns=["id", "email", "website", "age", "status"],
        rows=[
            {"id": "1", "email": "ok@example.com", "website": "https://ok.dev", "age": "28", "status": "active"},
            {"id": "", "email": "bad-email", "website": "ftp://bad", "age": "-5", "status": "unknown"},
            {"id": "3", "email": "extra@example.com", "website": "https://extra.dev", "age": "20", "status": "active", "unexpected": "x"},
        ],
    )

    result = validate_records(
        ds,
        required_columns=["id", "email"],
        email_columns=["email"],
        url_columns=["website"],
        type_rules={"age": "int"},
        range_rules={"age": (0, 120)},
        allowed_values={"status": ["active", "inactive"]},
    )

    assert result.is_valid is False
    assert result.valid_count == 1
    assert result.invalid_count == 2
    assert result.invalid_rows[0].row_number == 2
    assert len(result.invalid_rows[0].errors) == 5
    assert "Unexpected extra keys" in result.invalid_rows[1].errors[0]

    quarantine = result.quarantine_records()
    assert quarantine[0]["_row_number"] == 2
    assert "Invalid email" in quarantine[0]["_errors"]
