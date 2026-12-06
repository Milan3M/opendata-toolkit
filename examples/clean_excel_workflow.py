"""Example: Load, clean, validate, and report on sample_data/inventory_raw.xlsx."""

from pathlib import Path

from opendata_toolkit import Pipeline


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    input_xlsx = project_root / "sample_data" / "inventory_raw.xlsx"
    output_dir = project_root / "examples" / "output"

    pipeline = (
        Pipeline.from_excel(input_xlsx, sheet_name="Stock")
        .clean_columns()
        .clean_formatting(
            date_columns=["restock_date"],
            numeric_columns=["quantity"],
        )
        .remove_duplicates(subset=["sku_code"], keep="first")
        .validate(
            required_columns=["sku_code", "item_name", "quantity"],
            url_columns=["supplier_url"],
            regex_rules={"sku_code": r"^[A-Z]{3}-\d{4}$"},
            range_rules={"quantity": (0, None)},
            quarantine_path=output_dir / "inventory_quarantine.csv",
        )
    )

    out_xlsx = pipeline.export_excel(output_dir / "inventory_clean.xlsx")
    report = pipeline.quality_report()
    report.to_markdown(output_dir / "inventory_quality_report.md")

    print(f"Cleaned Excel written to: {out_xlsx}")
    print(report.format_text())


if __name__ == "__main__":
    main()
