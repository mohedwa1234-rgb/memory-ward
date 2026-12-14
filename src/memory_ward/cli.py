"""Command-line interface for MemoryWard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .report import HOSTED_INFO, render_json, render_markdown, render_terminal
from .scanner import SEVERITY_ORDER, scan_path

_FORMATS = {"terminal": render_terminal, "json": render_json, "markdown": render_markdown}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="memory-ward",
        description=(
            "Audit your AI agent's memory: poisoned, stale, contradictory and "
            "secret-leaking entries — before they corrupt every future run. "
            "The local deterministic checks are free to run locally, forever. "
            "The hosted audit has a free daily trial: a shared pool of 500 "
            "memory scans per day for everyone combined, first come first "
            "served, renewing daily (hosted scan data is deleted after 24 "
            "hours) — see --hosted."
        ),
    )
    parser.add_argument("--version", action="version", version=f"memory-ward {__version__}")
    parser.add_argument(
        "--hosted",
        action="store_true",
        help="explain the premium hosted engine and pricing (makes no network calls)",
    )
    subparsers = parser.add_subparsers(dest="command")

    scan = subparsers.add_parser(
        "scan",
        help="scan a memory file or folder (JSON, JSONL, Markdown, Mem0/Zep export)",
    )
    scan.add_argument("path", help="memory file or folder to audit")
    scan.add_argument(
        "--stale-days",
        type=int,
        default=180,
        help="entries older than this many days are flagged stale (default: 180)",
    )
    scan.add_argument(
        "--format",
        choices=sorted(_FORMATS),
        default="terminal",
        help="report format (default: terminal)",
    )
    scan.add_argument("--output", metavar="FILE", help="write the report to FILE")
    scan.add_argument(
        "--fail-on",
        choices=sorted(SEVERITY_ORDER, key=lambda s: SEVERITY_ORDER[s]) + ["never"],
        default="critical",
        help="exit non-zero when a finding at or above this severity exists (default: critical)",
    )
    scan.add_argument(
        "--hosted",
        action="store_true",
        help="explain the premium hosted engine instead of scanning (no network calls)",
    )
    subparsers.add_parser(
        "mcp",
        help="run the MemoryWard MCP server over stdio (scan_memory + pool_status tools)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "hosted", False):
        print(HOSTED_INFO)
        return 0
    if args.command == "mcp":
        from .mcp_server import serve

        return serve()
    if args.command != "scan":
        parser.print_help()
        return 0

    try:
        result = scan_path(args.path, stale_days=args.stale_days)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(f"error: could not parse {args.path}: {exc}", file=sys.stderr)
        return 2

    report = _FORMATS[args.format](result)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        counts = result.counts_by_severity
        print(
            f"Scanned {len(result.entries)} entries, {len(result.findings)} findings "
            f"({counts['critical']} critical). Report written to {args.output}"
        )
    else:
        print(report, end="" if report.endswith("\n") else "\n")

    if args.fail_on == "never":
        return 0
    threshold = SEVERITY_ORDER[args.fail_on]
    if any(SEVERITY_ORDER[f.severity] <= threshold for f in result.findings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
