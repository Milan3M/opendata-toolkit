"""Integration tests for Pipeline, quality reporting, sample data, and CLI."""

import json
from pathlib import Path

import pytest

from opendata_toolkit import Pipeline, ValidationError, generate_quality_report
from opendata_toolkit.cli import main as cli_main

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_pipeline_with_real_sample_csv(tmp_path: Path) -> None:
    sample_csv = PROJECT_ROOT / "sample_data" / "contacts_raw.csv"
    quarantine_csv = tmp_path / "quarantine.csv"
    clean_csv = tmp_path / "clean.csv"
    clean_xlsx = tmp_path / "clean.xlsx"

    pipeline = (
        Pipeline.from_csv(sample_csv)
        .clean_columns()
        .clean_formatting(date_columns=["joined_date"], lowercase_columns=["email_address"])
        .handle_missing_values(strategy="fill", column_fills={"country": "Unknown"})
        .remove_duplicates(subset=["email_address"], keep="first", case_sensitive=False)
        .validate(
            required_columns=["record_id", "full_name", "email_address"],
            email_columns=["email_address"],
            url_columns=["website_url"],
            quarantine_path=quarantine_csv,
        )
    )

    pipeline.export_csv(clean_csv)
    pipeline.export_excel(clean_xlsx)

    report = pipeline.quality_report()
    md_path = tmp_path / "report.md"
    json_path = tmp_path / "report.json"
    report.to_markdown(md_path)
    report.to_json(json_path)

    assert pipeline.duplicates_removed == 1
    assert pipeline.validation_result is not None
    assert pipeline.validation_result.valid_count == 3
    assert pipeline.validation_result.invalid_count == 3
    assert clean_csv.exists()
    assert clean_xlsx.exists()
    assert quarantine_csv.exists()
    assert md_path.exists()
    parsed_json = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed_json["total_rows"] == 3
    assert parsed_json["duplicates_removed"] == 1


def test_pipeline_with_real_sample_excel(tmp_path: Path) -> None:
    sample_xlsx = PROJECT_ROOT / "sample_data" / "inventory_raw.xlsx"
    pipeline = (
        Pipeline.from_excel(sample_xlsx, sheet_name="Stock")
        .clean_columns()
        .clean_formatting(date_columns=["restock_date"], numeric_columns=["quantity"])
        .remove_duplicates(subset=["sku_code"])
        .validate(
            required_columns=["sku_code", "item_name", "quantity"],
            url_columns=["supplier_url"],
            regex_rules={"sku_code": r"^[A-Z]{3}-\d{4}$"},
            range_rules={"quantity": (0, None)},
        )
    )

    assert pipeline.duplicates_removed == 1
    assert pipeline.validation_result is not None
    assert pipeline.validation_result.valid_count == 2
    assert pipeline.validation_result.invalid_count == 2

    out_xlsx = pipeline.export_excel(tmp_path / "inventory_clean.xlsx")
    assert out_xlsx.exists()


def test_pipeline_strict_validation_raises() -> None:
    pipeline = Pipeline.from_rows(
        [{"email": "bad"}],
        columns=["email"],
    )
    with pytest.raises(ValidationError, match="Strict validation failed"):
        pipeline.validate(email_columns=["email"], strict=True)


def test_quality_report_detects_mixed_types() -> None:
    rows = [
        {"id": 1, "value": "10"},
        {"id": 2, "value": "not-a-number"},
        {"id": 3, "value": ""},
    ]
    report = generate_quality_report(rows)
    value_col = next(c for c in report.columns if c.name == "value")
    assert value_col.missing_count == 1
    assert value_col.is_mixed_type is True
    assert "Data Quality Report" in report.to_markdown()
    assert "Rows: 3" in report.format_text()


def test_cli_clean_report_and_sysinfo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sample_csv = PROJECT_ROOT / "sample_data" / "contacts_raw.csv"
    out_csv = tmp_path / "cli_clean.csv"
    report_json = tmp_path / "cli_report.json"

    exit_code = cli_main(
        [
            "clean",
            str(sample_csv),
            "-o",
            str(out_csv),
            "--normalize-columns",
            "--dedup",
            "email_address",
            "--email-cols",
            "email_address",
            "--url-cols",
            "website_url",
            "--required",
            "record_id,full_name,email_address",
            "--report",
            str(report_json),
        ]
    )
    assert exit_code == 0
    assert out_csv.exists()
    assert report_json.exists()

    sys_exit = cli_main(["sysinfo"])
    assert sys_exit == 0
    captured = capsys.readouterr()
    assert "machine" in captured.out
