# OpenData Toolkit

**OpenData Toolkit** is an open-source Python package and CLI designed to simplify data extraction, cleaning, deduplication, validation, quality reporting, and workflow organization for CSV and Excel datasets.

This repository contains both:
1. The Python package (`opendata_toolkit`), automated `pytest` suite (`tests/`), sample datasets (`sample_data/`), and runnable examples (`examples/`).
2. The static project website (`index.html`, `assets/`) ready for GitHub Pages or Cloudflare Pages.

---

## Core Features

- **CSV & Excel Extraction**: Read `.csv` (with BOM/delimiter detection and encoding fallback) and `.xlsx` workbooks (`openpyxl`) with clear error messages on missing or corrupted files.
- **Column & Format Cleaning**: Normalize messy headers to `snake_case`, trim/collapse whitespace, standardize mixed date formats (`YYYY-MM-DD`), and parse numeric values.
- **Missing Value Handling**: Fill missing markers (`""`, `NA`, `N/A`, `null`, `None`, `NaN`) globally or per column, normalize to `None`, or drop incomplete rows.
- **Duplicate Detection & Removal**: Identify and remove exact or key-based duplicate records (`keep="first"`, `"last"`, or `"none"`, case-sensitive or case-insensitive).
- **Email, URL & Schema Validation**: Validate emails, HTTP/HTTPS URLs, required columns, scalar types, regex patterns, numeric ranges, allowed value sets, and structural consistency. Invalid rows can be exported to quarantine files with row numbers and error details.
- **CSV & Excel Export**: Export cleaned datasets to UTF-8 CSV or formatted `.xlsx` spreadsheets (with frozen headers and auto-filters).
- **Data Quality Reports**: Generate structured completeness, uniqueness, mixed-type, duplicate, and validation reports in JSON, Markdown, or plain text.
- **Cross-Platform Diagnostics**: Pure-Python dependency footprint designed for Linux (`x86_64`, `arm64`, and IBM POWER `ppc64le`), macOS, and Windows.

---

## Repository Structure

```text
.
├── opendata_toolkit/        # Main Python package and CLI
├── tests/                   # Automated pytest test suite
├── examples/                # Runnable Python pipeline examples
├── sample_data/             # Sample raw CSV and Excel files
├── docs/                    # Architecture, Linux, POWER, and testing docs
├── .github/                 # Issue templates and CI workflow
├── assets/                  # Static website CSS, JS, and SVG favicon
├── index.html               # Project website
├── 404.html                 # Static 404 fallback page
├── pyproject.toml           # Package build and pytest configuration
├── requirements.txt         # Runtime and dev dependencies
├── LICENSE                  # MIT License
├── CONTRIBUTING.md          # Contribution guide
└── README.md                # This file
```

---

## Installation

### Prerequisites

- Python **3.10** or newer
- `pip` and `venv`

### Install Locally from Source

```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -e ".[dev]"
```

For standard non-editable installation:

```bash
pip install .
```

For Linux setup instructions (including Debian/Ubuntu and RHEL/Fedora), see [docs/linux-installation.md](docs/linux-installation.md).

---

## Quick Usage

### Python Pipeline API

```python
from opendata_toolkit import Pipeline

pipeline = (
    Pipeline.from_csv("sample_data/contacts_raw.csv")
    .clean_columns(case="snake")
    .clean_formatting(
        date_columns=["joined_date"],
        lowercase_columns=["email_address"],
    )
    .handle_missing_values(
        strategy="fill",
        column_fills={"country": "Unknown"},
    )
    .remove_duplicates(subset=["email_address"], keep="first", case_sensitive=False)
    .validate(
        required_columns=["record_id", "full_name", "email_address"],
        email_columns=["email_address"],
        url_columns=["website_url"],
        quarantine_path="examples/output/contacts_quarantine.csv",
    )
)

pipeline.export_csv("examples/output/contacts_clean.csv")
pipeline.export_excel("examples/output/contacts_clean.xlsx")

report = pipeline.quality_report()
print(report.format_text())
```

### Command-Line Interface (CLI)

```bash
# Clean, deduplicate, validate, and generate a Markdown quality report
opendata-toolkit clean sample_data/contacts_raw.csv \
  -o examples/output/contacts_clean.csv \
  --normalize-columns \
  --dedup email_address \
  --date-cols joined_date \
  --required record_id,full_name,email_address \
  --email-cols email_address \
  --url-cols website_url \
  --quarantine examples/output/contacts_quarantine.csv \
  --report examples/output/contacts_report.md

# Validate a file strictly (exits non-zero if invalid records exist)
opendata-toolkit validate sample_data/contacts_raw.csv --email-cols "Email Address" --strict

# Generate a data quality report
opendata-toolkit report sample_data/inventory_raw.xlsx --sheet Stock --format markdown

# Print runtime architecture & dependency diagnostics
opendata-toolkit sysinfo
```

You can also run the CLI via `python -m opendata_toolkit`.

---

## Testing

Run the full automated test suite:

```bash
pytest
```

Run the included examples against the sample files:

```bash
python examples/clean_csv_pipeline.py
python examples/clean_excel_workflow.py
```

See [docs/testing.md](docs/testing.md) for details on test coverage.

---

## IBM POWER (`ppc64le`) Compatibility

`opendata-toolkit` uses only the Python standard library and pure-Python `openpyxl` for `.xlsx` files so it does not require native C/Fortran extensions on `ppc64le`.

- See [docs/power-compatibility.md](docs/power-compatibility.md) for dependency notes, `opendata-toolkit sysinfo` verification steps, and architecture-specific troubleshooting.
- **Note**: Compatibility on physical IBM POWER / POWER10 (`ppc64le`) hardware has **not** yet been tested; hardware verification reports are welcome via the POWER Compatibility issue template.

---

## Roadmap

1. **Core Foundation**: CSV and Excel extraction, header normalization, missing value strategies, formatting standardization, deduplication, email/URL/schema validation, and quality reporting.
2. **Configuration & Automation**: Optional TOML config profiles (`opendata.toml`) for batch directory processing.
3. **Cross-Platform Verification**: Community verification on Linux `ppc64le` (IBM POWER) and additional Linux distributions.

---

## Connecting the Static Website to Your Public GitHub Repository

1. Publish this repository to GitHub under your account or organization.
2. Open [`assets/js/config.js`](assets/js/config.js) and set `repoUrl` (and optionally `contactEmail`) to your repository's real URL:
   ```js
   window.OPENDATA_CONFIG = {
     repoUrl: "https://github.com/<your-username>/opendata-toolkit",
     contactEmail: ""
   };
   ```
3. Preview the website locally:
   ```bash
   python -m http.server 8080
   ```
4. Deploy for free with **GitHub Pages** (`main` branch, `/ (root)`) or **Cloudflare Pages** (Framework preset: `None`, build output directory: `/`).

---

## Contributing & License

- Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and `.github/ISSUE_TEMPLATE/`.
- Licensed under the [MIT License](LICENSE).
