"""Tests for cross-platform and architecture diagnostics."""

from opendata_toolkit.compat import check_environment, get_system_info


def test_get_system_info_returns_expected_fields() -> None:
    info = get_system_info()
    assert info["python_version"]
    assert info["machine"]
    assert info["byteorder"] in {"little", "big"}
    assert info["openpyxl_version"] is not None


def test_check_environment_passes_portable_checks() -> None:
    result = check_environment()
    assert result["checks"]["python_3_10_or_newer"] is True
    assert result["checks"]["openpyxl_available"] is True
    assert result["checks"]["utf8_csv_roundtrip"] is True
    assert result["all_passed"] is True
