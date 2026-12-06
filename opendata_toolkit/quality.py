"""Data quality reporting utilities."""

from __future__ import annotations

import json
import platform
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .cleaners import find_duplicates, is_missing
from .exceptions import DataExportError
from .io import Dataset
from .validators import ValidationResult


def _infer_value_type(value: Any) -> str:
    """Classify non-missing values into readable type labels for quality profiling."""
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit() or (text.startswith(("+", "-")) and text[1:].isdigit()):
            return "int_str"
        try:
            float(text)
            return "float_str"
        except ValueError:
            return "str"
    return type(value).__name__


@dataclass
class ColumnQuality:
    """Per-column data quality statistics."""

    name: str
    total_count: int
    non_empty_count: int
    missing_count: int
    missing_percentage: float
    unique_count: int
    inferred_types: list[str] = field(default_factory=list)
    is_mixed_type: bool = False


@dataclass
class QualityReport:
    """Summary data quality report for a dataset."""

    source: str | None
    generated_at: str
    total_rows: int
    total_columns: int
    columns: list[ColumnQuality] = field(default_factory=list)
    duplicate_rows_detected: int = 0
    duplicates_removed: int = 0
    invalid_records_count: int = 0
    structural_issues: list[str] = field(default_factory=list)
    validation_error_counts: dict[str, int] = field(default_factory=dict)
    platform_machine: str = field(default_factory=lambda: platform.machine() or "unknown")

    def to_dict(self) -> dict[str, Any]:
        """Convert report into a JSON-serializable dictionary."""
        return asdict(self)

    def to_json(self, path: str | Path | None = None, *, indent: int = 2) -> str:
        """Render report as JSON and optionally write it to disk."""
        payload = json.dumps(self.to_dict(), indent=indent)
        if path is not None:
            out_path = Path(path)
            try:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(payload + "\n", encoding="utf-8")
            except OSError as exc:
                raise DataExportError(f"Failed to write JSON quality report '{out_path}': {exc}") from exc
        return payload

    def to_markdown(self, path: str | Path | None = None) -> str:
        """Render report as Markdown and optionally write it to disk."""
        lines = [
            "# Data Quality Report",
            "",
            f"- **Source**: `{self.source or 'in-memory'}`",
            f"- **Generated (UTC)**: {self.generated_at}",
            f"- **Architecture**: `{self.platform_machine}`",
            f"- **Total rows**: {self.total_rows}",
            f"- **Total columns**: {self.total_columns}",
            f"- **Duplicate rows detected**: {self.duplicate_rows_detected}",
            f"- **Duplicates removed**: {self.duplicates_removed}",
            f"- **Invalid records**: {self.invalid_records_count}",
            "",
            "## Column Summary",
            "",
            "| Column | Non-Empty | Missing | Missing % | Unique | Inferred Types | Mixed Type |",
            "| --- | ---: | ---: | ---: | ---: | --- | --- |",
        ]

        for col in self.columns:
            types_str = ", ".join(col.inferred_types) if col.inferred_types else "empty"
            mixed = "Yes" if col.is_mixed_type else "No"
            lines.append(
                f"| `{col.name}` | {col.non_empty_count} | {col.missing_count} | "
                f"{col.missing_percentage:.1f}% | {col.unique_count} | {types_str} | {mixed} |"
            )

        if self.structural_issues or self.validation_error_counts:
            lines.extend(["", "## Validation Findings", ""])
            for issue in self.structural_issues:
                lines.append(f"- Structural: {issue}")
            for rule, count in sorted(self.validation_error_counts.items()):
                lines.append(f"- `{rule}`: {count} record(s)")

        content = "\n".join(lines) + "\n"
        if path is not None:
            out_path = Path(path)
            try:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(content, encoding="utf-8")
            except OSError as exc:
                raise DataExportError(
                    f"Failed to write Markdown quality report '{out_path}': {exc}"
                ) from exc
        return content

    def format_text(self) -> str:
        """Format a concise human-readable plain-text summary."""
        lines = [
            f"Source: {self.source or 'in-memory'}",
            f"Rows: {self.total_rows} | Columns: {self.total_columns}",
            f"Duplicates detected: {self.duplicate_rows_detected} | "
            f"Duplicates removed: {self.duplicates_removed} | "
            f"Invalid records: {self.invalid_records_count}",
        ]
        for col in self.columns:
            types_str = ", ".join(col.inferred_types) if col.inferred_types else "empty"
            lines.append(
                f"  - {col.name}: missing={col.missing_count}/{col.total_count} "
                f"({col.missing_percentage:.1f}%), unique={col.unique_count}, types=[{types_str}]"
            )
        return "\n".join(lines)


def generate_quality_report(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    validation_result: ValidationResult | None = None,
    duplicate_subset: Sequence[str] | None = None,
    duplicates_removed: int = 0,
    source: str | None = None,
) -> QualityReport:
    """Compute column completeness, uniqueness, mixed-type indicators, and duplicate counts."""
    is_dataset = isinstance(data, Dataset)
    rows = data.rows if is_dataset else list(data)
    columns = list(data.columns) if is_dataset else (list(rows[0].keys()) if rows else [])
    resolved_source = source or (data.source if is_dataset else None)

    total_rows = len(rows)
    col_reports: list[ColumnQuality] = []

    for col in columns:
        missing_count = 0
        non_empty_values: list[Any] = []
        type_set: set[str] = set()

        for row in rows:
            val = row.get(col)
            if is_missing(val):
                missing_count += 1
            else:
                non_empty_values.append(val)
                type_set.add(_infer_value_type(val))

        non_empty_count = len(non_empty_values)
        unique_count = len({repr(v) for v in non_empty_values})
        missing_pct = (missing_count / total_rows * 100.0) if total_rows > 0 else 0.0
        sorted_types = sorted(type_set)

        col_reports.append(
            ColumnQuality(
                name=col,
                total_count=total_rows,
                non_empty_count=non_empty_count,
                missing_count=missing_count,
                missing_percentage=round(missing_pct, 2),
                unique_count=unique_count,
                inferred_types=sorted_types,
                is_mixed_type=len(sorted_types) > 1,
            )
        )

    dupes_detected = (
        len(find_duplicates(rows, subset=duplicate_subset))
        if rows and columns
        else 0
    )

    return QualityReport(
        source=resolved_source,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_rows=total_rows,
        total_columns=len(columns),
        columns=col_reports,
        duplicate_rows_detected=dupes_detected,
        duplicates_removed=duplicates_removed,
        invalid_records_count=validation_result.invalid_count if validation_result else 0,
        structural_issues=(
            list(validation_result.structural_issues) if validation_result else []
        ),
        validation_error_counts=(
            dict(validation_result.error_counts) if validation_result else {}
        ),
    )
