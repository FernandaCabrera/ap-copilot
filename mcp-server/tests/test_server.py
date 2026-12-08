"""Smoke test: the MCP server lists its tools and answers a call over Streamable HTTP."""

import asyncio
import json

from starlette.testclient import TestClient

from ap_mcp.server import build_app

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json",
           "mcp-protocol-version": "2025-06-18"}


def rpc(client, method, params, id_=1):
    r = client.post("/mcp", headers=HEADERS, json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def test_tools_over_http(monkeypatch):
    monkeypatch.delenv("AP_API_KEY", raising=False)
    with TestClient(build_app(), base_url="http://127.0.0.1:8000") as c:
        rpc(c, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "test", "version": "0"}})
        tools = rpc(c, "tools/list", {}, 2)["result"]["tools"]
        assert {t["name"] for t in tools} == {"search_supplier", "get_purchase_order",
                                              "find_previous_invoices", "validate_invoice"}
        res = rpc(c, "tools/call", {"name": "search_supplier", "arguments": {"query": "kiwi"}}, 3)["result"]
        assert "SUP-006" in json.dumps(res)


def test_api_key_required(monkeypatch):
    monkeypatch.setenv("AP_API_KEY", "secret")
    with TestClient(build_app(), base_url="http://127.0.0.1:8000") as c:
        assert c.get("/health").status_code == 200
        assert c.post("/mcp", headers=HEADERS, json={}).status_code == 401
