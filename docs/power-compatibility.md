# IBM POWER (`ppc64le`) Compatibility Guide

OpenData Toolkit is designed to run cleanly across `x86_64`, `arm64`, and IBM POWER (`ppc64le`) Linux environments.

> **Testing Status Notice**: Current automated tests have been executed on local non-POWER hardware (`x86_64` / Windows). **POWER / POWER10 (`ppc64le`) hardware compatibility has not yet been tested on physical IBM POWER hardware.** Use the checklist below when validating on a POWER system.

---

## Why Pure Python + `openpyxl` Matters on `ppc64le`

Many Python data stacks pull in C, C++, or Fortran extensions (`numpy`, `pandas`, `pyarrow`) that can fail to build or lack prebuilt `manylinux_ppc64le` wheels for newer Python releases.

OpenData Toolkit intentionally keeps its dependency footprint minimal:

| Dependency | Role | Implementation | `ppc64le` Notes |
| --- | --- | --- | --- |
| Python Standard Library (`csv`, `re`, `urllib.parse`, `json`, `pathlib`) | CSV I/O, cleaning, email/URL validation, reporting | Built-in | Ships with Python on all architectures |
| `openpyxl >= 3.1.0` | `.xlsx` Excel reading and export | Pure Python (`py3-none-any`) | Installs from a universal wheel with no C compiler required |
| `et_xmlfile` | XML streaming dependency of `openpyxl` | Pure Python (`py3-none-any`) | Installs from a universal wheel |
| `pytest >= 8.0.0` *(dev only)* | Automated test suite | Pure Python (`py3-none-any`) | Installs from a universal wheel |

Because all runtime and test dependencies are pure Python (`py3-none-any` wheels), installation does not require `gcc`, `gfortran`, or native wheel compilation on `ppc64le`.

---

## Verifying on a `ppc64le` Linux System

1. Confirm architecture and Python version:
   ```bash
   uname -m
   # Expected on IBM POWER little-endian Linux: ppc64le
   python3 --version
   ```
2. Install in a clean virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```
3. Run built-in environment diagnostics:
   ```bash
   opendata-toolkit sysinfo
   ```
   Verify `"machine": "ppc64le"`, `"byteorder": "little"`, and `"all_passed": true`.
4. Run the automated test suite and sample examples:
   ```bash
   pytest
   python examples/clean_csv_pipeline.py
   python examples/clean_excel_workflow.py
   ```

---

## Identifying Architecture-Specific Issues

When testing on `ppc64le` (or big-endian `ppc64` / alternative Linux environments), inspect these areas first:

1. **Locale & Default Encoding Differences**:
   - Minimal Linux containers (`LANG=C` or `POSIX`) often default `locale.getpreferredencoding()` to `ANSI_X3.4-1968` (`ascii`).
   - OpenData Toolkit explicitly specifies UTF-8 / fallback encodings in `read_csv`, `export_csv`, and `QualityReport.to_json`/`to_markdown`, rather than relying on system locale defaults.
   - Check `preferred_encoding` in `opendata-toolkit sysinfo` if you observe encoding errors in external scripts.
2. **Endianness & Binary Formats**:
   - `ppc64le` is little-endian (`sys.byteorder == "little"`). All inputs/outputs in OpenData Toolkit are UTF-8 text (`CSV`, `JSON`, `Markdown`) or ZIP/XML (`XLSX` via `openpyxl`), avoiding raw architecture-dependent binary structs.
3. **Filesystem Path Separators & Case Sensitivity**:
   - Linux filesystems (`ext4`, `xfs`) are case-sensitive, unlike Windows NTFS. All module imports and sample file paths use `pathlib.Path` and exact lowercase filenames.
4. **Optional Future Extensions**:
   - If future releases introduce optional native extensions (such as `pyarrow` or `duckdb`), keep them strictly optional extras (`[parquet]`) so core `opendata-toolkit` remains pure Python on `ppc64le`.

If you run tests on IBM POWER / POWER10 hardware, please share your `opendata-toolkit sysinfo` and `pytest` output using the POWER Compatibility issue template in `.github/ISSUE_TEMPLATE/power_compatibility.md`.
