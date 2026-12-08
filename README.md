# AP Copilot: multi-agent invoice processing in Microsoft Copilot Studio

[Español](README.es.md) · [![CI](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/FernandaCabrera/ap-copilot/actions/workflows/ci.yml)

**AP Copilot cuts supplier invoice entry and checking from minutes to seconds. A person still approves every exception.**

Supplier invoices arrive by email. Someone types them in, checks them against the purchase order and chases approvals. That is slow, and errors such as wrong prices or duplicate payments slip through. AP Copilot is a set of AI agents built in **Microsoft Copilot Studio** that:

1. **Extracts** the invoice data from the PDF.
2. **Validates** it against the ERP through a custom **MCP server**: supplier status, duplicates, three-way match (price ±2% of PO, quantity ≤ received), GST and totals.
3. **Explains** each exception in plain language and **drafts the email** to the supplier.
4. **Asks a person for approval** in Teams when there is an exception or the total is above 5,000.

> Status: in progress (built step by step while preparing for the Microsoft **AB-620 AI Agent Builder** certification). All data is fictional.

## Architecture

```
 Outlook (new invoice email)            Teams / test chat
            │                                   │
            ▼                                   ▼
 ┌──────────── AP Copilot (orchestrator, generative orchestration) ─────────────┐
 │  Knowledge: AP Policy PDF (grounded answers with citations)                  │
 │  ├─ Extractor ───── invoice PDF → structured JSON                            │
 │  ├─ Validator ───── MCP tools ──► AP Copilot MCP server                      │
 │  │                                (Python · Azure Container Apps)            │
 │  │                                search_supplier · get_purchase_order ·     │
 │  │                                find_previous_invoices · validate_invoice  │
 │  ├─ Communication ─ draft email to supplier (never sent automatically)       │
 │  └─ Agent flow ──── approval in Teams ─► Dataverse "Invoice" table (audit)   │
 └──────────────────────────────────────────────────────────────────────────────┘
```

**Design decisions**
- **The model reads, code decides.** The language model extracts and explains. Money rules run in deterministic, unit-tested code in the MCP server, so the same invoice always gets the same answer.
- **Human in the loop.** The agent never posts or approves on its own when there is an exception or a high amount.
- **Specialists.** Extraction, validation and communication are separate specialists, each with one job and its own instructions, so each one is easier to test and improve. While the agent runs on a Copilot Studio trial they are built as skills inside the orchestrator, because connected agents must be published first.
- **ALM from day one.** Everything lives in a Power Platform solution with environment variables, and moves from Dev to Test through a pipeline.

## Progress

- [x] Dev environment with Dataverse and the `AP Copilot` solution (publisher prefix `fcr`)
- [x] Orchestrator agent with instructions, grounded on the AP Policy PDF
- [x] Extractor: reads an invoice PDF and returns structured JSON
- [x] MCP server: 4 tools, API key auth, 34 tests, container image built by CI
- [ ] Deploy the MCP server to Azure Container Apps and connect it as the Validator's tools
- [ ] Communication: supplier email drafts
- [ ] Approval flow in Teams and Dataverse audit table
- [ ] Evaluation with the 30 test invoices
- [ ] Export the solution and move it from Dev to Test with a pipeline

## Repository

| Folder | What it has |
|---|---|
| `data/` | Fictional dataset: 15 suppliers (CA, NZ, AU), 40 purchase orders, posted invoice history, **30 invoice PDFs**, AP policy PDF, test cases and Copilot Studio evaluation set |
| `scripts/generate_data.py` | Regenerates the whole dataset (seeded, reproducible) |
| `mcp-server/` | MCP server (Python, MCP SDK v2, Streamable HTTP) with 4 tools, API key auth and tests |
| `Dockerfile` · `.github/workflows/ci.yml` | Container image for the MCP server. CI runs the tests and publishes the image to GitHub Container Registry |
| `copilot-studio/` | Agent instructions and prompts to paste into Copilot Studio; exported solution goes here |
| `docs/` | [Azure deployment guide](docs/deploy-azure.md), screenshots, evaluation results |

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
pytest                      # 34 tests: all 30 invoices give the expected result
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

In the agent, go to **Tools → Add a tool → New tool → Model Context Protocol**. Enter the server name, a description and the URL `https://<your-app>/mcp`. Choose **API key** authentication with header `x-api-key`. Create the connection, then add the tools to the Validator agent. Create the tool inside the solution so it moves with the pipeline.

## Results

_Evaluation results, screenshots and a 2-minute demo video will be added here._

## About

Built by **Fernanda Cabrera**, an AI agent builder working with Microsoft Copilot Studio and Power Platform. I have a background in inventory, SAP and Power BI in Canada and New Zealand.
I build AI agents that automate finance and operations workflows.
[Upwork](https://www.upwork.com/freelancers/~01d97c7f4fbf2af21f) · [GitHub](https://github.com/FernandaCabrera)

License: MIT
