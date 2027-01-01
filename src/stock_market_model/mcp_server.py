"""Read-only tools for other AI apps (Claude Desktop, Claude Code, an editor).

    smm mcp          runs it over stdio

No tool writes, forecasts, trades or calls a model.
"""

from __future__ import annotations

from typing import Any

from . import ledger, scoring, trace


def forecasts(ticker: str = "", status: str = "", limit: int = 20) -> list[dict[str, Any]]:
    """Forecasts, newest last. Filter by ticker or status (open, void, graded). Odds are 0 to 1."""
    rows = [f for f in ledger.forecasts() if ticker.upper() in ("", f["ticker"]) and status in ("", f["status"])]
    return rows[-max(1, min(limit, 200)) :]


def record_status() -> dict[str, Any]:
    """How many forecasts are open, void and graded, and whether the record is intact."""
    rows, bad = ledger.forecasts(), ledger.verify()
    counts = {s: sum(f["status"] == s for f in rows) for s in ("open", "void", "graded")}
    return {"forecasts": len(rows), **counts, "intact": not bad, "problems": bad,
            "by_month": scoring.progress(rows)}  # fmt: skip


def ai_costs() -> dict[str, Any]:
    """AI calls by job and model: count, success rate, speed and dollars."""
    return trace.summary()


TOOLS = (forecasts, record_status, ai_costs)


def build() -> Any:
    from mcp.server.mcpserver import MCPServer
    from mcp.types import ToolAnnotations

    server = MCPServer("stock-market-model", instructions="Read-only record of merger forecasts and AI costs.")
    for tool in TOOLS:
        server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))(tool)
    return server
