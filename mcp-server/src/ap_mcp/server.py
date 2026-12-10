"""AP Copilot MCP server: exposes the mock ERP to Copilot Studio over Streamable HTTP.

Run locally:   python -m ap_mcp.server            (http://127.0.0.1:8000/mcp)
Env vars:      AP_API_KEY   if set, requests must send header  x-api-key: <value>
               AP_DATA_DIR  folder with the CSV files (defaults to ../data)
               HOST / PORT  bind address (use HOST=0.0.0.0 in a container)
"""

from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .erp import ERP

erp = ERP()

mcp = MCPServer(
    name="ap-copilot-erp",
    title="AP Copilot mock ERP",
    instructions=(
        "Tools for an accounts payable agent. Look up suppliers and purchase orders, "
        "check for duplicate invoices, and run the deterministic invoice validation. "
        "Always call validate_invoice before saying an invoice can be posted."
    ),
    version="0.1.0",
)


@mcp.tool(description="Find suppliers by supplier id (SUP-001), tax id (GST/ABN/BN) or part of the name.")
def search_supplier(query: str) -> list[dict[str, Any]]:
    return erp.find_supplier(query)


@mcp.tool(description="Get a purchase order with its lines: ordered qty, received qty, qty already invoiced and unit price.")
def get_purchase_order(po_number: str) -> dict[str, Any]:
    po = erp.get_purchase_order(po_number)
    return po or {"error": f"Purchase order {po_number} not found"}


@mcp.tool(description="List invoices already posted for a supplier. Pass invoice_number to check for a duplicate.")
def find_previous_invoices(supplier_id: str, invoice_number: str | None = None) -> list[dict[str, Any]]:
    return erp.find_previous_invoices(supplier_id, invoice_number)


@mcp.tool(description=(
    "Validate an extracted invoice against AP policy: supplier status, duplicate, three-way match "
    "(price within 2% of PO, qty <= received, and qty already invoiced + this invoice <= received), GST and totals. Returns result MATCHED or EXCEPTION, "
    "reason codes, plain-language messages and whether human approval is required."
))
def validate_invoice(
    invoice_number: str,
    lines: list[dict[str, Any]],
    supplier_id: str | None = None,
    supplier_name: str | None = None,
    supplier_tax_id: str | None = None,
    po_number: str | None = None,
    subtotal: float | None = None,
    tax: float | None = None,
    total: float | None = None,
) -> dict[str, Any]:
    """lines: [{"sku": "PKG-TAPE", "qty": 20, "unit_price": 3.40}, ...]"""
    return erp.validate_invoice({
        "invoice_number": invoice_number, "lines": lines, "supplier_id": supplier_id,
        "supplier_name": supplier_name, "supplier_tax_id": supplier_tax_id, "po_number": po_number,
        "subtotal": subtotal, "tax": tax, "total": total,
    })


class ApiKeyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_key: str):
        super().__init__(app)
        self.api_key = api_key

    async def dispatch(self, request: Request, call_next):
        if request.url.path != "/health" and request.headers.get("x-api-key") != self.api_key:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


def build_app():
    host = os.environ.get("HOST", "127.0.0.1")
    app = mcp.streamable_http_app(stateless_http=True, json_response=True, host=host)

    async def health(_request):
        return JSONResponse({"status": "ok"})

    app.add_route("/health", health)
    if key := os.environ.get("AP_API_KEY"):
        app.add_middleware(ApiKeyMiddleware, api_key=key)
    return app


def main() -> None:
    import uvicorn

    uvicorn.run(build_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
