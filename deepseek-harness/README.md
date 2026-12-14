# MemoryWard — DeepSeek Harness plugin

A hook plugin for [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)
(`dsh`) that audits the agent's long-term memory store at the start of a
session and warns before the agent trusts poisoned, stale,
contradictory, or secret-leaking memory entries.

| Memory audit | What happens |
|---|---|
| **No critical findings** | The session proceeds; the health score is logged. |
| **Critical findings** | You are asked (approval prompt) with the findings, before the first tool call proceeds. |

The scan is the open local MemoryWard scanner — fully offline, no API
key, no account, no memory content leaves your machine. MemoryWard
never auto-deletes; quarantine is a human-approved action.

## How it works

The plugin hooks the harness's documented `tools/pre-execute` waterfall
(see the [extension cookbook](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/cookbook/extension-cookbook.md)).
Before the first tool call of the session executes, it runs
`memory-ward scan <memoryPath> --format json` once and decides from
the report. Later tool calls are not re-scanned.

## Install

Requires DeepSeek Harness (`dsh`), Node.js ≥ 20, and the open scanner
on your PATH:

```bash
pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git
```

**From a local clone** (the plugin lives in the `deepseek-harness/`
folder of the MemoryWard repo):

```bash
git clone https://github.com/mohedwa1234-rgb/memory-ward.git
dsh plugin --profile web add ./memory-ward/deepseek-harness
```

Replace `web` with your profile name if you use another one
(`headless`, `desktop`, …). Restart `dsh` after installing. Verify it
composed:

```bash
dsh --profile web --dump-config | grep -A 5 "memory-ward"
```

> Not yet on npm. Publishing is pending the maintainer's npm token;
> the local-clone install above works today.

## Configure — your memory store

Set `memoryPath` in your profile's patch file at
`~/.dsh/profiles/<profile>/cordis.patch.yml`:

```yaml
- id: memory-ward
  name: deepseek-harness-memory-ward
  config:
    memoryPath: /path/to/memory-export.json   # JSON/JSONL, Mem0/Zep export, or a Markdown memory folder
    command: memory-ward                      # optional, scanner command on PATH
    staleDays: 180                            # optional, staleness threshold
    failOpen: true                            # optional, default true (see below)
    timeoutMs: 30000                          # optional, per-scan deadline in ms
```

With no `memoryPath` set, the plugin logs a warning and skips the
audit — it never guesses which store is yours.

## When the scanner cannot run

This is an audit warning, not a gate, so it **fails open by default**:
if the `memory-ward` command is missing or the scan errors, the
session proceeds and the reason is logged. Set `failOpen: false` to be
asked before proceeding instead.

## Pricing

The local scanner and this plugin are free forever. The hosted engine
(semantic contradiction analysis, stale checks vs your source of
truth, scheduled audits with diff alerts) is premium and closed
source: Indie $19/mo, Team $49/mo, API $2/scan. Free hosted trial:
shared pool of 500 scans/day for everyone combined, first come first
served; hosted scan data is deleted after 24 hours. See the
[main README](../README.md#pricing).

## Limitations (honest)

- The scan runs before the **first tool call**, not at process start,
  because `tools/pre-execute` is the documented hook point. A session
  that never calls a tool is never scanned.
- It scans **once per session**. Memory written during the session is
  audited next session (or run `memory-ward scan` manually / in CI).
- **Deterministic checks only.** Deep semantic analysis is the hosted
  premium engine.
- Not a memory store, not a write firewall. It audits the store you
  already have and never auto-deletes.
