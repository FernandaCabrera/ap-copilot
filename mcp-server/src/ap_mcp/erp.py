"""A tiny mock ERP backed by the CSV files in /data, plus the AP validation rules.

The rules live here, in deterministic code, on purpose: the language model extracts
and explains, but the money decisions are made by testable code.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PRICE_TOLERANCE = 0.02
APPROVAL_THRESHOLD = 5000.00
TAX_ROUNDING_TOLERANCE = 0.05

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data"

REASON_MESSAGES = {
    "SUPPLIER_NOT_FOUND": "The supplier is not in the supplier master.",
    "SUPPLIER_INACTIVE": "The supplier is inactive.",
    "MISSING_PO": "The invoice does not reference a purchase order.",
    "PO_NOT_FOUND": "The purchase order does not exist.",
    "PO_SUPPLIER_MISMATCH": "The purchase order belongs to a different supplier.",
    "DUPLICATE_INVOICE": "This invoice number was already posted for this supplier.",
    "SKU_NOT_ON_PO": "A line on the invoice is not on the purchase order.",
    "PRICE_VARIANCE": "A unit price is more than 2% away from the purchase order price.",
    "QTY_EXCEEDS_RECEIVED": "An invoiced quantity is higher than the quantity received.",
    "CUMULATIVE_QTY_EXCEEDS_RECEIVED": ("Together with invoices already posted for this purchase order line, "
                                        "the invoiced quantity is higher than the quantity received."),
    "TAX_MISMATCH": "The tax amount does not match the supplier's GST rate.",
    "TOTAL_MISMATCH": "Subtotal plus tax does not equal the invoice total.",
}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@dataclass
class ERP:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("AP_DATA_DIR", DEFAULT_DATA_DIR)))

    def __post_init__(self) -> None:
        self.suppliers = _read(self.data_dir / "suppliers.csv")
        self.pos = {p["po_number"]: p for p in _read(self.data_dir / "purchase_orders.csv")}
        self.po_lines: dict[str, list[dict[str, str]]] = {}
        for line in _read(self.data_dir / "po_lines.csv"):
            self.po_lines.setdefault(line["po_number"], []).append(line)
        self.history = _read(self.data_dir / "invoice_history.csv")
        # Quantities already invoiced per PO line (one row per line of every posted invoice).
        # Optional file, so an older data folder without it still works.
        lines_file = self.data_dir / "invoiced_lines.csv"
        self.invoiced_lines = _read(lines_file) if lines_file.exists() else []

    # ---------- lookups ----------
    def find_supplier(self, query: str) -> list[dict[str, Any]]:
        """Match by supplier id, tax id (ignoring spaces/dashes) or part of the name."""
        q = query.strip().lower()
        q_digits = "".join(ch for ch in q if ch.isalnum())
        out = []
        for s in self.suppliers:
            tax = "".join(ch for ch in s["tax_id"].lower() if ch.isalnum())
            if q == s["supplier_id"].lower() or (q_digits and q_digits == tax) or q in s["name"].lower():
                out.append({**s, "tax_rate": float(s["tax_rate"])})
        return out

    def get_purchase_order(self, po_number: str) -> dict[str, Any] | None:
        po = self.pos.get(po_number.strip().upper())
        if not po:
            return None
        lines = [{"line": int(l["line"]), "sku": l["sku"], "description": l["description"],
                  "qty_ordered": int(l["qty_ordered"]), "qty_received": int(l["qty_received"]),
                  "qty_invoiced": self.qty_already_invoiced(po["po_number"], l["sku"]),
                  "unit_price": float(l["unit_price"])} for l in self.po_lines.get(po["po_number"], [])]
        return {**po, "lines": lines}

    def find_previous_invoices(self, supplier_id: str, invoice_number: str | None = None) -> list[dict[str, Any]]:
        return [{**h, "total": float(h["total"])} for h in self.history
                if h["supplier_id"] == supplier_id and (invoice_number is None or h["invoice_number"] == invoice_number)]

    def qty_already_invoiced(self, po_number: str, sku: str, exclude: tuple[str, str] | None = None) -> int:
        """Quantity of one PO line already billed by posted invoices.

        exclude=(supplier_id, invoice_number) leaves out that invoice, so re-checking an invoice
        that was already posted does not count its own lines twice (the duplicate check covers it).
        """
        return sum(int(r["qty"]) for r in self.invoiced_lines
                   if r["po_number"] == po_number and r["sku"] == sku
                   and (exclude is None or (r["supplier_id"], r["invoice_number"]) != exclude))

    # ---------- rules ----------
    def validate_invoice(self, invoice: dict[str, Any]) -> dict[str, Any]:
        """Three-way match + duplicate, supplier, tax and total checks."""
        reasons: list[str] = []
        details: list[str] = []

        supplier = None
        if invoice.get("supplier_id"):
            supplier = next((s for s in self.find_supplier(invoice["supplier_id"])), None)
        if supplier is None and invoice.get("supplier_tax_id"):
            supplier = next(iter(self.find_supplier(invoice["supplier_tax_id"])), None)
        if supplier is None and invoice.get("supplier_name"):
            matches = self.find_supplier(invoice["supplier_name"])
            supplier = matches[0] if len(matches) == 1 else None

        if supplier is None:
            reasons.append("SUPPLIER_NOT_FOUND")
        elif supplier["status"] != "Active":
            reasons.append("SUPPLIER_INACTIVE")

        if supplier and invoice.get("invoice_number") and \
                self.find_previous_invoices(supplier["supplier_id"], invoice["invoice_number"]):
            reasons.append("DUPLICATE_INVOICE")

        po_number = (invoice.get("po_number") or "").strip()
        po = self.get_purchase_order(po_number) if po_number else None
        if not po_number:
            reasons.append("MISSING_PO")
        elif po is None:
            reasons.append("PO_NOT_FOUND")
        elif supplier and po["supplier_id"] != supplier["supplier_id"]:
            reasons.append("PO_SUPPLIER_MISMATCH")

        lines = invoice.get("lines") or []
        if po:
            po_by_sku = {l["sku"]: l for l in po["lines"]}
            for line in lines:
                po_line = po_by_sku.get(line.get("sku"))
                if po_line is None:
                    _add(reasons, "SKU_NOT_ON_PO")
                    details.append(f"{line.get('sku')}: not on {po['po_number']}")
                    continue
                price, po_price = float(line["unit_price"]), po_line["unit_price"]
                if abs(price - po_price) > po_price * PRICE_TOLERANCE + 1e-9:
                    _add(reasons, "PRICE_VARIANCE")
                    details.append(f"{line['sku']}: invoiced {price:.2f} vs PO {po_price:.2f} "
                                   f"({(price - po_price) / po_price:+.1%})")
                qty, received = int(line["qty"]), po_line["qty_received"]
                if qty > received:
                    _add(reasons, "QTY_EXCEEDS_RECEIVED")
                    details.append(f"{line['sku']}: invoiced {qty} vs received {received}")
                else:
                    # Partial deliveries: several invoices may bill one PO line, but never more than received.
                    exclude = (supplier["supplier_id"], invoice.get("invoice_number")) if supplier else None
                    before = self.qty_already_invoiced(po["po_number"], line["sku"], exclude)
                    if before + qty > received:
                        _add(reasons, "CUMULATIVE_QTY_EXCEEDS_RECEIVED")
                        details.append(f"{line['sku']}: already invoiced {before} + this invoice {qty} "
                                       f"= {before + qty} vs received {received}")

        subtotal = float(invoice.get("subtotal") or sum(float(l["qty"]) * float(l["unit_price"]) for l in lines))
        tax = float(invoice.get("tax") or 0)
        total = float(invoice.get("total") or subtotal + tax)
        if supplier and abs(subtotal * supplier["tax_rate"] - tax) > TAX_ROUNDING_TOLERANCE:
            reasons.append("TAX_MISMATCH")
            details.append(f"tax {tax:.2f} vs expected {subtotal * supplier['tax_rate']:.2f}")
        if abs(subtotal + tax - total) > TAX_ROUNDING_TOLERANCE:
            reasons.append("TOTAL_MISMATCH")

        requires_approval = bool(reasons) or total > APPROVAL_THRESHOLD
        approval_reason = None
        if requires_approval:
            approval_reason = "exception" if reasons else f"total above {APPROVAL_THRESHOLD:,.0f}"
        return {
            "result": "EXCEPTION" if reasons else "MATCHED",
            "reasons": reasons,
            "messages": [REASON_MESSAGES[r] for r in reasons],
            "details": details,
            "requires_approval": requires_approval,
            "approval_reason": approval_reason,
            "supplier_id": supplier["supplier_id"] if supplier else None,
            "supplier_email": supplier["ap_email"] if supplier else None,
            "currency": supplier["currency"] if supplier else invoice.get("currency"),
            "total": round(total, 2),
            "can_post": not requires_approval,
        }


def _add(reasons: list[str], code: str) -> None:
    if code not in reasons:
        reasons.append(code)
