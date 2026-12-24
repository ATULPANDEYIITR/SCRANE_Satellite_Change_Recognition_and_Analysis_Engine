"""Backward-compatible launcher for the SCRANE Python command-line interface."""

from scrane.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
