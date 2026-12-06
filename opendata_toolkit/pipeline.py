"""Fluent Pipeline API chaining extraction, cleaning, validation, and export."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .cleaners import (
    DEFAULT_DATE_INPUT_FORMATS,
    DEFAULT_MISSING_MARKERS,
    clean_formatting,
    handle_missing_values,
    normalize_columns,
    remove_duplicates,
)
from .exceptions import ValidationError
from .io import Dataset, export_csv, export_excel, read_csv, read_excel
from .quality import QualityReport, generate_quality_report
from .validators import ValidationResult, validate_records


class Pipeline:
    """Composable pipeline for cleaning, validating, and exporting tabular datasets."""

    def __init__(self, dataset: Dataset) -> None:
        self.dataset = dataset.copy()
        self.initial_row_count = len(self.dataset)
        self.duplicates_removed = 0
        self.validation_result: ValidationResult | None = None

    @classmethod
    def from_csv(
        cls,
        path: str | Path,
        *,
        encoding: str | None = None,
        delimiter: str | None = None,
    ) -> "Pipeline":
        """Create a Pipeline by loading a CSV file."""
        return cls(read_csv(path, encoding=encoding, delimiter=delimiter))

    @classmethod
    def from_excel(
        cls,
        path: str | Path,
        *,
        sheet_name: str | None = None,
        header_row: int = 1,
    ) -> "Pipeline":
        """Create a Pipeline by loading an Excel (.xlsx) worksheet."""
        return cls(read_excel(path, sheet_name=sheet_name, header_row=header_row))

    @classmethod
    def from_rows(
        cls,
        rows: Sequence[Mapping[str, Any]],
        *,
        columns: Sequence[str] | None = None,
        source: str | None = None,
    ) -> "Pipeline":
        """Create a Pipeline from an in-memory sequence of row dictionaries."""
        row_list = [dict(r) for r in rows]
        inferred_cols = list(columns) if columns is not None else (
            list(row_list[0].keys()) if row_list else []
        )
        return cls(Dataset(columns=inferred_cols, rows=row_list, source=source))

    def clean_columns(self, *, case: str = "snake") -> "Pipeline":
        """Normalize all column headers in place on the pipeline dataset."""
        self.dataset = normalize_columns(self.dataset, case=case)
        return self

    def clean_formatting(
        self,
        *,
        trim_whitespace: bool = True,
        collapse_spaces: bool = True,
        date_columns: Sequence[str] | None = None,
        date_format: str = "%Y-%m-%d",
        date_input_formats: Sequence[str] = DEFAULT_DATE_INPUT_FORMATS,
        numeric_columns: Sequence[str] | None = None,
        lowercase_columns: Sequence[str] | None = None,
        uppercase_columns: Sequence[str] | None = None,
    ) -> "Pipeline":
        """Clean whitespace, casing, dates, and numeric formatting."""
        self.dataset = clean_formatting(
            self.dataset,
            trim_whitespace=trim_whitespace,
            collapse_spaces=collapse_spaces,
            date_columns=date_columns,
            date_format=date_format,
            date_input_formats=date_input_formats,
            numeric_columns=numeric_columns,
            lowercase_columns=lowercase_columns,
            uppercase_columns=uppercase_columns,
        )
        return self

    def handle_missing_values(
        self,
        *,
        strategy: str = "fill",
        fill_value: Any = "",
        column_fills: Mapping[str, Any] | None = None,
        columns: Sequence[str] | None = None,
        drop_how: str = "any",
        missing_markers: Sequence[str] = DEFAULT_MISSING_MARKERS,
    ) -> "Pipeline":
        """Handle missing values across the dataset."""
        self.dataset = handle_missing_values(
            self.dataset,
            strategy=strategy,
            fill_value=fill_value,
            column_fills=column_fills,
            columns=columns,
            drop_how=drop_how,
            missing_markers=missing_markers,
        )
        return self

    def remove_duplicates(
        self,
        *,
        subset: Sequence[str] | None = None,
        keep: str = "first",
        case_sensitive: bool = True,
    ) -> "Pipeline":
        """Remove duplicate records and track how many rows were removed."""
        before = len(self.dataset)
        self.dataset = remove_duplicates(
            self.dataset,
            subset=subset,
            keep=keep,
            case_sensitive=case_sensitive,
        )
        self.duplicates_removed += before - len(self.dataset)
        return self

    def validate(
        self,
        *,
        required_columns: Sequence[str] | None = None,
        email_columns: Sequence[str] | None = None,
        url_columns: Sequence[str] | None = None,
        type_rules: Mapping[str, str] | None = None,
        regex_rules: Mapping[str, str] | None = None,
        range_rules: Mapping[str, tuple[float | None, float | None]] | None = None,
        allowed_values: Mapping[str, Sequence[Any]] | None = None,
        custom_validators: Mapping[str, Callable[[Any], bool]] | None = None,
        strict: bool = False,
        drop_invalid: bool = True,
        quarantine_path: str | Path | None = None,
    ) -> "Pipeline":
        """Validate records, optionally quarantine invalid rows, and filter valid rows."""
        result = validate_records(
            self.dataset,
            required_columns=required_columns,
            email_columns=email_columns,
            url_columns=url_columns,
            type_rules=type_rules,
            regex_rules=regex_rules,
            range_rules=range_rules,
            allowed_values=allowed_values,
            custom_validators=custom_validators,
        )
        self.validation_result = result

        if quarantine_path is not None and result.invalid_rows:
            q_cols = list(self.dataset.columns) + ["_row_number", "_errors"]
            q_path = Path(quarantine_path)
            if q_path.suffix.lower() == ".xlsx":
                export_excel(result.quarantine_records(), q_path, columns=q_cols, sheet_name="Quarantine")
            else:
                export_csv(result.quarantine_records(), q_path, columns=q_cols)

        if strict and not result.is_valid:
            raise ValidationError(
                f"Strict validation failed: {result.invalid_count} invalid record(s), "
                f"{len(result.structural_issues)} structural issue(s)."
            )

        if drop_invalid:
            self.dataset = Dataset(
                columns=list(self.dataset.columns),
                rows=list(result.valid_rows),
                source=self.dataset.source,
                encoding=self.dataset.encoding,
                sheet_name=self.dataset.sheet_name,
            )

        return self

    def export_csv(
        self,
        path: str | Path,
        *,
        encoding: str = "utf-8",
        include_bom: bool = False,
    ) -> Path:
        """Export current pipeline dataset to CSV."""
        return export_csv(self.dataset, path, encoding=encoding, include_bom=include_bom)

    def export_excel(
        self,
        path: str | Path,
        *,
        sheet_name: str = "Cleaned Data",
    ) -> Path:
        """Export current pipeline dataset to Excel (.xlsx)."""
        return export_excel(self.dataset, path, sheet_name=sheet_name)

    def quality_report(self) -> QualityReport:
        """Generate a data quality report reflecting pipeline operations."""
        return generate_quality_report(
            self.dataset,
            validation_result=self.validation_result,
            duplicates_removed=self.duplicates_removed,
        )
