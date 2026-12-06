"""Example: Clean, deduplicate, validate, and export sample_data/contacts_raw.csv."""

from pathlib import Path

from opendata_toolkit import Pipeline


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    input_csv = project_root / "sample_data" / "contacts_raw.csv"
    output_dir = project_root / "examples" / "output"

    pipeline = (
        Pipeline.from_csv(input_csv)
        .clean_columns(case="snake")
        .clean_formatting(
            date_columns=["joined_date"],
            lowercase_columns=["email_address"],
        )
        .handle_missing_values(
            strategy="fill",
            column_fills={"country": "Unknown"},
        )
        .remove_duplicates(subset=["email_address"], keep="first", case_sensitive=False)
        .validate(
            required_columns=["record_id", "full_name", "email_address"],
            email_columns=["email_address"],
            url_columns=["website_url"],
            quarantine_path=output_dir / "contacts_quarantine.csv",
        )
    )

    clean_csv = pipeline.export_csv(output_dir / "contacts_clean.csv")
    clean_xlsx = pipeline.export_excel(output_dir / "contacts_clean.xlsx")

    report = pipeline.quality_report()
    report.to_markdown(output_dir / "contacts_quality_report.md")
    report.to_json(output_dir / "contacts_quality_report.json")

    print(f"Cleaned CSV written to: {clean_csv}")
    print(f"Cleaned Excel written to: {clean_xlsx}")
    print(report.format_text())


if __name__ == "__main__":
    main()
