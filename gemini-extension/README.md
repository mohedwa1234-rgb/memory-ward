# MemoryWard — Gemini CLI extension

Audit your agent's long-term memory from inside Gemini CLI: poisoned
instruction-like entries, leaked secrets/PII, contradictions, stale
facts, duplicates/junk, and self-contamination — with a health score
and a human-approved quarantine plan. MemoryWard never auto-deletes.

The extension is a thin open client: it wires Gemini CLI to the local
MemoryWard MCP server (`memory-ward mcp`, tools `scan_memory` and
`pool_status`). Scans run locally and offline; no memory content
leaves your machine. The semantic hosted engine is premium and closed
source — it is not in this repo.

## Install

1. Install the open scanner (Python 3.10+, zero dependencies):

   ```bash
   pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git
   ```

2. Install the extension:

   ```bash
   gemini extensions install https://github.com/mohedwa1234-rgb/memory-ward
   ```

3. Restart Gemini CLI and verify the server is connected:

   ```text
   /mcp list
   ```

   You should see `memory-ward` listed with the `scan_memory` and
   `pool_status` tools. Then run:

   ```text
   /memory-scan path/to/mem0-export.json
   ```

## What this extension installs

- `gemini-extension.json` (repo root, for the one-command GitHub
  install above; a copy lives in this folder for local installs) —
  the manifest wiring the local `memory-ward mcp` stdio server.
- `GEMINI.md` — context: when to scan memory, how to report findings,
  pricing.
- `commands/memory-scan.toml` — the `/memory-scan` command.
- `skills/scan-memory/SKILL.md` — the scan-memory skill.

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
