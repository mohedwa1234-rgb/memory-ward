"""MemoryWard MCP server (stdio, zero dependencies).

Exposes the open deterministic scanner to any MCP host (Claude Code,
Cursor, Gemini CLI, DeepSeek Harness, ...):

  * ``scan_memory`` — audit memory entries (inline array or a local path
    to a JSON/JSONL/Markdown memory store) and return findings, the
    health score, and the quarantine plan. Runs fully offline.
  * ``pool_status`` — ask the hosted trial how much of today's shared
    free pool is left. Fails gracefully when offline.

Open-core split: this server is a thin open client. The semantic hosted
engine is closed source and is not in this repo; nothing here calls it
except the public pool-status endpoint.

Protocol: newline-delimited JSON-RPC 2.0 over stdio, per the MCP spec.
Implemented directly on the standard library so the package stays
dependency-free, exactly like the CLI.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Optional

from . import __version__
from .report import render_terminal
from .scanner import entries_from_data, scan_entries, scan_path

DEFAULT_POOL_URL = "https://ai-code-security-gate.onrender.com/memory-ward/pool"
_DEFAULT_PROTOCOL = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "scan_memory",
        "description": (
            "Audit an AI agent's long-term memory store for poisoned "
            "instruction-like entries, secrets/PII, contradictions, stale "
            "facts, duplicates/junk, and self-contamination. Returns "
            "findings with evidence, a health score (0-100), and a "
            "quarantine plan. Never auto-deletes. Runs locally and offline. "
            "Provide either `entries` (an array of memory entries, or a "
            "Mem0/Zep-style export object) or `path` (a local file or "
            "folder: JSON, JSONL, or Markdown memory folder)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "entries": {
                    "description": (
                        "Memory entries to audit: an array of strings or "
                        "objects (memory/text/content + optional id and "
                        "created_at), or an export object with a "
                        "results/memories/entries list."
                    ),
                },
                "path": {
                    "type": "string",
                    "description": (
                        "Local path to a memory file or folder "
                        "(JSON, JSONL, Markdown memory folder, Mem0/Zep export)."
                    ),
                },
                "stale_days": {
                    "type": "integer",
                    "description": "Entries older than this many days are flagged stale (default: 180).",
                    "default": 180,
                },
            },
        },
        "annotations": {
            "title": "Scan agent memory",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "pool_status",
        "description": (
            "Check the MemoryWard hosted free trial: how much of today's "
            "shared pool of 500 memory scans (for everyone combined, "
            "renewing daily) is left. The local scan_memory tool stays "
            "free and offline regardless of the pool."
        ),
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {
            "title": "Hosted free-pool status",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    },
]


def _text_result(text: str, structured: Optional[dict[str, Any]] = None,
                 is_error: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }
    if structured is not None:
        result["structuredContent"] = structured
    return result


def call_scan_memory(arguments: dict[str, Any]) -> dict[str, Any]:
    stale_days = arguments.get("stale_days", 180)
    if not isinstance(stale_days, int) or stale_days < 0:
        return _text_result("stale_days must be a non-negative integer.", is_error=True)
    path = arguments.get("path")
    entries_data = arguments.get("entries")
    try:
        if path:
            result = scan_path(str(path), stale_days=stale_days)
        elif entries_data is not None:
            entries = entries_from_data(entries_data, source="mcp:entries")
            result = scan_entries(entries, source="mcp:entries", stale_days=stale_days)
        else:
            return _text_result(
                "Provide either `entries` (array or export object) or `path` "
                "(local memory file/folder) to scan_memory.",
                is_error=True,
            )
    except FileNotFoundError as exc:
        return _text_result(f"scan_memory: {exc}", is_error=True)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return _text_result(f"scan_memory: could not parse memory input: {exc}", is_error=True)
    return _text_result(render_terminal(result), structured=result.to_dict())


def call_pool_status(arguments: dict[str, Any]) -> dict[str, Any]:
    url = os.environ.get("MEMORY_WARD_POOL_URL", DEFAULT_POOL_URL)
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return _text_result(
            "Hosted pool status is unavailable right now "
            f"({exc}). The local scan_memory tool still works free and offline; "
            "the free hosted trial is a shared pool of 500 scans/day for "
            "everyone combined, renewing daily.",
            is_error=True,
        )
    remaining = payload.get("remaining", payload.get("remaining_today", "unknown"))
    text = (
        f"MemoryWard hosted free trial: {remaining} of 500 shared scans "
        f"left today (pool for everyone combined, renews daily). "
        f"Raw status: {json.dumps(payload)}"
    )
    return _text_result(text, structured=payload if isinstance(payload, dict) else {"status": payload})


_TOOL_HANDLERS = {"scan_memory": call_scan_memory, "pool_status": call_pool_status}


def handle_message(message: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Handle one JSON-RPC message. Returns a response dict, or None for notifications."""
    method = message.get("method", "")
    msg_id = message.get("id")
    params = message.get("params") or {}

    def reply(result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def error(code: int, text: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": text}}

    if method == "initialize":
        return reply({
            "protocolVersion": params.get("protocolVersion") or _DEFAULT_PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "memory-ward", "version": __version__},
            "instructions": (
                "Audit the agent's long-term memory with scan_memory before "
                "trusting it: poisoned, stale, contradictory, or "
                "secret-leaking entries corrupt every future run. "
                "MemoryWard never auto-deletes; quarantine needs human approval."
            ),
        })
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name", "")
        handler = _TOOL_HANDLERS.get(name)
        if handler is None:
            return error(-32602, f"Unknown tool: {name}")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return error(-32602, "Tool arguments must be an object.")
        return reply(handler(arguments))
    if msg_id is None:
        return None
    return error(-32601, f"Method not found: {method}")


def serve(stdin=None, stdout=None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle_message(message)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
    return 0


def main() -> int:
    return serve()


if __name__ == "__main__":
    raise SystemExit(main())
