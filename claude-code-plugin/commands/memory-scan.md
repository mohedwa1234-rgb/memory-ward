---
description: Audit agent memory for poisoned, stale, contradictory, and secret-leaking entries with MemoryWard
argument-hint: [memory path or folder]
allowed-tools: Bash(ls *), mcp__memory-ward__scan_memory, mcp__memory-ward__pool_status
---

# Scan agent memory with MemoryWard

Audit the agent's long-term memory before trusting it: poisoned
instruction-like entries, leaked secrets/PII, contradictions, stale
facts, duplicates/junk, and self-contamination. MemoryWard never
auto-deletes — it reports findings and a quarantine plan for the user
to approve.

## Which memory to scan

- If the user named a path ($ARGUMENTS), scan exactly that path: a
  JSON/JSONL file, a Mem0/Zep export, or a Markdown memory folder.
- If no path was named, scan this project's Claude Code memory folder:
  `~/.claude/projects/<project>/memory/` for the current project. If
  that folder does not exist or is empty, say so and ask the user
  which memory store to audit instead of guessing.
- Never scan memory stores the user did not ask for.

## How to scan

Call the MCP tool `scan_memory` with `path` set to the memory file or
folder. The scan runs locally and offline; no memory content leaves
the machine.

## Report

Report the result exactly as returned:

- Entries scanned, health score (0–100), and findings by severity.
- Every critical and high finding: category, entry id, title, and the
  evidence shown. Critical poison or secret findings mean the memory
  must not be trusted until those entries are quarantined and any real
  credential is rotated.
- The quarantine plan (quarantine now / review / cleanup), by entry id.
- If there are no findings, say the memory passed every deterministic
  check — and that this is a point-in-time check, not a guarantee.

Do not delete or edit memory entries yourself. Quarantine is a
human-approved action: present the plan and let the user decide.

## If the scan fails

If `scan_memory` is unavailable, the `memory-ward` command is probably
not installed. Tell the user to install the open scanner first:

```bash
pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git
```

then restart Claude Code. Never invent a health score or findings.
