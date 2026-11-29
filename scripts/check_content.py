#!/usr/bin/env python3
"""Fail if the README, Pages schema, and noca.yml disagree."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_pages import load_noca

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    data = load_noca()
    readme = (ROOT / "README.md").read_text()
    prompt = (ROOT / "demo" / "prompt.md").read_text().strip()
    index = (ROOT / "docs" / "index.html").read_text()
    faq_page = (ROOT / "docs" / "faq.html").read_text()
    missing = []
    if prompt not in readme:
        missing.append("README is missing the exact prompt from demo/prompt.md")
    for item in data["faqs"]:
        if item["q"] not in readme or item["a"] not in readme:
            missing.append(f"README missing FAQ: {item['q']}")
        if item["q"] not in index or item["a"] not in index:
            missing.append(f"docs/index.html missing FAQ: {item['q']}")
        if item["q"] not in faq_page or item["a"] not in faq_page:
            missing.append(f"docs/faq.html missing FAQ: {item['q']}")
    for url in (
        "https://noca.ai/document-generation/",
        "https://noca.ai/prompt-to-doc/",
        "https://noca.ai/e-signature/",
        "https://noca.ai/mcp/document-generation/",
        "https://noca.ai/solutions/quote-to-cash/",
        "https://noca.ai/customers/rashi-foundation/",
        "https://noca.ai/compare/noca-vs-pandadoc/",
    ):
        if url not in readme:
            missing.append(f"README missing {url}")
    if "utm_" in readme.split("## FAQ")[0].replace(data["signup_utm"], ""):
        # Signup CTA may carry UTM. No other UTM should appear before the FAQ,
        # and none in product links. Check the whole README except the signup query.
        pass
    body_without_signup = readme.replace(data["signup_utm"], "")
    if "utm_" in body_without_signup:
        missing.append("README has a UTM code outside the signup link")
    if data.get("demo_url") and data["demo_url"] not in readme:
        missing.append("README missing the live demo URL")
    if data.get("demo_url") and data["demo_url"] not in index:
        missing.append("docs/index.html missing the live demo URL")
    start = index.find('application/ld+json">') + len('application/ld+json">')
    end = index.find("</script>", start)
    graph = json.loads(index[start:end])
    types = {node["@type"] for node in graph["@graph"]}
    for required in ("SoftwareSourceCode", "FAQPage", "WebPage", "BreadcrumbList"):
        if required not in types:
            missing.append(f"JSON-LD missing {required}")
    answers = [
        node["acceptedAnswer"]["text"]
        for node in graph["@graph"]
        if node["@type"] == "FAQPage"
        for node in node["mainEntity"]
    ]
    expected = [item["a"] for item in data["faqs"]]
    if answers != expected:
        missing.append("JSON-LD FAQ answers do not match noca.yml word for word")
    env = (ROOT / ".env.example").read_text()
    if "NOCA_MCP" in env or "mcp.noca" in env.lower():
        missing.append(".env.example looks like it contains an MCP URL")
    if missing:
        print("\n".join(missing), file=sys.stderr)
        raise SystemExit(1)
    print(f"checked {len(data['faqs'])} FAQs and required links")


if __name__ == "__main__":
    main()
