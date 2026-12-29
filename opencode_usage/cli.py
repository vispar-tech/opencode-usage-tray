"""Command line entry point for OpenCode Usage."""

from __future__ import annotations

import argparse
import pathlib

from .api import collect
from .config import Settings
from .render import render_html
from .ui import run_gui
from .usage import summary_text


def run_cli(print_summary: bool, html_path: str | None) -> int:
    """Run one-shot CLI output (summary and/or HTML export).

    Returns:
        Process exit code.
    """
    bundle = collect()
    if print_summary:
        print(summary_text(bundle))
    if html_path:
        with pathlib.Path(html_path).open("w", encoding="utf-8") as fh:
            fh.write(render_html(bundle, "today"))
        print(f"wrote {html_path}")
    if not print_summary and not html_path:
        print(summary_text(bundle))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse command-line arguments and run the CLI or GUI.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description="OpenCode Usage menu bar app")
    parser.add_argument(
        "--print", action="store_true", help="fetch once and print a summary"
    )
    parser.add_argument(
        "--html", metavar="PATH", help="fetch once and write popover HTML"
    )
    parser.add_argument(
        "--config-dir",
        help=(
            "settings directory (default: ~/Library/Application Support/OpenCode Usage)"
        ),
    )
    args = parser.parse_args(argv)
    Settings.reload(args.config_dir)
    if args.print or args.html:
        return run_cli(args.print, args.html)
    return run_gui()
