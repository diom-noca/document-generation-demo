#!/usr/bin/env node
/** POST the sample quote JSON to a Noca flow webhook you control. */
import { readFileSync, existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function loadDotenv() {
  const path = join(root, ".env");
  if (!existsSync(path)) return;
  for (const line of readFileSync(path, "utf8").split("\n")) {
    const stripped = line.trim();
    if (!stripped || stripped.startsWith("#") || !stripped.includes("=")) continue;
    const index = stripped.indexOf("=");
    const key = stripped.slice(0, index).trim();
    const value = stripped.slice(index + 1).trim().replace(/^["']|["']$/g, "");
    if (!process.env[key]) process.env[key] = value;
  }
}

loadDotenv();
const url = (process.env.NOCA_FLOW_WEBHOOK_URL || "").trim();
if (!url) {
  console.error("Set NOCA_FLOW_WEBHOOK_URL in .env. See .env.example.");
  console.error("Do not commit a workspace MCP URL.");
  process.exit(1);
}
if (!url.startsWith("https://")) {
  console.error("NOCA_FLOW_WEBHOOK_URL must be an https URL.");
  process.exit(1);
}

const payload = readFileSync(join(root, "demo/sample-data/harbor-analytics.json"));
const response = await fetch(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: payload,
});
const text = await response.text();
console.log(`HTTP ${response.status}`);
if (text) console.log(text.slice(0, 2000));
if (!response.ok) process.exit(1);
