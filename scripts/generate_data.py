"""Generate the fictional dataset for AP Copilot.

Everything here is made up: suppliers, tax IDs, emails, prices.
Run:  python scripts/generate_data.py
Output goes to ./data (CSV files, invoice PDFs and the AP policy PDF).
"""

from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INVOICES = DATA / "invoices"
random.seed(620)

TAX = {"CA": ("GST", 0.05, "CAD"), "NZ": ("GST", 0.15, "NZD"), "AU": ("GST", 0.10, "AUD")}
PRICE_TOLERANCE = 0.02
APPROVAL_THRESHOLD = 5000.00

SUPPLIERS = [
    # id, name, country, status
    ("SUP-001", "Maple Leaf Packaging Ltd", "CA", "Active"),
    ("SUP-002", "Pacific Coast Produce Inc", "CA", "Active"),
    ("SUP-003", "Northern Lights Office Supply", "CA", "Active"),
    ("SUP-004", "Rocky Mountain Logistics", "CA", "Inactive"),
    ("SUP-005", "Fraser Valley Cleaning Co", "CA", "Active"),
    ("SUP-006", "Kiwi Fresh Foods Ltd", "NZ", "Active"),
    ("SUP-007", "Southern Alps IT Services", "NZ", "Active"),
    ("SUP-008", "Aotearoa Print House", "NZ", "Active"),
    ("SUP-009", "Tasman Freight Ltd", "NZ", "Inactive"),
    ("SUP-010", "Harbour City Facilities", "NZ", "Active"),
    ("SUP-011", "Outback Industrial Supplies", "AU", "Active"),
    ("SUP-012", "Coral Reef Cafe Wholesale", "AU", "Active"),
    ("SUP-013", "Sydney Harbour Electrical", "AU", "Active"),
    ("SUP-014", "Brisbane Workwear Pty Ltd", "AU", "Active"),
    ("SUP-015", "Perth Data Solutions Pty Ltd", "AU", "Active"),
]

CATALOG = {
    "CA": [("PKG-BOX-M", "Corrugated box, medium", 1.85), ("PKG-TAPE", "Packing tape 48mm", 3.40),
           ("PRD-APL", "Apples, case 18kg", 42.00), ("OFF-PAPER", "Copy paper A4, box", 38.50),
           ("CLN-SVC", "Office cleaning, monthly", 950.00), ("LOG-PALLET", "Pallet delivery", 120.00)],
    "NZ": [("FD-KIWI", "Kiwifruit, tray", 18.20), ("IT-SUP-HR", "IT support, hourly", 135.00),
           ("PRT-FLYER", "Flyers A5, 1000 units", 210.00), ("FAC-MAINT", "Facility maintenance visit", 380.00),
           ("FRT-PALLET", "Freight per pallet", 95.00)],
    "AU": [("IND-GLOVE", "Safety gloves, box 100", 24.90), ("CAF-BEANS", "Coffee beans 1kg", 31.50),
           ("ELE-LED", "LED panel 600x600", 68.00), ("WW-HIVIS", "Hi-vis vest", 14.75),
           ("DATA-LIC", "Analytics licence, monthly", 450.00)],
}

# Scenario plan for the 30 incoming invoices
SCENARIOS = (["OK"] * 18 + ["PRICE"] * 4 + ["QTY"] * 3 + ["DUPLICATE"] * 2
             + ["INACTIVE"] * 2 + ["NO_PO"] * 1)


def tax_id(country: str, n: int) -> str:
    if country == "CA":
        return f"{800000000 + n * 7919}RT0001"          # fictional CRA-style BN
    if country == "NZ":
        return f"{100 + n}-{200 + n * 3}-{300 + n * 7}"  # fictional NZ GST number
    return f"{51 + n} {100 + n * 11} {200 + n * 13} {300 + n * 17}"  # fictional ABN


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    INVOICES.mkdir(parents=True, exist_ok=True)
    for old in INVOICES.glob("*.pdf"):
        old.unlink()

    suppliers = []
    for i, (sid, name, country, status) in enumerate(SUPPLIERS, start=1):
        tname, rate, cur = TAX[country]
        slug = name.lower().split()[0]
        suppliers.append({
            "supplier_id": sid, "name": name, "country": country, "tax_id": tax_id(country, i),
            "tax_name": tname, "tax_rate": rate, "currency": cur, "status": status,
            "ap_email": f"accounts@{slug}.example.com", "payment_terms": random.choice(["Net 15", "Net 30", "Net 45"]),
        })
    sup_by_id = {s["supplier_id"]: s for s in suppliers}
    write_csv(DATA / "suppliers.csv", suppliers)

    # 40 purchase orders
    pos, lines = [], []
    start = date(2026, 9, 1)
    for n in range(1, 41):
        sup = suppliers[(n - 1) % 15]
        po = f"PO-{26000 + n}"
        pos.append({"po_number": po, "supplier_id": sup["supplier_id"],
                    "order_date": (start + timedelta(days=n * 2)).isoformat(),
                    "currency": sup["currency"], "status": "Open"})
        items = random.sample(CATALOG[sup["country"]], k=random.randint(1, 3))
        for ln, (sku, desc, price) in enumerate(items, start=1):
            qty = 1 if price > 300 else random.choice([10, 20, 25, 40, 50, 100])
            received = qty if random.random() > 0.15 else max(1, int(qty * 0.8))
            lines.append({"po_number": po, "line": ln, "sku": sku, "description": desc,
                          "qty_ordered": qty, "qty_received": received, "unit_price": f"{price:.2f}"})
    write_csv(DATA / "purchase_orders.csv", pos)
    write_csv(DATA / "po_lines.csv", lines)
    lines_by_po: dict[str, list[dict]] = {}
    for l in lines:
        lines_by_po.setdefault(l["po_number"], []).append(l)

    active_pos = [p for p in pos if sup_by_id[p["supplier_id"]]["status"] == "Active"]
    inactive_pos = [p for p in pos if sup_by_id[p["supplier_id"]]["status"] == "Inactive"]
    random.shuffle(active_pos)
    pool = iter(active_pos)

    history, invoiced_lines, cases, extracted = [], [], [], []
    hist_n = 0
    # Already-posted invoices (history) - some are the originals of duplicates
    for p in active_pos[-8:]:
        hist_n += 1
        sup = sup_by_id[p["supplier_id"]]
        sub = sum(int(l["qty_received"]) * float(l["unit_price"]) for l in lines_by_po[p["po_number"]])
        history.append({"supplier_id": sup["supplier_id"], "invoice_number": f"{sup['supplier_id'][-3:]}-{7000 + hist_n}",
                        "po_number": p["po_number"], "invoice_date": (date.fromisoformat(p["order_date"]) + timedelta(days=10)).isoformat(),
                        "total": f"{sub * (1 + float(sup['tax_rate'])):.2f}", "status": "Posted"})
        for l in lines_by_po[p["po_number"]]:
            invoiced_lines.append({"supplier_id": sup["supplier_id"], "invoice_number": history[-1]["invoice_number"],
                                   "po_number": p["po_number"], "sku": l["sku"], "qty": l["qty_received"]})
    dup_sources = iter(history[:2])
    unused_active = iter(active_pos[:-8])
    inactive_iter = iter(inactive_pos)

    scenarios = SCENARIOS[:]
    random.shuffle(scenarios)
    for idx, scenario in enumerate(scenarios, start=1):
        if scenario == "DUPLICATE":
            h = next(dup_sources)
            po = next(p for p in pos if p["po_number"] == h["po_number"])
            inv_no = h["invoice_number"]
        elif scenario == "INACTIVE":
            po = next(inactive_iter)
            inv_no = None
        else:
            po = next(unused_active)
            inv_no = None
        sup = sup_by_id[po["supplier_id"]]
        inv_no = inv_no or f"{sup['supplier_id'][-3:]}-{8000 + idx}"
        inv_lines = []
        for l in lines_by_po[po["po_number"]]:
            qty, price = int(l["qty_received"]), float(l["unit_price"])
            inv_lines.append({"sku": l["sku"], "description": l["description"], "qty": qty, "unit_price": price})
        reasons = []
        if scenario == "PRICE":
            inv_lines[0]["unit_price"] = round(inv_lines[0]["unit_price"] * random.choice([1.05, 1.08, 1.12]), 2)
            reasons.append("PRICE_VARIANCE")
        if scenario == "QTY":
            inv_lines[0]["qty"] = inv_lines[0]["qty"] + max(2, inv_lines[0]["qty"] // 4)
            reasons.append("QTY_EXCEEDS_RECEIVED")
        if scenario == "DUPLICATE":
            reasons.append("DUPLICATE_INVOICE")
        if scenario == "INACTIVE":
            reasons.append("SUPPLIER_INACTIVE")
        po_ref = "" if scenario == "NO_PO" else po["po_number"]
        if scenario == "NO_PO":
            reasons.append("MISSING_PO")

        subtotal = round(sum(l["qty"] * l["unit_price"] for l in inv_lines), 2)
        tax = round(subtotal * float(sup["tax_rate"]), 2)
        total = round(subtotal + tax, 2)
        inv_date = date(2026, 11, 1) + timedelta(days=idx)
        fname = f"INV_{idx:02d}_{sup['supplier_id']}.pdf"
        render_invoice(INVOICES / fname, sup, inv_no, inv_date, po_ref, inv_lines, subtotal, tax, total)

        extracted.append({"file": fname, "supplier_name": sup["name"], "supplier_tax_id": sup["tax_id"],
                          "invoice_number": inv_no, "invoice_date": inv_date.isoformat(), "po_number": po_ref or None,
                          "currency": sup["currency"], "lines": inv_lines, "subtotal": subtotal, "tax": tax, "total": total})
        result = "EXCEPTION" if reasons else "MATCHED"
        needs_approval = bool(reasons) or total > APPROVAL_THRESHOLD
        cases.append({"case_id": f"TC-{idx:02d}", "file": fname, "supplier_id": sup["supplier_id"],
                      "supplier_name": sup["name"], "invoice_number": inv_no, "po_number": po_ref,
                      "currency": sup["currency"], "subtotal": f"{subtotal:.2f}", "tax": f"{tax:.2f}",
                      "total": f"{total:.2f}", "scenario": scenario, "expected_result": result,
                      "expected_reasons": ";".join(reasons), "requires_approval": str(needs_approval).lower()})

    write_csv(DATA / "invoice_history.csv", history)
    write_csv(DATA / "invoiced_lines.csv", invoiced_lines)
    write_csv(DATA / "test_cases.csv", cases)
    write_eval_set(cases)
    (DATA / "extracted_invoices.json").write_text(json.dumps(extracted, indent=2), encoding="utf-8")
    render_policy(DATA / "ap_policy.pdf")
    print(f"Suppliers: {len(suppliers)}  POs: {len(pos)}  PO lines: {len(lines)}  "
          f"History: {len(history)}  Invoices: {len(cases)}")


REASON_TEXT = {
    "PRICE_VARIANCE": "the unit price is more than 2% above the purchase order price",
    "QTY_EXCEEDS_RECEIVED": "the invoiced quantity is higher than the quantity received",
    "CUMULATIVE_QTY_EXCEEDS_RECEIVED": "together with invoices already posted, the quantity is higher than received",
    "DUPLICATE_INVOICE": "this invoice number was already posted for this supplier",
    "SUPPLIER_INACTIVE": "the supplier is inactive",
    "MISSING_PO": "the invoice does not reference a purchase order",
}


def write_eval_set(cases: list[dict]) -> None:
    """Question / expected response pairs for the Copilot Studio evaluation test set."""
    rows = []
    for c in cases:
        q = (f"Validate invoice {c['invoice_number']} from {c['supplier_name']} for PO {c['po_number'] or '(none)'}, "
             f"total {c['currency']} {c['total']}.")
        if c["expected_result"] == "MATCHED":
            a = "The invoice matches the purchase order."
            a += " It needs human approval because the total is above 5,000." if c["requires_approval"] == "true" \
                else " It can be posted without approval."
        else:
            why = "; ".join(REASON_TEXT[r] for r in c["expected_reasons"].split(";"))
            a = f"The invoice has an exception: {why}. It must not be posted and needs human review."
        rows.append({"Question": q, "Expected response": a})
    write_csv(DATA / "copilot_eval_set.csv", rows)


def render_invoice(path, sup, inv_no, inv_date, po_ref, inv_lines, subtotal, tax, total) -> None:
    ss = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm)
    due = inv_date + timedelta(days=int(sup["payment_terms"].split()[1]))
    story = [
        Paragraph(f"<b>{sup['name']}</b>", ss["Title"]),
        Paragraph(f"{sup['tax_name']} / Tax ID: {sup['tax_id']} &nbsp;&nbsp; {sup['ap_email']}", ss["Normal"]),
        Paragraph("<i>FICTIONAL DOCUMENT - for portfolio testing only</i>", ss["Normal"]),
        Spacer(1, 8 * mm),
        Paragraph("<b>TAX INVOICE</b>", ss["Heading2"]),
        Table([["Invoice number", inv_no], ["Invoice date", inv_date.isoformat()], ["Due date", due.isoformat()],
               ["Purchase order", po_ref or "-"], ["Bill to", "Demo Company Ltd, Accounts Payable"],
               ["Currency", sup["currency"]]], colWidths=[45 * mm, 100 * mm]),
        Spacer(1, 6 * mm),
    ]
    rows = [["SKU", "Description", "Qty", "Unit price", "Amount"]]
    for l in inv_lines:
        rows.append([l["sku"], l["description"], str(l["qty"]), f"{l['unit_price']:,.2f}", f"{l['qty'] * l['unit_price']:,.2f}"])
    rows += [["", "", "", "Subtotal", f"{subtotal:,.2f}"],
             ["", "", "", f"{sup['tax_name']} {float(sup['tax_rate']) * 100:.0f}%", f"{tax:,.2f}"],
             ["", "", "", "TOTAL", f"{total:,.2f}"]]
    t = Table(rows, colWidths=[28 * mm, 70 * mm, 15 * mm, 30 * mm, 30 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b57")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, len(inv_lines)), 0.4, colors.grey),
                           ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                           ("FONTNAME", (3, -1), (-1, -1), "Helvetica-Bold")]))
    story += [t, Spacer(1, 8 * mm), Paragraph(f"Payment terms: {sup['payment_terms']}", ss["Normal"])]
    doc.build(story)


def render_policy(path: Path) -> None:
    ss = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    items = [
        ("1. Scope", "This policy covers supplier invoices received by Demo Company Ltd in Canada, New Zealand and Australia."),
        ("2. Three-way match", "Every invoice must reference an open purchase order. The invoice is compared with the purchase order (price) and the goods receipt (quantity)."),
        ("3. Price tolerance", f"A unit price may differ from the purchase order price by at most {PRICE_TOLERANCE:.0%}. Larger differences are a price variance exception."),
        ("4. Quantity", "The invoiced quantity may not exceed the quantity received. Partial invoices are allowed."),
        ("5. Duplicates", "An invoice number may only be posted once per supplier. Suspected duplicates are rejected and the supplier is notified."),
        ("6. Supplier status", "Invoices from inactive suppliers are not paid until Procurement reactivates the supplier."),
        ("7. Approvals", f"Any invoice with an exception, or with a total above {APPROVAL_THRESHOLD:,.0f} in its currency, requires approval by the AP lead before posting."),
        ("8. Tax", "GST rates: Canada 5%, New Zealand 15%, Australia 10%. The tax amount must match the rate for the supplier's country."),
        ("9. Supplier communication", "When an exception is found, AP emails the supplier within 2 business days explaining the issue and what is needed. Emails are reviewed by a person before sending."),
        ("10. Audit trail", "Every decision (validated, approved, rejected) is recorded with the date, the person and the reason."),
    ]
    story = [Paragraph("Accounts Payable Policy - Demo Company Ltd", ss["Title"]),
             Paragraph("<i>Fictional policy for portfolio testing</i>", ss["Normal"]), Spacer(1, 6 * mm)]
    for h, body in items:
        story += [Paragraph(f"<b>{h}</b>", ss["Heading3"]), Paragraph(body, ss["Normal"])]
    doc.build(story)


if __name__ == "__main__":
    main()
