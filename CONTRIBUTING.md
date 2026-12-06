# Contributing to OpenData Toolkit

Thank you for your interest in contributing to **OpenData Toolkit**! We welcome bug reports, documentation improvements, cross-platform test reports (including Linux `x86_64`, `arm64`, and IBM POWER `ppc64le`), unit tests, and code contributions.

---

## Expectations

- Be respectful, constructive, and specific in issues and pull requests.
- Every advertised feature or bug fix must include real working code and automated tests.
- Do not submit synthetic metrics, fabricated usage claims, or untested hardware compatibility claims.

---

## Development Setup

### Prerequisites

- Python **3.10** or newer
- `git`
- `pip` and `venv`

### 1. Clone and Create a Virtual Environment

```bash
git clone https://github.com/Milan3M/opendata-toolkit.git
cd opendata-toolkit
python -m venv .venv
```

Activate it:
- **Linux / macOS**: `source .venv/bin/activate`
- **Windows (PowerShell)**: `.venv\Scripts\Activate.ps1`

### 2. Install Editable Package with Test Dependencies

```bash
pip install -e ".[dev]"
```

### 3. Run Tests and Examples

```bash
pytest
opendata-toolkit sysinfo
python examples/clean_csv_pipeline.py
python examples/clean_excel_workflow.py
```

---

## Coding & Testing Standards

- Follow PEP 8 conventions, add type hints to public functions, and write concise docstrings.
- Keep runtime dependencies pure Python whenever possible so the package remains portable across `x86_64`, `arm64`, and `ppc64le`.
- Every bug fix should include a regression test in `tests/`.
- Every new feature should include unit tests covering valid inputs, missing/malformed data, and error cases.

---

## Pull Request Process

1. Create a branch from `main` (e.g., `git checkout -b fix/csv-delimiter-detection`).
2. Implement your changes and run `pytest`.
3. Verify the static website locally if you modified `index.html` or `assets/`:
   ```bash
   python -m http.server 8080
   ```
4. Open a Pull Request describing what changed and how you tested it.

---

## Reporting Issues

Use the templates in `.github/ISSUE_TEMPLATE/`:
- `bug_report.md` for bugs and unexpected behavior
- `feature_request.md` for feature proposals
- `power_compatibility.md` for IBM POWER (`ppc64le`) test results and environment reports

---

## License

By contributing to OpenData Toolkit, you agree that your contributions will be licensed under the [MIT License](LICENSE).
