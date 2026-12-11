"""Zero-dependency JSON-RPC 2.0 stdio MCP server for Omni-Skills."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .indexer import load_index
from .router import get_skill_content, route_task, search_skills

TOOLS = [
    {
        "name": "omni_search_skills",
        "description": "Search the indexed catalog of 1,000+ skills by keyword, intent, or domain.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords or task intent"},
                "domain": {"type": "string", "description": "Optional domain filter"},
                "limit": {"type": "integer", "description": "Max results (default 8)", "default": 8},
            },
            "required": ["query"],
        },
    },
    {
        "name": "omni_get_skill",
        "description": "Load the full SKILL.md instructions for a specific skill by ID or name.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "identifier": {"type": "string", "description": "Skill ID or exact/partial name"},
                "max_chars": {"type": "integer", "description": "Max characters to return", "default": 24000},
            },
            "required": ["identifier"],
        },
    },
    {
        "name": "omni_route_task",
        "description": "Analyze a user task and recommend the best domain and top matching skills.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "User task description"},
                "limit": {"type": "integer", "description": "Max candidate skills (default 5)", "default": 5},
            },
            "required": ["task"],
        },
    },
    {
        "name": "omni_list_domains",
        "description": "List all skill domains, counts, and index statistics.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def _tool_result(payload: Any, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
        "isError": is_error,
    }


def handle_request(request: dict[str, Any], index: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}

    if method == "notifications/initialized" or req_id is None:
        return None

    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "omni-skills-router", "version": __version__},
        }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments") or {}

        if tool_name == "omni_search_skills":
            res = search_skills(
                index,
                query=str(args.get("query", "")),
                domain=args.get("domain"),
                limit=int(args.get("limit", 8)),
            )
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(res)}

        if tool_name == "omni_get_skill":
            ident = str(args.get("identifier", ""))
            skill = get_skill_content(index, ident, max_chars=int(args.get("max_chars", 24000)))
            if not skill:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": _tool_result({"error": f"Skill not found: {ident}"}, is_error=True),
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(skill)}

        if tool_name == "omni_route_task":
            res = route_task(index, task=str(args.get("task", "")), limit=int(args.get("limit", 5)))
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(res)}

        if tool_name == "omni_list_domains":
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(index.get("stats", {}))}

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    """Run the stdio MCP server loop."""
    index = load_index()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(req, index)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
