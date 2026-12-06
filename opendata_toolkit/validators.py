"""Email, URL, and record-level validation utilities."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlparse

from .cleaners import is_missing
from .io import Dataset

_EMAIL_LOCAL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+$")
_DOMAIN_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def is_valid_email(value: Any) -> bool:
    """Validate an email address string without relying on external dependencies."""
    if not isinstance(value, str):
        return False
    email = value.strip()
    if not email or len(email) > 254 or any(ch.isspace() for ch in email):
        return False
    if email.count("@") != 1:
        return False

    local, domain = email.split("@", 1)
    if not local or len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    if not _EMAIL_LOCAL_RE.match(local):
        return False

    if not domain or len(domain) > 253 or "." not in domain:
        return False

    labels = domain.split(".")
    if len(labels[-1]) < 2 or labels[-1].isdigit():
        return False
    return all(_DOMAIN_LABEL_RE.match(label) for label in labels)


def _is_valid_hostname(host: str) -> bool:
    """Check whether hostname is localhost, a valid IPv4/IPv6 address, or domain."""
    if not host:
        return False
    if host.lower() == "localhost":
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass

    if "." not in host or len(host) > 253:
        return False
    labels = host.rstrip(".").split(".")
    if len(labels[-1]) < 2 or labels[-1].isdigit():
        return False
    return all(_DOMAIN_LABEL_RE.match(label) for label in labels)


def is_valid_url(
    value: Any,
    *,
    allowed_schemes: Sequence[str] = ("http", "https"),
) -> bool:
    """Validate an HTTP/HTTPS URL string."""
    if not isinstance(value, str):
        return False
    url = value.strip()
    if not url or any(ch.isspace() for ch in url):
        return False

    parsed = urlparse(url)
    if parsed.scheme.lower() not in {s.lower() for s in allowed_schemes}:
        return False
    if not parsed.netloc:
        return False

    try:
        port = parsed.port
    except ValueError:
        return False
    if port is not None and not (1 <= port <= 65535):
        return False

    hostname = parsed.hostname
    return bool(hostname and _is_valid_hostname(hostname))


def _matches_expected_type(value: Any, expected_type: str) -> bool:
    """Check if non-missing value satisfies the expected scalar type."""
    if expected_type == "str":
        return isinstance(value, str)
    if expected_type == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return True
        if isinstance(value, str):
            return bool(re.fullmatch(r"[+-]?\d+", value.strip()))
        return False
    if expected_type == "float":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if isinstance(value, str):
            try:
                float(value.strip())
                return True
            except ValueError:
                return False
        return False
    if expected_type == "bool":
        if isinstance(value, bool):
            return True
        if isinstance(value, str):
            return value.strip().lower() in {"true", "false", "1", "0", "yes", "no"}
        return False
    if expected_type == "date":
        if isinstance(value, (date, datetime)):
            return True
        if isinstance(value, str):
            try:
                datetime.strptime(value.strip(), "%Y-%m-%d")
                return True
            except ValueError:
                return False
        return False
    raise ValueError(f"Unsupported expected type '{expected_type}'.")


@dataclass
class RecordIssue:
    """Represents a single invalid or inconsistent record."""

    row_number: int
    record: dict[str, Any]
    errors: list[str]

    def to_quarantine_dict(self) -> dict[str, Any]:
        """Return record augmented with row_number and error messages for CSV export."""
        out = dict(self.record)
        out["_row_number"] = self.row_number
        out["_errors"] = "; ".join(self.errors)
        return out


@dataclass
class ValidationResult:
    """Aggregated validation outcome across a dataset."""

    valid_rows: list[dict[str, Any]] = field(default_factory=list)
    invalid_rows: list[RecordIssue] = field(default_factory=list)
    structural_issues: list[str] = field(default_factory=list)
    error_counts: dict[str, int] = field(default_factory=dict)

    @property
    def total_rows(self) -> int:
        return len(self.valid_rows) + len(self.invalid_rows)

    @property
    def valid_count(self) -> int:
        return len(self.valid_rows)

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_rows)

    @property
    def is_valid(self) -> bool:
        return self.invalid_count == 0 and len(self.structural_issues) == 0

    def quarantine_records(self) -> list[dict[str, Any]]:
        """Return invalid rows formatted for CSV/Excel quarantine export."""
        return [issue.to_quarantine_dict() for issue in self.invalid_rows]

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation summary to a dictionary."""
        return {
            "total_rows": self.total_rows,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "is_valid": self.is_valid,
            "structural_issues": list(self.structural_issues),
            "error_counts": dict(self.error_counts),
        }


def validate_records(
    data: Dataset | Sequence[Mapping[str, Any]],
    *,
    required_columns: Sequence[str] | None = None,
    email_columns: Sequence[str] | None = None,
    url_columns: Sequence[str] | None = None,
    type_rules: Mapping[str, str] | None = None,
    regex_rules: Mapping[str, str] | None = None,
    range_rules: Mapping[str, tuple[float | None, float | None]] | None = None,
    allowed_values: Mapping[str, Sequence[Any]] | None = None,
    custom_validators: Mapping[str, Callable[[Any], bool]] | None = None,
) -> ValidationResult:
    """Validate records for missing required fields, bad emails/URLs, type mismatches, and inconsistencies."""
    is_dataset = isinstance(data, Dataset)
    rows = [dict(r) for r in (data.rows if is_dataset else data)]
    expected_headers = list(data.columns) if is_dataset else (list(rows[0].keys()) if rows else [])

    req_cols = list(required_columns or [])
    email_cols = list(email_columns or [])
    url_cols = list(url_columns or [])
    t_rules = dict(type_rules or {})
    r_rules = {col: re.compile(pattern) for col, pattern in (regex_rules or {}).items()}
    num_ranges = dict(range_rules or {})
    enums = {col: set(vals) for col, vals in (allowed_values or {}).items()}
    custom_fns = dict(custom_validators or {})

    structural_issues: list[str] = []
    error_counts: dict[str, int] = {}

    if expected_headers:
        for col in req_cols:
            if col not in expected_headers:
                structural_issues.append(f"Required column '{col}' is missing from dataset headers.")

    def record_error(errors: list[str], key: str, message: str) -> None:
        errors.append(message)
        error_counts[key] = error_counts.get(key, 0) + 1

    valid_rows: list[dict[str, Any]] = []
    invalid_rows: list[RecordIssue] = []

    for idx, row in enumerate(rows, start=1):
        errors: list[str] = []

        # Structural check: extra or missing keys relative to dataset schema
        if expected_headers:
            missing_keys = [k for k in expected_headers if k not in row]
            extra_keys = [k for k in row.keys() if k not in expected_headers]
            if missing_keys:
                record_error(
                    errors,
                    "structural:missing_keys",
                    f"Missing keys compared to header: {missing_keys}",
                )
            if extra_keys:
                record_error(
                    errors,
                    "structural:extra_keys",
                    f"Unexpected extra keys: {extra_keys}",
                )

        # Required values check
        for col in req_cols:
            if is_missing(row.get(col)):
                record_error(errors, f"required:{col}", f"Missing required value for '{col}'.")

        # Email format check
        for col in email_cols:
            val = row.get(col)
            if not is_missing(val) and not is_valid_email(str(val)):
                record_error(errors, f"email:{col}", f"Invalid email address in '{col}': {val!r}")

        # URL format check
        for col in url_cols:
            val = row.get(col)
            if not is_missing(val) and not is_valid_url(str(val)):
                record_error(errors, f"url:{col}", f"Invalid URL in '{col}': {val!r}")

        # Scalar type check
        for col, expected_type in t_rules.items():
            val = row.get(col)
            if not is_missing(val) and not _matches_expected_type(val, expected_type):
                record_error(
                    errors,
                    f"type:{col}",
                    f"Expected {expected_type} in '{col}', got {val!r}",
                )

        # Regex pattern check
        for col, pattern in r_rules.items():
            val = row.get(col)
            if not is_missing(val) and not pattern.match(str(val).strip()):
                record_error(
                    errors,
                    f"regex:{col}",
                    f"Value in '{col}' does not match pattern '{pattern.pattern}': {val!r}",
                )

        # Numeric range check
        for col, (min_val, max_val) in num_ranges.items():
            val = row.get(col)
            if not is_missing(val):
                try:
                    num = float(str(val).strip()) if isinstance(val, str) else float(val)
                except (TypeError, ValueError):
                    record_error(
                        errors,
                        f"range:{col}",
                        f"Non-numeric value in range-checked '{col}': {val!r}",
                    )
                else:
                    if min_val is not None and num < min_val:
                        record_error(
                            errors,
                            f"range:{col}",
                            f"Value in '{col}' ({num}) is below minimum {min_val}.",
                        )
                    if max_val is not None and num > max_val:
                        record_error(
                            errors,
                            f"range:{col}",
                            f"Value in '{col}' ({num}) exceeds maximum {max_val}.",
                        )

        # Allowed value set check
        for col, allowed in enums.items():
            val = row.get(col)
            if not is_missing(val) and val not in allowed:
                record_error(
                    errors,
                    f"allowed:{col}",
                    f"Unexpected value in '{col}': {val!r}",
                )

        # Custom predicate check
        for col, predicate in custom_fns.items():
            val = row.get(col)
            if not is_missing(val) and not predicate(val):
                record_error(
                    errors,
                    f"custom:{col}",
                    f"Custom validation failed for '{col}': {val!r}",
                )

        if errors:
            invalid_rows.append(RecordIssue(row_number=idx, record=row, errors=errors))
        else:
            valid_rows.append(row)

    return ValidationResult(
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
        structural_issues=structural_issues,
        error_counts=error_counts,
    )
