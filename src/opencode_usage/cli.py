"""Command line entry point for OpenCode Usage."""
from __future__ import annotations

import argparse

from .api import collect
from .config import load_config
from .render import render_html
from .usage import summary_text


def run_cli(config_dir: str | None, print_summary: bool, html_path: str | None) -> int:
    cfg = load_config(config_dir)
    bundle = collect(cfg)
    if print_summary:
        print(summary_text(bundle))
    if html_path:
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(render_html(bundle, "today"))
        print(f"wrote {html_path}")
    if not print_summary and not html_path:
        print(summary_text(bundle))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OpenCode Usage menu bar app")
    parser.add_argument("--print", action="store_true", help="fetch once and print a summary")
    parser.add_argument("--html", metavar="PATH", help="fetch once and write popover HTML")
    parser.add_argument(
        "--config-dir",
        help="settings directory (default: ~/Library/Application Support/OpenCode Usage)",
    )
    args = parser.parse_args(argv)
    if args.print or args.html:
        return run_cli(args.config_dir, args.print, args.html)
    from .ui import run_gui

    return run_gui(load_config(args.config_dir))
