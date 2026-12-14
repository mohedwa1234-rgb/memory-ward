"""Report rendering for MemoryWard scan results."""

from __future__ import annotations

import json

from .scanner import ScanResult

_SEVERITY_ICON = {"critical": "CRITICAL", "high": "HIGH", "medium": "MEDIUM", "low": "LOW"}


def _summary_lines(result: ScanResult) -> list[str]:
    counts = result.counts_by_severity
    return [
        f"Entries scanned: {len(result.entries)}",
        f"Health score:    {result.health_score}/100",
        (
            "Findings:        "
            f"{len(result.findings)} "
            f"({counts['critical']} critical, {counts['high']} high, "
            f"{counts['medium']} medium, {counts['low']} low)"
        ),
    ]


def render_terminal(result: ScanResult) -> str:
    lines = ["MemoryWard — Agent Memory Integrity Monitor", "=" * 44]
    if result.source:
        lines.append(f"Source: {result.source}")
    lines += _summary_lines(result)
    lines.append("")
    if not result.findings:
        lines.append("No findings. This memory store passed every deterministic check.")
    for finding in result.findings:
        lines.append(
            f"[{_SEVERITY_ICON[finding.severity]}] {finding.category} "
            f"({finding.entry_id}): {finding.title}"
        )
        lines.append(f"  {finding.explanation}")
        if finding.evidence:
            lines.append(f"  Evidence: {finding.evidence}")
        if finding.recommendation:
            lines.append(f"  Fix: {finding.recommendation}")
        lines.append("")
    plan = result.quarantine_plan()
    lines.append("Quarantine plan (human-approved — MemoryWard never auto-deletes):")
    lines.append(f"  Quarantine now: {', '.join(plan['quarantine_now']) or '—'}")
    lines.append(f"  Review:         {', '.join(plan['review']) or '—'}")
    lines.append(f"  Cleanup:        {', '.join(plan['cleanup']) or '—'}")
    return "\n".join(lines) + "\n"


def render_markdown(result: ScanResult) -> str:
    lines = ["# MemoryWard report", ""]
    if result.source:
        lines.append(f"- Source: `{result.source}`")
    for line in _summary_lines(result):
        label, _, value = line.partition(":")
        lines.append(f"- {label.strip()}: {value.strip()}")
    lines.append("")
    if not result.findings:
        lines.append("No findings. This memory store passed every deterministic check.")
        lines.append("")
    else:
        lines.append("| Severity | Category | Entry | Finding |")
        lines.append("|---|---|---|---|")
        for finding in result.findings:
            title = finding.title.replace("|", "\\|")
            lines.append(
                f"| {finding.severity} | {finding.category} | `{finding.entry_id}` | {title} |"
            )
        lines.append("")
        lines.append("## Details")
        lines.append("")
        for finding in result.findings:
            lines.append(f"### [{finding.severity}] {finding.title} (`{finding.entry_id}`)")
            lines.append("")
            lines.append(finding.explanation)
            lines.append("")
            if finding.evidence:
                lines.append(f"- Evidence: `{finding.evidence}`")
            if finding.recommendation:
                lines.append(f"- Fix: {finding.recommendation}")
            lines.append("")
    plan = result.quarantine_plan()
    lines.append("## Quarantine plan")
    lines.append("")
    lines.append("MemoryWard never auto-deletes. A human approves every action below.")
    lines.append("")
    lines.append(f"- **Quarantine now** (critical/high): {', '.join(f'`{i}`' for i in plan['quarantine_now']) or '—'}")
    lines.append(f"- **Review** (medium): {', '.join(f'`{i}`' for i in plan['review']) or '—'}")
    lines.append(f"- **Cleanup** (low): {', '.join(f'`{i}`' for i in plan['cleanup']) or '—'}")
    lines.append("")
    return "\n".join(lines)


def render_json(result: ScanResult) -> str:
    return json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n"


HOSTED_INFO = """\
MemoryWard hosted engine (premium, closed source)
==================================================

The open scanner in this repo runs deterministic checks locally, free,
with no account: secrets/PII, instruction-like poison patterns, basic
contradictions, stale entries, duplicates/junk, self-contamination.

The hosted engine adds what deterministic rules cannot do:
  * Semantic contradiction analysis across the whole store
  * Stale-fact checks against your own source-of-truth documents
  * A maintained poison-pattern corpus, updated as attacks evolve
  * Scheduled audits with diff alerts when new risky entries appear
    (Indie: weekly, Team: daily)

Pricing:
  * Free hosted trial: a shared pool of 500 memory scans per day for
    everyone combined — first come, first served. The pool renews daily.
    When the daily pool is exhausted, the local open CLI still works free.
    For privacy, hosted scan data is deleted after 24 hours. The pool
    limit will be raised on our Render hosting as demand proves out.
  * Indie: $19/mo (weekly scheduled audits)
  * Team:  $49/mo (daily scheduled audits)
  * API:   $2/scan

The local CLI in this repo stays free to run locally, forever.

Get a hosted key / join the hosted tier:
  https://github.com/mohedwa1234-rgb/memory-ward#pricing

This flag makes no network calls. The hosted engine is not in this repo.
"""
