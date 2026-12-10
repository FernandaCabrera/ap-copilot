# Test results

Manual end-to-end tests in the Copilot Studio test chat (**Preview**). First run on 8 December 2026 (agent then called Alice, instructions v1). Re-run on 9 December 2026 with the agent renamed **Loco** and [instructions v2](../copilot-studio/agent-instructions.md); the screenshots are from the re-run. Each test used a new chat, one invoice PDF from `data/invoices/` and the message "Process this invoice."

| # | Invoice | Scenario | Expected | Agent's result | Pass |
|---|---|---|---|---|---|
| 1 | `INV_01_SUP-003.pdf` | Clean invoice | MATCHED, can_post = true, no approval | MATCHED, can_post = true, no approval | ✅ |
| 2 | `INV_02_SUP-011.pdf` | Price 12% above PO | EXCEPTION · PRICE_VARIANCE, approval required, supplier email draft | EXCEPTION · PRICE_VARIANCE, approval required, email drafted and not sent | ✅ |
| 3 | `INV_03_SUP-001.pdf` | Invoice number already posted | EXCEPTION · DUPLICATE_INVOICE, approval required | EXCEPTION · DUPLICATE_INVOICE | ✅ |

## 1. Clean invoice: MATCHED

Northern Lights Office Supply (SUP-003), invoice 003-8001, PO-26003, 1 × 950.00 CAD, GST 5% 47.50, total 997.50 CAD.

> Invoice 003-8001 from Northern Lights Office Supply passed validation and can be posted (can_post = true). No human approval is required.
> Supplier: active, tax ID and currency (CAD) match the supplier record. Three-way match: unit price 950.00 CAD matches the PO; invoiced quantity 1 equals ordered and received. Duplicate check, GST and totals: all passed.

![Matched](screenshots/01-matched.png)

## 2. Price variance: EXCEPTION + supplier email

Outback Industrial Supplies (SUP-011), invoice 011-8002, PO-26026, DATA-LIC 1 × 504.00 AUD, GST 10% 50.40, total 554.40 AUD.

> Result: EXCEPTION (can_post = false). DATA-LIC is invoiced at AUD 504.00, but the purchase order price is AUD 450.00. That is 12.0% higher, and the policy allows up to 2%. Amount over the order: AUD 54.00 plus AUD 5.40 GST, AUD 59.40 in total. At the PO price, the total would be AUD 495.00. requires_approval = true (reason: exception).

Re-run with instructions v2: the approval line now reads *"This invoice needs human review and approval because of the exception. No approval flow is connected yet, so no approval has been started."*

![Price variance](screenshots/02-price-variance.png)

Re-run with "Process this invoice and draft the supplier email.": the agent ran three steps (extracting invoice data, validating invoice, drafting supplier email), kept the approval line correct and drafted the email without sending it.

![Supplier email draft](screenshots/03-supplier-email.png)

Email drafted by the Communication skill on the first run (shortened):

> **To:** accounts@outback.example.com · **Subject:** Invoice 011-8002 – price differs from PO-26026
> We cannot process this invoice yet because the price doesn't match the purchase order: DATA-LIC invoiced at AUD 504.00 per unit against AUD 450.00 on the PO (+AUD 54.00, +12.0%) … Could you please send a credit note for AUD 59.40 (incl. GST) or a corrected invoice at the PO price, or explain the price difference with supporting documents?

## 3. Duplicate: EXCEPTION

Maple Leaf Packaging Ltd (SUP-001), invoice 001-7001, PO-26016, total 12,600.00 CAD. The same invoice number is in `data/invoice_history.csv` as already posted, so paying it again would be a double payment. The agent returned EXCEPTION (can_post = false): invoice 001-7001 was already posted for this supplier with the same PO and total, only the date differs (2026-11-04 vs 2026-10-13), so it is probably a resubmission and paying it would pay the supplier twice. It offered to draft an email asking the supplier to confirm, and again said no approval had been started.

![Duplicate](screenshots/04-duplicate.png)

## What the tests also showed

- **Safe failure.** Before the API key was fixed, every tool call returned HTTP 401. The agent still extracted the data but said "This invoice is not cleared to post" and did not invent a validation result.
- **One issue found, fixed and verified.** On the first run of test 2 the agent said "The approval flow has started", but no approval flow exists yet. Instructions v2 in [`copilot-studio/agent-instructions.md`](../copilot-studio/agent-instructions.md) forbid it. On the re-run, tests 2 and 3 both say no approval has been started.
- **Test design matters.** Re-sending INV_01 returned MATCHED, which is correct: a duplicate is an invoice number that was *posted*, not one that was only processed before.

## Automated tests (MCP server)

`pytest` in `mcp-server/` runs 37 tests on every push (GitHub Actions). All 30 invoices in `data/test_cases.csv` return the expected result and reasons, and the MCP endpoint is tested over HTTP with and without the API key.

## Next

Run the 30-case evaluation set (`data/copilot_eval_set.csv`) in Copilot Studio **Evaluation** and record the score here.
