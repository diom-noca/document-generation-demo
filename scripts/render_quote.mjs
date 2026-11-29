#!/usr/bin/env node
/**
 * Fill the service-quote Word template and write a preview PDF.
 * The PDF is rendered here from the merged fields. It is not downloaded from Noca.
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { deflateRawSync, inflateRawSync } from "node:zlib";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const templatePath = join(root, "demo/templates/service-quote.docx");
const outputDir = join(root, "demo/output");
const EACH_OPEN = "{{#each line_items}}";
const EACH_CLOSE = "{{/each}}";

function money(value) {
  const [whole, frac] = value.toFixed(2).split(".");
  return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",")}.${frac}`;
}

function xmlEscape(value) {
  return value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function pdfEscape(value) {
  return value.replaceAll("\\", "\\\\").replaceAll("(", "\\(").replaceAll(")", "\\)");
}

function loadPayload(path) {
  const data = JSON.parse(readFileSync(path, "utf8"));
  let subtotal = 0;
  const items = data.line_items.map((raw) => {
    const quantity = Number(raw.quantity);
    const unitPrice = Number(raw.unit_price);
    const amount = quantity * unitPrice;
    subtotal += amount;
    return {
      description: String(raw.description),
      quantity: String(Number.isInteger(quantity) ? quantity : quantity),
      unit_price: money(unitPrice),
      amount: money(amount),
    };
  });
  const taxRate = Number(data.tax_rate || 0);
  const tax = subtotal * taxRate;
  return {
    quote_number: String(data.quote_number),
    issue_date: String(data.issue_date),
    valid_until: String(data.valid_until),
    customer_legal_name: String(data.customer_legal_name),
    customer_address_line1: String(data.customer_address_line1),
    customer_address_line2: String(data.customer_address_line2),
    customer_country: String(data.customer_country),
    eu_customer: Boolean(data.eu_customer),
    opportunity_name: String(data.opportunity_name),
    prepared_by: String(data.prepared_by),
    currency: String(data.currency),
    tax_label: String(data.tax_label),
    subtotal: money(subtotal),
    tax: money(tax),
    total: money(subtotal + tax),
    line_items: items,
  };
}

function readDocumentXml(docx) {
  const buffer = readFileSync(docx);
  let offset = 0;
  const decoder = new TextDecoder();
  while (offset + 30 < buffer.length) {
    if (buffer.readUInt32LE(offset) !== 0x04034b50) break;
    const method = buffer.readUInt16LE(offset + 8);
    const compressedSize = buffer.readUInt32LE(offset + 18);
    const nameLength = buffer.readUInt16LE(offset + 26);
    const extraLength = buffer.readUInt16LE(offset + 28);
    const name = buffer.subarray(offset + 30, offset + 30 + nameLength).toString();
    const dataStart = offset + 30 + nameLength + extraLength;
    const compressed = buffer.subarray(dataStart, dataStart + compressedSize);
    if (name === "word/document.xml") {
      if (method === 0) return decoder.decode(compressed);
      if (method === 8) return decoder.decode(inflate(compressed));
      throw new Error(`Unsupported zip method ${method}`);
    }
    offset = dataStart + compressedSize;
  }
  throw new Error("word/document.xml not found in template");
}

function inflate(compressed) {
  return inflateRawSync(compressed);
}

function crc32(buffer) {
  let crc = ~0;
  for (const byte of buffer) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
  }
  return ~crc >>> 0;
}

function writeDocx(path, documentXml) {
  const files = [
    ["[Content_Types].xml", readStored("[Content_Types].xml")],
    ["_rels/.rels", readStored("_rels/.rels")],
    ["word/_rels/document.xml.rels", readStored("word/_rels/document.xml.rels")],
    ["word/styles.xml", readStored("word/styles.xml")],
    ["word/document.xml", Buffer.from(documentXml)],
  ];
  const parts = [];
  const central = [];
  let offset = 0;
  for (const [name, payload] of files) {
    const nameBytes = Buffer.from(name);
    const compressed = deflateRawSync(payload);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(8, 8);
    local.writeUInt16LE(0, 10);
    local.writeUInt32LE(crc32(payload), 14);
    local.writeUInt32LE(compressed.length, 18);
    local.writeUInt32LE(payload.length, 22);
    local.writeUInt16LE(nameBytes.length, 26);
    const chunk = Buffer.concat([local, nameBytes, compressed]);
    parts.push(chunk);
    const header = Buffer.alloc(46);
    header.writeUInt32LE(0x02014b50, 0);
    header.writeUInt16LE(20, 4);
    header.writeUInt16LE(20, 6);
    header.writeUInt16LE(8, 10);
    header.writeUInt32LE(crc32(payload), 16);
    header.writeUInt32LE(compressed.length, 20);
    header.writeUInt32LE(payload.length, 24);
    header.writeUInt16LE(nameBytes.length, 28);
    header.writeUInt32LE(offset, 42);
    central.push(Buffer.concat([header, nameBytes]));
    offset += chunk.length;
  }
  const centralDir = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(files.length, 8);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(centralDir.length, 12);
  end.writeUInt32LE(offset, 16);
  writeFileSync(path, Buffer.concat([...parts, centralDir, end]));
}

function readStored(name) {
  const buffer = readFileSync(templatePath);
  let offset = 0;
  while (offset + 30 < buffer.length) {
    if (buffer.readUInt32LE(offset) !== 0x04034b50) break;
    const method = buffer.readUInt16LE(offset + 8);
    const compressedSize = buffer.readUInt32LE(offset + 18);
    const nameLength = buffer.readUInt16LE(offset + 26);
    const extraLength = buffer.readUInt16LE(offset + 28);
    const entryName = buffer.subarray(offset + 30, offset + 30 + nameLength).toString();
    const dataStart = offset + 30 + nameLength + extraLength;
    if (entryName === name) {
      const compressed = buffer.subarray(dataStart, dataStart + compressedSize);
      if (method === 0) return compressed;
      return inflate(compressed);
    }
    offset = dataStart + compressedSize;
  }
  throw new Error(`${name} not found in template`);
}

function fillTemplate(data) {
  let xml = readDocumentXml(templatePath);
  const start = xml.indexOf(EACH_OPEN);
  const end = xml.indexOf(EACH_CLOSE);
  if (start < 0 || end < start) throw new Error("Template is missing the line_items each-block.");
  const openRowStart = xml.lastIndexOf("<w:tr>", start);
  const openRowEnd = xml.indexOf("</w:tr>", start) + "</w:tr>".length;
  const closeRowStart = xml.lastIndexOf("<w:tr>", end);
  const closeRowEnd = xml.indexOf("</w:tr>", end) + "</w:tr>".length;
  const templateRow = xml.slice(openRowEnd, closeRowStart);
  const rendered = data.line_items.map((item) => {
    let row = templateRow;
    for (const [key, value] of Object.entries(item)) {
      row = row.replaceAll(`{{${key}}}`, xmlEscape(value));
    }
    return row;
  }).join("");
  xml = xml.slice(0, openRowStart) + rendered + xml.slice(closeRowEnd);
  xml = xml.replace(/\{\{#if ([a-z0-9_]+)\}\}([\s\S]*?)\{\{\/if\}\}/g, (_match, key, inner) => (
    data[key] ? inner : ""
  ));
  xml = xml.replace(/\{\{([a-z0-9_]+)\}\}/g, (_match, key) => {
    const value = data[key];
    if (value == null || typeof value === "object") return "";
    return xmlEscape(String(value));
  });
  return xml;
}

function pdfBytes(data) {
  const commands = [
    "0.102 0.227 0.361 rg",
    "0 760 595 82 re f",
    "1 1 1 rg",
    "BT /F2 11 Tf 40 808 Td (NORTHWIND LABS) Tj ET",
    "BT /F2 22 Tf 40 778 Td (Service quote) Tj ET",
    `BT /F1 11 Tf 360 800 Td (${pdfEscape(data.quote_number)}) Tj ET`,
    `BT /F1 10 Tf 360 784 Td (${pdfEscape("Issued " + data.issue_date)}) Tj ET`,
    "0 0 0 rg",
    "BT /F2 11 Tf 40 724 Td (Prepared for) Tj ET",
    `BT /F2 13 Tf 40 704 Td (${pdfEscape(data.customer_legal_name)}) Tj ET`,
    `BT /F1 11 Tf 40 686 Td (${pdfEscape(data.customer_address_line1)}) Tj ET`,
    `BT /F1 11 Tf 40 670 Td (${pdfEscape(data.customer_address_line2)}) Tj ET`,
    `BT /F1 11 Tf 40 654 Td (${pdfEscape(data.customer_country)}) Tj ET`,
    `BT /F1 11 Tf 40 628 Td (${pdfEscape("Opportunity: " + data.opportunity_name)}) Tj ET`,
    `BT /F1 11 Tf 40 612 Td (${pdfEscape("Prepared by: " + data.prepared_by)}) Tj ET`,
    `BT /F1 11 Tf 40 596 Td (${pdfEscape("Valid until " + data.valid_until)}) Tj ET`,
    "0.102 0.227 0.361 rg",
    "40 560 515 22 re f",
    "1 1 1 rg",
    "BT /F2 10 Tf 48 567 Td (Description) Tj ET",
    "BT /F2 10 Tf 300 567 Td (Qty) Tj ET",
    "BT /F2 10 Tf 360 567 Td (Unit price) Tj ET",
    "BT /F2 10 Tf 470 567 Td (Amount) Tj ET",
  ];
  let y = 538;
  data.line_items.forEach((item, index) => {
    if (index % 2 === 0) {
      commands.push("0.95 0.96 0.97 rg");
      commands.push(`40 ${y - 6} 515 20 re f`);
    }
    commands.push("0 0 0 rg");
    commands.push(`BT /F1 10 Tf 48 ${y} Td (${pdfEscape(item.description)}) Tj ET`);
    commands.push(`BT /F1 10 Tf 300 ${y} Td (${pdfEscape(item.quantity)}) Tj ET`);
    commands.push(`BT /F1 10 Tf 360 ${y} Td (${pdfEscape(data.currency + " " + item.unit_price)}) Tj ET`);
    commands.push(`BT /F1 10 Tf 470 ${y} Td (${pdfEscape(data.currency + " " + item.amount)}) Tj ET`);
    y -= 20;
  });
  y -= 16;
  commands.push(`BT /F1 11 Tf 340 ${y} Td (${pdfEscape("Subtotal " + data.currency + " " + data.subtotal)}) Tj ET`);
  commands.push(`BT /F1 11 Tf 340 ${y - 16} Td (${pdfEscape(data.tax_label + " " + data.currency + " " + data.tax)}) Tj ET`);
  commands.push(`BT /F2 12 Tf 340 ${y - 34} Td (${pdfEscape("Total " + data.currency + " " + data.total)}) Tj ET`);
  y -= 64;
  if (data.eu_customer) {
    const clause = [
      "Data protection. The customer is established in the European Union.",
      "The supplier processes personal data under the agreed data-processing terms",
      "and does not transfer personal data outside the European Union without a",
      "lawful transfer mechanism.",
    ];
    for (const line of clause) {
      commands.push(`BT /F1 10 Tf 40 ${y} Td (${pdfEscape(line)}) Tj ET`);
      y -= 14;
    }
    y -= 10;
  }
  commands.push(`BT /F1 11 Tf 40 ${y} Td (Customer signature ______________________________) Tj ET`);
  commands.push(`BT /F1 11 Tf 40 ${y - 20} Td (Name and date ______________________________) Tj ET`);
  commands.push("0.4 0.4 0.4 rg");
  commands.push("BT /F1 8 Tf 40 36 Td (Sample preview rendered by this repo from the merged fields. Fictional data. Not a file downloaded from Noca.) Tj ET");
  const stream = Buffer.from(commands.join("\n"));
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
    `<< /Length ${stream.length} >>\nstream\n${stream.toString()}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
  ];
  let out = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((payload, index) => {
    offsets.push(out.length);
    out += `${index + 1} 0 obj\n${payload}\nendobj\n`;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n`;
  out += "0000000000 65535 f \n";
  for (const offset of offsets.slice(1)) out += `${String(offset).padStart(10, "0")} 00000 n \n`;
  out += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out);
}

function render(samplePath) {
  const data = loadPayload(samplePath);
  const stem = samplePath.split("/").pop().replace(/\.json$/, "");
  mkdirSync(outputDir, { recursive: true });
  writeDocx(join(outputDir, `${stem}.docx`), fillTemplate(data));
  const pdf = pdfBytes(data);
  writeFileSync(join(outputDir, `${stem}.pdf`), pdf);
  if (stem === "harbor-analytics") {
    const pages = join(root, "docs/samples");
    mkdirSync(pages, { recursive: true });
    writeFileSync(join(pages, `${stem}.pdf`), pdf);
  }
  console.log(`wrote demo/output/${stem}.docx`);
  console.log(`wrote demo/output/${stem}.pdf`);
}

if (!existsSync(templatePath)) {
  console.error("Missing demo/templates/service-quote.docx. Run python3 scripts/render_quote.py --write-template");
  process.exit(1);
}

const args = process.argv.slice(2).filter((arg) => !arg.startsWith("--"));
const samples = args.length
  ? args.map((arg) => (arg.startsWith("/") ? arg : join(root, arg)))
  : [
      join(root, "demo/sample-data/harbor-analytics.json"),
      join(root, "demo/sample-data/northwind-us.json"),
    ];
for (const sample of samples) render(sample);
