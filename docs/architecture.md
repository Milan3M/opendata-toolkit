# Architecture & API Overview

`opendata_toolkit` is structured around small, composable modules with explicit error handling and minimal external dependencies.

## Package Layout

```text
opendata_toolkit/
├── __init__.py      # Public package exports
├── __main__.py      # Allows `python -m opendata_toolkit`
├── cli.py           # CLI subcommands: clean, validate, report, sysinfo
├── cleaners.py      # Header normalization, missing values, formatting, deduplication
├── compat.py        # Runtime platform, architecture, and dependency diagnostics
├── exceptions.py    # OpenDataError, DataReadError, DataExportError, ValidationError
├── io.py            # Dataset container, CSV/Excel readers and exporters
├── pipeline.py      # Fluent Pipeline wrapper chaining all processing steps
├── quality.py       # QualityReport generator (dict, JSON, Markdown, plain text)
└── validators.py    # Email, URL, scalar type, regex, range, and structural checks
```

## Core Design Choices

1. **Pure-Python runtime**: All extraction, cleaning, validation, and reporting logic relies on the Python standard library (`csv`, `re`, `urllib.parse`, `ipaddress`, `json`, `pathlib`, `platform`, `datetime`) plus `openpyxl` for `.xlsx` files.
2. **Non-destructive transformations**: Functional helpers return new `Dataset` or list copies rather than mutating caller inputs in place.
3. **Visible anomalies**: Invalid or inconsistent records can be routed to quarantine CSV/Excel files with `_row_number` and `_errors` columns instead of being silently dropped.
4. **Explicit encodings**: CSV readers attempt `utf-8-sig`, `utf-8`, `cp1252`, and `latin-1` in order (or use an explicit `encoding` parameter) rather than relying on OS locale defaults.
