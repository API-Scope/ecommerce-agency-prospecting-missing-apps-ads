#!/usr/bin/env python3
"""Ecommerce Agency Prospect Scorer: Active Ad Pixels vs. Missing Retention Apps (Klaviyo).

Usage:
    export APIFY_TOKEN="apify_api_..."
    python client.py --platform all --exclude-tech klaviyo --out agency_prospects.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.request
from typing import Any

STANDBY_URL = "https://api.apify.com/v2/acts/api_scope~shopify-woocommerce-stores-leads/run-sync-get-dataset-items"
AD_PIXELS = ("google_ads_tag", "meta_pixel", "tiktok", "google ads", "meta pixel")


def score_store(r: dict[str, Any]) -> int:
    stack_s = json.dumps(r.get("techStack") or []).lower()
    socials_s = json.dumps(r.get("socials") or {}).lower()
    score = 0
    if r.get("primaryEmail"):
        score += 30
    if any(p in stack_s for p in AD_PIXELS) or r.get("runsGoogleAds"):
        score += 40
    if "instagram" in socials_s:
        score += 15
    if "klaviyo" not in stack_s:
        score += 15
    return score


def main() -> None:
    ap = argparse.ArgumentParser(description="Score active ecommerce stores spending on ads without retention apps.")
    ap.add_argument("--platform", default="all", choices=["all", "shopify", "woocommerce"])
    ap.add_argument("--countries", default="")
    ap.add_argument("--exclude-tech", default="klaviyo")
    ap.add_argument("--require-tech", default="meta_pixel")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set APIFY_TOKEN first (free trial: https://apify.com/api_scope/shopify-woocommerce-stores-leads)")

    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    payload = {
        "platform": args.platform,
        "countries": split(args.countries),
        "required_tech": split(args.require_tech),
        "exclude_tech": split(args.exclude_tech),
        "only_with_email": True,
        "limit": args.limit,
    }
    req = urllib.request.Request(
        STANDBY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data if isinstance(data, list) else (data.get("items") or [])

    scored = sorted(((score_store(r), r) for r in items), key=lambda pair: -pair[0])
    if args.out:
        cols = ["score", "domain", "platformType", "countryCode", "primaryEmail", "mxProvider", "techStack"]
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for sc, r in scored:
                w.writerow({
                    "score": sc,
                    "domain": r.get("domain", ""),
                    "platformType": r.get("platformType", ""),
                    "countryCode": r.get("countryCode", ""),
                    "primaryEmail": r.get("primaryEmail", ""),
                    "mxProvider": r.get("mxProvider", ""),
                    "techStack": ", ".join(r.get("techStack") or []) if isinstance(r.get("techStack"), list) else str(r.get("techStack") or ""),
                })
        print(f"Exported {len(scored)} scored agency targets -> {args.out}")
    else:
        for sc, r in scored[:25]:
            print(f"[{sc:3d}] {r.get('domain','?'):<30} {r.get('platformType','?'):<12} {r.get('primaryEmail','')}")


if __name__ == "__main__":
    main()
