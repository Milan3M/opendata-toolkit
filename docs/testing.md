# Testing & Quality Guide

## Running the Test Suite

Install the package with development dependencies:

```bash
pip install -e ".[dev]"
```

Run all tests with `pytest`:

```bash
pytest
```

Run a specific test module:

```bash
pytest tests/test_validators.py
```

## What Is Tested

- `tests/test_io.py`: CSV BOM/delimiter/cp1252 fallback reading, empty/missing files, Excel sheet selection, missing sheet errors, corrupted `.xlsx` handling, and CSV/Excel export roundtrips.
- `tests/test_cleaners.py`: Snake-case/title/lower header normalization, duplicate header disambiguation, missing-value strategies (`fill`, `drop_row`, `normalize`), whitespace/date/numeric/case formatting, and duplicate removal (`first`, `last`, `none`).
- `tests/test_validators.py`: Email validation, HTTP/HTTPS URL validation, scalar type checks, regex patterns, numeric bounds, allowed sets, structural key checks, and quarantine output.
- `tests/test_quality_and_pipeline.py`: Quality reports (`dict`, `JSON`, `Markdown`, plain text), mixed-type detection, end-to-end `Pipeline` tests against real files in `sample_data/`, strict mode exceptions, and CLI subcommands.
- `tests/test_compat.py`: Architecture metadata (`platform.machine()`, `sys.byteorder`), Python version, `openpyxl` presence, and locale-independent UTF-8 CSV roundtrip check.

## Running Runnable Examples

```bash
python examples/clean_csv_pipeline.py
python examples/clean_excel_workflow.py
```

Outputs are generated under `examples/output/` (ignored by `.gitignore`).
