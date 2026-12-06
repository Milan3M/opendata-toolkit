"""Custom exceptions for OpenData Toolkit."""


class OpenDataError(Exception):
    """Base exception for all OpenData Toolkit errors."""


class DataReadError(OpenDataError):
    """Raised when an input CSV or Excel file cannot be read or parsed."""


class DataExportError(OpenDataError):
    """Raised when cleaned data or reports cannot be written to disk."""


class ValidationError(OpenDataError):
    """Raised when validation configuration is invalid or strict validation fails."""
