# Architecture

```mermaid
flowchart LR
    U["AP clerk<br/>(Copilot Studio test chat)"] -->|"attaches invoice PDF"| A

    subgraph CS["Microsoft Copilot Studio · AP-Dev environment · solution 'AP Copilot'"]
        A["Loco<br/>orchestrator agent<br/>(generative orchestration)"]
        K[("Knowledge<br/>AP Policy PDF")]
        E["Extractor skill<br/>PDF → JSON"]
        C["Communication skill<br/>supplier email draft"]
        T["AP ERP tool<br/>MCP custom connector"]
        A --- K
        A --> E
        A --> C
        A --> T
    end

    subgraph AZ["Azure Container Apps · canadacentral · scale to zero"]
        M["AP Copilot MCP server<br/>Python · Streamable HTTP<br/>x-api-key auth"]
        D[("Fictional ERP data<br/>suppliers · POs · goods received<br/>posted invoices")]
        M --- D
    end

    T -->|"HTTPS /mcp<br/>search_supplier · get_purchase_order<br/>find_previous_invoices · validate_invoice"| M

    GH["GitHub Actions<br/>tests + image build"] -->|"ghcr.io/fernandacabrera/ap-copilot-mcp"| M

    A -->|"result + email draft<br/>(never sent)"| U
```

## Flow of one invoice

1. The clerk attaches a PDF and writes "Process this invoice."
2. Loco calls the **Extractor** skill. It returns the invoice as JSON and copies values without correcting them.
3. Loco calls **validate_invoice** on the **AP ERP** MCP server. The server checks, in code:
   - supplier exists, is active, and its tax id and currency match
   - the invoice number was not posted before (duplicate check)
   - three-way match: unit price within ±2% of the PO, quantity not above goods received
   - partial deliveries: one PO line can be billed by several invoices, but quantity already invoiced + this invoice must not exceed goods received (`CUMULATIVE_QTY_EXCEEDS_RECEIVED`, tracked in `data/invoiced_lines.csv`)
   - GST rate for the country and arithmetic of the totals
   - approval rule: any exception, or total above 5,000
4. Loco explains the result in plain language. On an exception it offers the **Communication** skill, which drafts the supplier email. Nothing is sent and nothing is approved automatically.

## Why it is built this way

| Decision | Reason |
|---|---|
| The model reads, code decides | Money rules live in deterministic, unit-tested Python. The same invoice always gets the same answer, and the rule can be audited. |
| Custom MCP server instead of a Power Automate flow | One server gives the agent four typed tools. It is reusable from any MCP client and testable outside Copilot Studio (37 tests in CI). |
| Skills instead of connected agents | Connected agents must be published, and a Copilot Studio trial cannot publish. Skills keep each specialist separate inside one agent. |
| API key in a header, stored as a Container Apps secret | Simple auth that Copilot Studio supports for MCP. No secret in the repository. |
| Scale to zero | Keeps the demo inside the Azure free monthly grant. The first call after idle takes about 30 seconds. |
| Everything in a solution with publisher prefix `fcr` | Ready for ALM: export and move Dev → Test with a pipeline. |
