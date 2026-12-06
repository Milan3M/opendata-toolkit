"""Command-line interface for OpenData Toolkit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .compat import check_environment
from .exceptions import OpenDataError
from .io import Dataset, read_csv, read_excel
from .pipeline import Pipeline
from .quality import generate_quality_report
from .validators import validate_records


def _split_csv_arg(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _load_input_dataset(path: Path, sheet_name: str | None = None) -> Dataset:
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        return read_excel(path, sheet_name=sheet_name)
    return read_csv(path)


def _cmd_clean(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    output_path = Path(args.output)
    dataset = _load_input_dataset(input_path, sheet_name=args.sheet)

    pipeline = Pipeline(dataset)
    if args.normalize_columns:
        pipeline.clean_columns()

    pipeline.clean_formatting(
        date_columns=_split_csv_arg(args.date_cols),
        lowercase_columns=_split_csv_arg(args.email_cols),
    )

    if args.missing_strategy:
        pipeline.handle_missing_values(
            strategy=args.missing_strategy,
            fill_value=args.fill_value,
        )

    dedup_cols = _split_csv_arg(args.dedup)
    if args.dedup is not None:
        pipeline.remove_duplicates(subset=dedup_cols or None)

    req_cols = _split_csv_arg(args.required)
    email_cols = _split_csv_arg(args.email_cols)
    url_cols = _split_csv_arg(args.url_cols)
    if req_cols or email_cols or url_cols or args.quarantine:
        pipeline.validate(
            required_columns=req_cols or None,
            email_columns=email_cols or None,
            url_columns=url_cols or None,
            quarantine_path=args.quarantine,
            drop_invalid=not args.keep_invalid,
        )

    if output_path.suffix.lower() in {".xlsx", ".xlsm"}:
        pipeline.export_excel(output_path)
    else:
        pipeline.export_csv(output_path)

    report = pipeline.quality_report()
    if args.report:
        report_path = Path(args.report)
        if report_path.suffix.lower() == ".md":
            report.to_markdown(report_path)
        else:
            report.to_json(report_path)

    print(
        f"Cleaned {len(pipeline.dataset)} row(s) -> {output_path} "
        f"(duplicates removed: {pipeline.duplicates_removed}, "
        f"invalid records: {report.invalid_records_count})"
    )
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    dataset = _load_input_dataset(input_path, sheet_name=args.sheet)

    result = validate_records(
        dataset,
        required_columns=_split_csv_arg(args.required) or None,
        email_columns=_split_csv_arg(args.email_cols) or None,
        url_columns=_split_csv_arg(args.url_cols) or None,
    )

    if args.quarantine and result.invalid_rows:
        from .io import export_csv

        q_cols = list(dataset.columns) + ["_row_number", "_errors"]
        export_csv(result.quarantine_records(), args.quarantine, columns=q_cols)

    print(json.dumps(result.to_dict(), indent=2))
    if args.strict and not result.is_valid:
        return 1
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    dataset = _load_input_dataset(input_path, sheet_name=args.sheet)
    report = generate_quality_report(
        dataset,
        duplicate_subset=_split_csv_arg(args.dedup) or None,
    )

    if args.format == "json":
        output = report.to_json(args.output)
    elif args.format == "markdown":
        output = report.to_markdown(args.output)
    else:
        output = report.format_text()
        if args.output:
            Path(args.output).write_text(output + "\n", encoding="utf-8")

    print(output)
    return 0


def _cmd_sysinfo(_args: argparse.Namespace) -> int:
    result = check_environment()
    print(json.dumps(result, indent=2))
    return 0 if result["all_passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="opendata-toolkit",
        description="Extract, clean, validate, and report on CSV and Excel datasets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # clean
    clean_p = subparsers.add_parser("clean", help="Clean and export a CSV or Excel dataset.")
    clean_p.add_argument("input", help="Path to input .csv or .xlsx file.")
    clean_p.add_argument("-o", "--output", required=True, help="Path to output .csv or .xlsx file.")
    clean_p.add_argument("--sheet", help="Excel sheet name (defaults to first sheet).")
    clean_p.add_argument("--normalize-columns", action="store_true", help="Normalize column headers to snake_case.")
    clean_p.add_argument("--missing-strategy", choices=["fill", "drop_row", "normalize"], default="fill")
    clean_p.add_argument("--fill-value", default="", help="Fill value when missing-strategy is 'fill'.")
    clean_p.add_argument("--dedup", nargs="?", const="", default=None, help="Comma-separated columns for deduplication (empty for full row).")
    clean_p.add_argument("--date-cols", help="Comma-separated date columns to standardize to YYYY-MM-DD.")
    clean_p.add_argument("--required", help="Comma-separated required columns.")
    clean_p.add_argument("--email-cols", help="Comma-separated columns to validate as emails.")
    clean_p.add_argument("--url-cols", help="Comma-separated columns to validate as URLs.")
    clean_p.add_argument("--quarantine", help="Optional CSV/Excel path to save invalid records.")
    clean_p.add_argument("--keep-invalid", action="store_true", help="Keep invalid rows in cleaned output.")
    clean_p.add_argument("--report", help="Optional .json or .md path for quality report.")
    clean_p.set_defaults(func=_cmd_clean)

    # validate
    val_p = subparsers.add_parser("validate", help="Validate records in a CSV or Excel file.")
    val_p.add_argument("input", help="Path to input .csv or .xlsx file.")
    val_p.add_argument("--sheet", help="Excel sheet name.")
    val_p.add_argument("--required", help="Comma-separated required columns.")
    val_p.add_argument("--email-cols", help="Comma-separated email columns.")
    val_p.add_argument("--url-cols", help="Comma-separated URL columns.")
    val_p.add_argument("--quarantine", help="Optional CSV path for invalid records.")
    val_p.add_argument("--strict", action="store_true", help="Exit with code 1 if any invalid record is found.")
    val_p.set_defaults(func=_cmd_validate)

    # report
    rep_p = subparsers.add_parser("report", help="Generate a data quality report.")
    rep_p.add_argument("input", help="Path to input .csv or .xlsx file.")
    rep_p.add_argument("--sheet", help="Excel sheet name.")
    rep_p.add_argument("--dedup", help="Comma-separated columns to check for duplicates.")
    rep_p.add_argument("--format", choices=["text", "markdown", "json"], default="text")
    rep_p.add_argument("-o", "--output", help="Optional output file path.")
    rep_p.set_defaults(func=_cmd_report)

    # sysinfo
    sys_p = subparsers.add_parser("sysinfo", help="Print runtime architecture and dependency diagnostics.")
    sys_p.set_defaults(func=_cmd_sysinfo)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except OpenDataError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
