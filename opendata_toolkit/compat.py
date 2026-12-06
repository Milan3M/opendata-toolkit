"""Cross-platform and architecture compatibility diagnostics."""

from __future__ import annotations

import csv
import io
import locale
import platform
import sys
from importlib import metadata
from typing import Any


def _get_package_version(package_name: str) -> str | None:
    """Return installed distribution version or None if unavailable."""
    try:
        return metadata.version(package_name)
    except metadata.PackageNotFoundError:
        return None


def get_system_info() -> dict[str, Any]:
    """Return runtime environment details relevant to cross-platform testing.

    Useful when verifying behavior across x86_64, arm64, and IBM POWER (ppc64le)
    Linux environments.
    """
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine() or "unknown",
        "byteorder": sys.byteorder,
        "default_encoding": sys.getdefaultencoding(),
        "preferred_encoding": locale.getpreferredencoding(False),
        "openpyxl_version": _get_package_version("openpyxl"),
        "pytest_version": _get_package_version("pytest"),
    }


def check_environment() -> dict[str, Any]:
    """Run lightweight runtime checks for portable Python and dependency behavior."""
    info = get_system_info()
    checks: dict[str, bool] = {}

    checks["python_3_10_or_newer"] = sys.version_info >= (3, 10)
    checks["openpyxl_available"] = info["openpyxl_version"] is not None

    # Verify UTF-8 in-memory CSV round-trip independently of OS locale defaults
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["name", "city"])
    writer.writerow(["Renée", "München"])
    buf.seek(0)
    rows = list(csv.reader(buf))
    checks["utf8_csv_roundtrip"] = rows == [["name", "city"], ["Renée", "München"]]

    return {
        "system": info,
        "checks": checks,
        "all_passed": all(checks.values()),
    }
