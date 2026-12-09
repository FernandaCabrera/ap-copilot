# AP Copilot: multi-agent invoice processing in Microsoft Copilot Studio

[Español](README.es.md) · [![CI](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml)

**AP Copilot cuts supplier invoice entry and checking from minutes to seconds. A person still approves every exception.**

Supplier invoices arrive by email. Someone types them in, checks them against the purchase order and chases approvals. That is slow, and errors such as wrong prices or duplicate payments slip through. AP Copilot is a set of AI agents built in **Microsoft Copilot Studio** that:

1. **Extracts** the invoice data from the PDF.
2. **Validates** it against the ERP through a custom **MCP server**: supplier status, duplicates, three-way match (price ±2% of PO, quantity ≤ received), GST and totals. For partial deliveries it also checks that all invoices for a PO line together never bill more than was received.
3. **Explains** each exception in plain language and **drafts the email** to the supplier.
4. **Flags for human approval** any invoice with an exception or a total above 5,000. It never posts, approves or sends anything on its own.

> Status: working end to end in Copilot Studio (extract → validate through MCP → explain → supplier email draft). Built while preparing for the Microsoft **AB-620 AI Agent Builder** certification. All data is fictional.

## Demo

The agent is called **Loco** (earlier drafts and the first tests called it Alice). In the Copilot Studio test chat, attach an invoice PDF and write "Process this invoice."

| Invoice | Scenario | Loco's answer |
|---|---|---|
| `INV_01_SUP-003.pdf` | Clean invoice | **MATCHED**, can be posted, no approval needed |
| `INV_02_SUP-011.pdf` | Price 12% above the PO | **EXCEPTION · PRICE_VARIANCE**: AUD 504.00 vs 450.00 on the PO, AUD 59.40 over incl. GST, needs approval, drafts the supplier email asking for a credit note |
| `INV_03_SUP-001.pdf` | Invoice already posted | **EXCEPTION · DUPLICATE_INVOICE**: blocks a double payment of CAD 12,600 |

Full answers and the supplier email: [docs/test-results.md](docs/test-results.md).

| Matched | Price variance | Supplier email draft | Duplicate |
|---|---|---|---|
| ![Matched](docs/screenshots/01-matched.png) | ![Price variance](docs/screenshots/02-price-variance.png) | ![Supplier email draft](docs/screenshots/03-supplier-email.png) | ![Duplicate](docs/screenshots/04-duplicate.png) |

![Agent build page: instructions, Communication and Extractor skills, AP ERP tool and AP Policy knowledge](docs/screenshots/06-skills.png)

![AP ERP MCP tool with its 4 tools](docs/screenshots/05-tools-ap-erp.png)

![MCP server running on Azure Container Apps (Canada Central)](docs/screenshots/08-azure-container-app.png)

**Demo video:** [watch on Google Drive](https://drive.google.com/drive/folders/1kgHzbO9BCkWNUOrSSj_62XZ_KaAxi1R0?usp=drive_link) (INV_01 matched, then INV_02 price variance with the supplier email draft).

## Architecture

```mermaid
flowchart LR
    U["AP clerk"] -->|"invoice PDF"| A["Loco<br/>orchestrator agent"]
    A --- K[("AP Policy PDF<br/>knowledge")]
    A --> E["Extractor skill<br/>PDF → JSON"]
    A --> C["Communication skill<br/>email draft, never sent"]
    A -->|"MCP tools"| M["AP Copilot MCP server<br/>Python · Azure Container Apps"]
    M --- D[("Fictional ERP<br/>suppliers · POs · posted invoices")]
    A -->|"result + draft"| U
```

MCP tools: `search_supplier` · `get_purchase_order` · `find_previous_invoices` · `validate_invoice`. More detail, the flow of one invoice and the reasons behind each choice: [docs/architecture.md](docs/architecture.md).

**Design decisions**
- **The model reads, code decides.** The language model extracts and explains. Money rules run in deterministic, unit-tested code in the MCP server, so the same invoice always gets the same answer.
- **Human in the loop.** The agent never posts, approves or sends emails on its own.
- **Safe failure.** If the ERP tools fail, the agent says the invoice is not cleared to post instead of guessing.
- **Specialists.** Extraction and communication are separate skills, each with one job and its own instructions; validation is a separate MCP server. Each part is easier to test and improve.
- **ALM from day one.** Everything lives in a Power Platform solution with environment variables, and moves from Dev to Test through a pipeline.

## Progress

- [x] Dev environment with Dataverse and the `AP Copilot` solution (publisher prefix `fcr`)
- [x] Orchestrator agent (Loco) with instructions, grounded on the AP Policy PDF
- [x] Extractor skill: reads an invoice PDF and returns structured JSON
- [x] MCP server: 4 tools, API key auth, 37 tests, container image built by CI
- [x] MCP server deployed to Azure Container Apps and connected to Loco as the AP ERP tool
- [x] Communication skill: supplier email drafts
- [x] End-to-end tests: matched, price variance + email, duplicate ([results](docs/test-results.md))
- [ ] Approval flow in Teams and Dataverse audit table
- [ ] Evaluation with the 30 test invoices in Copilot Studio
- [ ] Export the solution and move it from Dev to Test with a pipeline

## Limitations

- **Trial, not published.** The agent runs on a Copilot Studio trial, which cannot publish. It is tested in the Copilot Studio test chat (Preview), not in Teams or a website.
- **Skills instead of connected agents.** Connected agents must be published first, so the Extractor and Communication specialists are skills inside Loco.
- **No approval flow yet.** Loco flags invoices that need approval but does not start a Teams approval or write to Dataverse. An early test showed the agent could claim the flow had started; instructions v2 forbid it, and the re-test now says "No approval flow is connected yet, so no approval has been started."
- **Cold start.** The MCP server scales to zero to stay free; the first call after a quiet period takes about 30 seconds.
- **Fictional data.** Suppliers, purchase orders and invoices are generated by `scripts/generate_data.py`. The ERP is a small in-memory dataset, not a real ERP.
- **Manual evaluation so far.** Three end-to-end cases were checked by hand; the 30-case Copilot Studio evaluation is the next step. The validation rules themselves are covered by 37 automated tests.

## Repository

| Folder | What it has |
|---|---|
| `data/` | Fictional dataset: 15 suppliers (CA, NZ, AU), 40 purchase orders, posted invoice history, **30 invoice PDFs**, AP policy PDF, test cases and Copilot Studio evaluation set |
| `scripts/generate_data.py` | Regenerates the whole dataset (seeded, reproducible) |
| `mcp-server/` | MCP server (Python, MCP SDK v2, Streamable HTTP) with 4 tools, API key auth and tests |
| `Dockerfile` · `.github/workflows/ci.yml` | Container image for the MCP server. CI runs the tests and publishes the image to GitHub Container Registry |
| `copilot-studio/` | [Loco's instructions, the skills and the AP ERP tool settings](copilot-studio/agent-instructions.md); exported solution goes here |
| `docs/` | [Architecture](docs/architecture.md), [test results](docs/test-results.md), [Azure deployment guide](docs/deploy-azure.md), [screenshots](docs/screenshots/) |

## Test dataset

The 30 invoices cover realistic cases:

| Case | Count | Expected |
|---|---|---|
| Clean match | 18 | MATCHED (4 still need approval because they are above 5,000) |
| Price above PO by more than 2% | 4 | EXCEPTION · PRICE_VARIANCE |
| Quantity above goods received | 3 | EXCEPTION · QTY_EXCEEDS_RECEIVED |
| Duplicate of a posted invoice | 2 | EXCEPTION · DUPLICATE_INVOICE |
| Inactive supplier | 2 | EXCEPTION · SUPPLIER_INACTIVE |
| No purchase order | 1 | EXCEPTION · MISSING_PO |

## Run the MCP server locally

```bash
cd mcp-server
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                      # 37 tests: all 30 invoices give the expected result
ap-mcp                      # serves http://127.0.0.1:8000/mcp
npx @modelcontextprotocol/inspector   # optional: try the tools in a browser
```

Set `AP_API_KEY` to require an `x-api-key` header. `GET /health` stays open for probes.

Or with Docker, from the repo root:

```bash
docker build -t ap-copilot-mcp .
docker run -p 8000:8000 -e AP_API_KEY=change-me ap-copilot-mcp
```

## Deploy to Azure Container Apps

CI publishes the image to `ghcr.io/fernandacabrera/ap-copilot-mcp:latest`. The server runs on the Container Apps Consumption plan with scale to zero, which keeps it inside the monthly free grant. The step-by-step commands for Azure Cloud Shell are in [docs/deploy-azure.md](docs/deploy-azure.md).

## Connect it to Copilot Studio

In the agent, go to **Tools → Add a tool → New tool → Model Context Protocol**. Enter the server name, a description and the URL `https://<your-app>/mcp`. Choose **API key** authentication with header `x-api-key`. Create the connection and save the agent. Create the tool inside the solution so it moves with the pipeline. If the tool catalogue says "Couldn't load connectors", sign in to Power Automate once with the same user (make.powerautomate.com → Get started).

## About

Built by **Fernanda Cabrera**, an AI agent builder working with Microsoft Copilot Studio and Power Platform. I have a background in inventory, SAP and Power BI in Canada and New Zealand.
I build AI agents that automate finance and operations workflows.
[Upwork](https://www.upwork.com/freelancers/~01d97c7f4fbf2af21f) · [GitHub](https://github.com/FernandaCabrera)

License: MIT
