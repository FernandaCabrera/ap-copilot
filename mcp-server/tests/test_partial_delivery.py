"""One purchase order line billed by several invoices (partial deliveries).

The rule: quantity already invoiced + quantity on this invoice <= quantity received.
"""

import csv
import shutil
from pathlib import Path

import pytest

from ap_mcp.erp import ERP

DATA = Path(__file__).resolve().parents[2] / "data"


def _pick_po_line(erp: ERP) -> tuple[dict, dict, dict]:
    """A PO line with 10+ received units, an active supplier and nothing invoiced yet."""
    for po_number in erp.pos:
        po = erp.get_purchase_order(po_number)
        supplier = erp.find_supplier(po["supplier_id"])[0]
        if supplier["status"] != "Active":
            continue
        for line in po["lines"]:
            if line["qty_received"] >= 10 and line["qty_invoiced"] == 0:
                return po, line, supplier
    raise AssertionError("no suitable PO line in the dataset")


def _invoice(po, line, supplier, number, qty):
    subtotal = round(qty * line["unit_price"], 2)
    tax = round(subtotal * supplier["tax_rate"], 2)
    return {"invoice_number": number, "supplier_id": supplier["supplier_id"], "po_number": po["po_number"],
            "lines": [{"sku": line["sku"], "qty": qty, "unit_price": line["unit_price"]}],
            "subtotal": subtotal, "tax": tax, "total": round(subtotal + tax, 2)}


@pytest.fixture
def erp_with(tmp_path):
    """Copy the dataset and add already-posted invoice lines: erp_with([(invoice_no, qty), ...])."""
    for f in DATA.glob("*.csv"):
        shutil.copy(f, tmp_path / f.name)
    po, line, supplier = _pick_po_line(ERP(tmp_path))

    def build(posted: list[tuple[str, int]]):
        with (tmp_path / "invoiced_lines.csv").open("a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            for number, qty in posted:
                w.writerow([supplier["supplier_id"], number, po["po_number"], line["sku"], qty])
        return ERP(tmp_path), po, line, supplier

    return build


def test_partial_delivery_two_invoices_both_pass(erp_with):
    erp, po, line, supplier = erp_with([])
    received = line["qty_received"]
    first, second = received * 6 // 10, received - received * 6 // 10  # 10 received -> 6 then 4

    out = erp.validate_invoice(_invoice(po, line, supplier, "PART-1", first))
    assert "CUMULATIVE_QTY_EXCEEDS_RECEIVED" not in out["reasons"]
    assert "QTY_EXCEEDS_RECEIVED" not in out["reasons"]

    # The first invoice is posted, then the second one arrives for the rest.
    erp, *_ = erp_with([("PART-1", first)])
    assert erp.get_purchase_order(po["po_number"])["lines"][line["line"] - 1]["qty_invoiced"] == first
    out = erp.validate_invoice(_invoice(po, line, supplier, "PART-2", second))
    assert "CUMULATIVE_QTY_EXCEEDS_RECEIVED" not in out["reasons"]
    assert "QTY_EXCEEDS_RECEIVED" not in out["reasons"]


def test_second_invoice_over_received_is_blocked(erp_with):
    erp, po, line, supplier = erp_with([])
    received = line["qty_received"]
    first = received * 6 // 10  # 10 received -> 6 already billed, another 6 arrives

    erp, *_ = erp_with([("OVER-1", first)])
    out = erp.validate_invoice(_invoice(po, line, supplier, "OVER-2", first))
    assert out["reasons"] == ["CUMULATIVE_QTY_EXCEEDS_RECEIVED"]
    assert out["result"] == "EXCEPTION" and out["can_post"] is False
    assert f"already invoiced {first} + this invoice {first}" in out["details"][0]


def test_rechecking_a_posted_invoice_does_not_count_itself(erp_with):
    """Re-sending the same invoice is a duplicate, not a cumulative overbilling."""
    erp, po, line, supplier = erp_with([("SAME-1", 5)])
    out = erp.validate_invoice(_invoice(po, line, supplier, "SAME-1", line["qty_received"]))
    assert "CUMULATIVE_QTY_EXCEEDS_RECEIVED" not in out["reasons"]
