"""Every one of the 30 generated invoices must get the expected result from validate_invoice."""

import csv
import json
from pathlib import Path

import pytest

from ap_mcp.erp import ERP

DATA = Path(__file__).resolve().parents[2] / "data"
erp = ERP(DATA)
extracted = {e["file"]: e for e in json.loads((DATA / "extracted_invoices.json").read_text())}
cases = list(csv.DictReader((DATA / "test_cases.csv").open(encoding="utf-8")))


@pytest.mark.parametrize("case", cases, ids=[c["case_id"] for c in cases])
def test_invoice_matches_expected(case):
    inv = extracted[case["file"]]
    out = erp.validate_invoice(inv)
    assert out["result"] == case["expected_result"]
    expected = [r for r in case["expected_reasons"].split(";") if r]
    assert out["reasons"] == expected
    assert out["requires_approval"] == (case["requires_approval"] == "true")


def test_supplier_search_by_tax_id_ignores_formatting():
    s = erp.suppliers[10]
    assert erp.find_supplier(s["tax_id"].replace(" ", ""))[0]["supplier_id"] == s["supplier_id"]


def test_unknown_po_and_wrong_tax():
    inv = dict(extracted[cases[0]["file"]])
    inv["po_number"] = "PO-99999"
    inv["tax"] = inv["tax"] + 10
    inv["total"] = inv["total"] + 10
    out = erp.validate_invoice(inv)
    assert "PO_NOT_FOUND" in out["reasons"] and "TAX_MISMATCH" in out["reasons"]
    assert out["can_post"] is False
