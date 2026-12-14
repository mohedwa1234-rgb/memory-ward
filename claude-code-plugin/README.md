# MemoryWard — Claude Code plugin

Audit your agent's long-term memory from inside Claude Code: poisoned
instruction-like entries, leaked secrets/PII, contradictions, stale
facts, duplicates/junk, and self-contamination — with a health score
and a human-approved quarantine plan. MemoryWard never auto-deletes.

The plugin is a thin open client: it wires Claude Code to the local
MemoryWard MCP server (`memory-ward mcp`, tools `scan_memory` and
`pool_status`). Scans run locally and offline; no memory content
leaves your machine. The semantic hosted engine is premium and closed
source — it is not in this repo.

## Install

1. Install the open scanner (Python 3.10+, zero dependencies):

   ```bash
   pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git
   ```

2. Add the marketplace and install the plugin in Claude Code:

   ```text
   /plugin marketplace add mohedwa1234-rgb/memory-ward
   /plugin install memory-ward@memory-ward
   ```

3. Restart Claude Code, then run:

   ```text
   /memory-scan
   ```

   With no argument it audits this project's Claude Code memory
   folder. Pass a path to audit any other store:
   `/memory-scan path/to/mem0-export.json`.

## What you get

- `/memory-scan` command — audit a memory file/folder and report
  findings, health score, and the quarantine plan.
- `scan-memory` skill — Claude reaches for it when you ask to check,
  audit, or clean agent memory.
- MCP tools `scan_memory` (local, offline) and `pool_status` (today's
  free hosted trial pool: a shared 500 scans/day for everyone
  combined, renewing daily).

## Pricing

The local scanner is free forever. The hosted engine (semantic
contradiction analysis, stale checks vs your source of truth,
scheduled audits with diff alerts) is Indie $19/mo, Team $49/mo, API
$2/scan. Free hosted trial: shared pool of 500 scans/day for everyone
combined, first come first served; hosted scan data is deleted after
24 hours. See the [main README](../README.md#pricing).

## Honest limits

- Deterministic checks only in the open scanner; deep semantic
  analysis is the hosted premium engine.
- Not a memory store, not a write firewall. It audits the store you
  already have.
- Never auto-deletes. Quarantine is approved by you, entry by entry.
