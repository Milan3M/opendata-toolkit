# Linux Installation Guide

This guide covers installing and verifying `opendata-toolkit` on Linux distributions (`Ubuntu`, `Debian`, `RHEL`, `Fedora`, etc.), including `x86_64` and `ppc64le` environments.

## Prerequisites

- Python **3.10** or newer (`python3 --version`)
- `pip` and `venv` module (`python3 -m venv --help`)
- `git` (for cloning the repository)

On Debian / Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip git
```

On RHEL / Fedora:

```bash
sudo dnf install -y python3 python3-pip git
```

## 1. Create and Activate a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

## 2. Install the Package

From the repository root directory:

```bash
# Standard installation
pip install .

# Editable installation with pytest for development and testing
pip install -e ".[dev]"
```

Or using `requirements.txt`:

```bash
pip install -r requirements.txt
pip install -e .
```

## 3. Verify Installation

```bash
opendata-toolkit sysinfo
pytest
```

`opendata-toolkit sysinfo` prints the detected Python version, OS, machine architecture (`x86_64`, `ppc64le`, `arm64`, etc.), byte order, and dependency versions.
