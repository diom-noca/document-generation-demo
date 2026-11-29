#!/usr/bin/env python3
"""POST the sample quote JSON to a Noca flow webhook you control."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "demo" / "sample-data" / "harbor-analytics.json"


def load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def main() -> None:
    load_dotenv()
    url = os.environ.get("NOCA_FLOW_WEBHOOK_URL", "").strip()
    if not url:
        print("Set NOCA_FLOW_WEBHOOK_URL in .env. See .env.example.", file=sys.stderr)
        print("Do not commit a workspace MCP URL.", file=sys.stderr)
        raise SystemExit(1)
    if not url.startswith("https://"):
        print("NOCA_FLOW_WEBHOOK_URL must be an https URL.", file=sys.stderr)
        raise SystemExit(1)
    payload = SAMPLE.read_bytes()
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode()
            print(f"HTTP {response.status}")
            if body:
                print(body[:2000])
    except urllib.error.HTTPError as error:
        print(error.read().decode()[:2000], file=sys.stderr)
        raise SystemExit(error.code)


if __name__ == "__main__":
    main()
