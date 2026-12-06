"""Allow execution via `python -m opendata_toolkit`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
