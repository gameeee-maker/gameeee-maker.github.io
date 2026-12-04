#!/usr/bin/env python3
"""Read-only Taiwan Lottery Daily539 API field audit; stores diagnostic artifacts."""
import argparse
import datetime as dt
import json
import pathlib
import urllib.error
import urllib.request

API = "https://api.taiwanlottery.com/TLCAPIWeB/Lottery/Daily539Result"
OUT = pathlib.Path("lottery539-reports")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=10)
    args = parser.parse_args()
    if args.year not in (2024, 2025, 2026) or args.month not in range(1, 13):
        parser.error("Year must be 2024-2026 and month 1-12")
    OUT.mkdir(exist_ok=True)
    query = f"period&month={args.year}-{args.month:02d}&pageSize=31"
    url = f"{API}?{query}"
    result = {
        "tested_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "query": {"year": args.year, "month": args.month},
        "upstream_status": None, "json_parsed": False, "returned_draws": None,
        "top_level_keys": [], "content_keys": [], "record_keys": [],
        "prize_field_candidates": [], "error": None,
    }
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    raw = b""
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result["upstream_status"] = response.status
            raw = response.read(2000000)
    except urllib.error.HTTPError as error:
        result["upstream_status"] = error.code
        result["error"] = f"HTTP {error.code}"
        raw = error.read(100000)
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
    if raw:
        try:
            data = json.loads(raw)
            result["json_parsed"] = True
            if isinstance(data, dict):
                result["top_level_keys"] = list(data)
                content = data.get("content")
                if isinstance(content, dict):
                    result["content_keys"] = list(content)
                    rows = content.get("daily539Res")
                    if isinstance(rows, list):
                        result["returned_draws"] = len(rows)
                        if rows and isinstance(rows[0], dict):
                            sample = rows[0]
                            result["record_keys"] = list(sample)
                            result["prize_field_candidates"] = [
                                k for k in sample
                                if any(t in k.lower() for t in
                                  ("prize", "win", "bonus", "award", "sales", "sale", "count", "amount", "reward"))
                                or any(t in k for t in ("獎", "注"))
                            ]
                            (OUT / "sample.json").write_text(
                                json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
            (OUT / "raw.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
        (OUT / "response_preview.txt").write_text(
            raw[:1000].decode("utf-8", "replace"), encoding="utf-8")
    (OUT / "audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["upstream_status"] != 200 or not result["json_parsed"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
