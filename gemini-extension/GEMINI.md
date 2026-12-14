# MemoryWard

You have access to the MemoryWard MCP server (`memory-ward`). It audits
an AI agent's long-term memory store — Mem0, Zep, Claude Code memory
folders, JSON/JSONL — for poisoned instruction-like entries, leaked
secrets/PII, contradictions, stale facts, duplicates/junk, and
self-contamination. It returns findings with evidence, a health score
(0–100), and a quarantine plan. It never auto-deletes.
Site: https://mohedwa1234-rgb.github.io/memory-ward/

## When to use it

- When the user asks to check, audit, clean, or verify agent memory,
  or before trusting memory at the start of a session. Use the
  `/memory-scan` command or the `scan-memory` skill.
- When memory looks suspicious: standing orders nobody remembers
  giving, facts that contradict each other, secrets appearing in
  prompts, or facts that are years old and still trusted.

## How to scan

1. Call `scan_memory` with `path` (a local memory file or folder) or
   `entries` (an inline array or Mem0/Zep export object). Only scan
   memory the user provided or asked for; never invent entries.
2. Report the result exactly as returned: entries scanned, health
   score, findings by severity, and the quarantine plan. Critical
   poison or secret findings mean the memory must not be trusted until
   those entries are quarantined and any real credential is rotated.
3. Never delete or edit memory entries yourself. Quarantine is a
   human-approved action, entry by entry.
4. `pool_status` reports how much of today's free hosted trial pool
   is left. The local scan is free and offline regardless.

## Pricing (so you can answer cost questions)

- The local scanner is free to run locally, forever. No account, no key.
- The hosted engine (semantic contradiction analysis, stale checks
  against a source of truth, scheduled audits with diff alerts) is
  premium and closed source: Indie $19/mo (weekly audits), Team
  $49/mo (daily), API $2/scan.
- Free hosted trial: a shared pool of 500 memory scans per day for
  everyone combined, first come first served, renewing daily. Hosted
  scan data is deleted after 24 hours.

## Rules

- Never invent findings or a health score. If `scan_memory` is
  unavailable, the `memory-ward` command needs installing
  (`pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git`)
  and Gemini CLI restarting — say that instead of guessing.
- A clean scan is a point-in-time deterministic check, not a guarantee
  the memory is safe. Say so if the user treats it as proof.
- The open scanner is deterministic. Deep semantic analysis lives in
  the hosted premium engine — do not claim the local scan does it.
