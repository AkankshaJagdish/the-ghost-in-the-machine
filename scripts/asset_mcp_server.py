#!/usr/bin/env python3
"""Minimal local MCP server (stdio, JSON-RPC 2.0) exposing the haunting asset library."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

POWER = Path(__file__).resolve().parent.parent / ".kiro" / "powers" / "haunting-assets"

TOOLS = [
    {
        "name": "list_assets",
        "description": "List haunting assets, optionally filtered by object label",
        "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}}},
    },
    {
        "name": "get_template",
        "description": "Get the narrative beat template for an object label",
        "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}}, "required": ["label"]},
    },
]


def call_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "list_assets":
        assets = json.loads((POWER / "assets" / "library.json").read_text())["assets"]
        label = args.get("label")
        return [a for a in assets if not label or label in a["compatible_labels"]]
    if name == "get_template":
        templates = json.loads((POWER / "templates" / "narrative.json").read_text())
        return templates["beats"].get(str(args.get("label", "")), templates["generic"])
    raise ValueError(f"unknown tool: {name}")


def handle(msg: dict[str, Any]) -> dict[str, Any] | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # notification
    try:
        if method == "initialize":
            result: Any = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "haunting-assets", "version": "1.0.0"},
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params", {})
            out = call_tool(params.get("name", ""), params.get("arguments") or {})
            result = {"content": [{"type": "text", "text": json.dumps(out)}]}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}
    except Exception as exc:  # noqa: BLE001  report errors to the client, keep serving
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32000, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
