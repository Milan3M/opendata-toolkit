"""OpenData Toolkit — Open-source Python utilities for data cleaning and validation."""

from .cleaners import (
    DEFAULT_MISSING_MARKERS,
    clean_column_name,
    clean_column_names,
    clean_formatting,
    find_duplicates,
    handle_missing_values,
    is_missing,
    normalize_columns,
    remove_duplicates,
)
from .compat import check_environment, get_system_info
from .exceptions import DataExportError, DataReadError, OpenDataError, ValidationError
from .io import Dataset, export_csv, export_excel, read_csv, read_excel
from .pipeline import Pipeline
from .quality import ColumnQuality, QualityReport, generate_quality_report
from .validators import (
    RecordIssue,
    ValidationResult,
    is_valid_email,
    is_valid_url,
    validate_records,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ColumnQuality",
    "DataExportError",
    "DataReadError",
    "Dataset",
    "DEFAULT_MISSING_MARKERS",
    "OpenDataError",
    "Pipeline",
    "QualityReport",
    "RecordIssue",
    "ValidationError",
    "ValidationResult",
    "check_environment",
    "clean_column_name",
    "clean_column_names",
    "clean_formatting",
    "export_csv",
    "export_excel",
    "find_duplicates",
    "generate_quality_report",
    "get_system_info",
    "handle_missing_values",
    "is_missing",
    "is_valid_email",
    "is_valid_url",
    "normalize_columns",
    "read_csv",
    "read_excel",
    "remove_duplicates",
    "validate_records",
]
