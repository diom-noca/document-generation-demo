# Generate a service quote PDF from a Word template

[Noca Document Generation](https://noca.ai/document-generation/) fills Word and PDF templates with live data and writes finished PDF or Word files. This demo fills a service-quote template from JSON, repeats a line-item table, includes a data-protection clause only for EU customers, and writes a preview PDF. The same job is what [Noca Docs](https://noca.ai/prompt-to-doc/) does from a prompt.

## What the demo does

It turns `demo/templates/service-quote.docx` and `demo/sample-data/harbor-analytics.json` into a quote for a fictional company, Harbor Analytics GmbH. A second sample, `demo/sample-data/northwind-us.json`, uses the same template with the EU clause omitted.

The live app is [the Noca service quote demo](https://app.noca.ai/web/view/2e32b01bb6a1c2708c3f1644b38af87d66fc0c2301de6b82604ad73e2fdc59d42abb658b424ea91393f826700b562b6f041e8b375d4e9d869bff2e66). The scripts in this repo are a local preview of the same merge. They do not call Noca, and the PDF in `demo/output/` is not a file downloaded from that app.

## Flow

```mermaid
flowchart LR
  prompt[Prompt] --> template[Word template]
  json[Quote JSON] --> merge[Merge fields]
  template --> merge
  merge --> pdf[Preview PDF]
  pdf --> sign[Optional e-signature]
  sign --> file[File to Drive or CRM]
```

## Quick start

1. Open the live demo: https://app.noca.ai/web/view/2e32b01bb6a1c2708c3f1644b38af87d66fc0c2301de6b82604ad73e2fdc59d42abb658b424ea91393f826700b562b6f041e8b375d4e9d869bff2e66
2. Or clone this repository and run `python3 scripts/render_quote.py` or `node scripts/render_quote.mjs`.
3. Open `demo/output/harbor-analytics.pdf`.
4. Create a free Noca account and paste the prompt below into Noca Docs: [sign up](https://app.noca.ai/signup?utm_source=github&utm_medium=referral&utm_campaign=document-generation-demo).
5. Optional: copy `.env.example` to `.env`, set your own flow webhook, and run `python3 scripts/trigger_flow.py`.

## The exact prompt

```text
Create a public service quote page. Prefill fictional Harbor Analytics GmbH in Berlin, marked as an EU customer, with three line items. A Generate PDF button fills a Word template and downloads the PDF. Include customer name and address, quote dates, a repeating line-item table, totals, a data-protection clause only for EU customers, and a signature block. No login and no CRM.
```

## How it works

The Word file has scalar markers such as `{{customer_legal_name}}`, one table row inside `{{#each line_items}}` ... `{{/each}}`, and a paragraph inside `{{#if eu_customer}}` ... `{{/if}}`. The render script copies the row once per line, drops the EU paragraph when the flag is false, and computes amount, subtotal, tax, and total from quantity, unit price, and `tax_rate`.

In Noca, rebuild that as a flow: a webhook receives the JSON, a document step fills the instrumented template, and an export step writes the PDF. `demo/flow-spec.json` is a spec for that flow, not an exported flow file. E-signature and filing are optional next steps on [Noca E-Signature](https://noca.ai/e-signature/).

## FAQ

### How do I generate this quote from code?

Run python3 scripts/render_quote.py or node scripts/render_quote.mjs from the repo root. Both read demo/sample-data/harbor-analytics.json, fill demo/templates/service-quote.docx, and write a PDF to demo/output/. No Noca credential is required for that local preview.

### How do I trigger document generation in Noca from code?

Publish a Noca flow whose trigger is a webhook and whose document step fills this template. Put that public webhook URL in NOCA_FLOW_WEBHOOK_URL and run python3 scripts/trigger_flow.py or node scripts/trigger_flow.mjs. The script POSTs the sample JSON. It does not call a Noca MCP URL.

### What merge-field syntax is in the Word template?

Scalar values use {{field_name}}. The block between {{#each line_items}} and {{/each}} repeats once per array item. The block between {{#if eu_customer}} and {{/if}} is kept only when that value is true. Keep each marker inside a single Word run so the editor does not split it across tags.

### How do repeating line items work?

line_items is an array of description, quantity, and unit_price. The template has one table row inside the each-block. The render script copies that row per item and computes amount, subtotal, tax, and total from the lines and tax_rate. It does not trust precomputed totals in the JSON.

### How do I include a clause only for some customers?

Set eu_customer to true or false in the JSON. The data-protection paragraph sits in an if-block and is omitted when the flag is false. demo/sample-data/northwind-us.json is the same template with the clause left out.

### Can I run this from Claude or ChatGPT?

Yes, through the Noca MCP Server, not by pasting a workspace URL into this repo. With document tools enabled, an assistant can instrument a Word template and run a published flow that generates the PDF. Assistant setup is documented on the Noca MCP Server page.

### Why is there no MCP URL in this repo?

A Noca MCP URL is private to one workspace. Committing one would expose that workspace. This repo uses a local renderer for the preview and an optional webhook variable you set in a gitignored .env file.

### Can the PDF be sent for e-signature after it is generated?

Yes. Noca Document Generation can hand the PDF to Noca E-Signature and then file the signed PDF. This demo stops at the generated PDF so the merge is easy to inspect. Sending and filing the signed file is a separate demo.

### Does the local script call Noca?

No. It only shows the merge, with a Word template and JSON in and a PDF out. Noca Docs maps that template to live CRM or ERP data, applies your template logic, and stores the file. Treat the script as a fixture, not as the product API.

### What should I replace before using my own data?

Replace the sample JSON, and keep the field names aligned with the template markers. Do not commit customer data, private webhook URLs, or MCP URLs. The companies, amounts, and addresses in this repo are fictional.

## Related Noca products

- [Document Generation](https://noca.ai/document-generation/)
- [Noca Docs (Prompt to Doc)](https://noca.ai/prompt-to-doc/)
- [E-Signature](https://noca.ai/e-signature/)
- [Generate documents with the Noca MCP Server](https://noca.ai/mcp/document-generation/)
- Solution: [Quote-to-cash automation](https://noca.ai/solutions/quote-to-cash/)
- Customer story: [Rashi Foundation](https://noca.ai/customers/rashi-foundation/)
- Comparison: [Noca vs PandaDoc](https://noca.ai/compare/noca-vs-pandadoc/)

## About Noca

Noca is an AI business automation platform that combines apps, forms, document generation, e-signatures, workflows, AI agents and 60+ enterprise integrations (Salesforce, NetSuite, SAP, Priority, HubSpot, monday.com and more). Teams build with natural-language prompts and run their processes from ChatGPT, Claude and Grok through the Noca MCP Server.
