#!/usr/bin/env python3
"""Query the official AMAC private fund public disclosure API."""

from __future__ import annotations

import argparse
import csv
import json
import re
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

API_URL = "https://gs.amac.org.cn/amac-infodisc/api/pof/fund"
PAGE_URL = "https://gs.amac.org.cn/amac-infodisc/res/pof/fund/index.html"
FUND_BASE_URL = "https://gs.amac.org.cn/amac-infodisc/res/pof/fund/"

OUTPUT_FIELDS = [
    "manager_name",
    "fund_name",
    "fund_no",
    "record_date",
    "establish_date",
    "manager_type",
    "working_state",
    "mandator_name",
    "source_url",
    "manager_url",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pull private fund filing results from the official AMAC API.",
    )
    parser.add_argument("--keyword", help="Fuzzy keyword over fund, manager, or mandator name.")
    parser.add_argument("--keyword-code", help="Fund code or registration code search field.")
    parser.add_argument("--record-from", help="Put-on-record date start in YYYY-MM-DD.")
    parser.add_argument("--record-to", help="Put-on-record date end in YYYY-MM-DD.")
    parser.add_argument("--establish-from", help="Establish date start in YYYY-MM-DD.")
    parser.add_argument("--establish-to", help="Establish date end in YYYY-MM-DD.")
    parser.add_argument("--put-on-record-phase", help="Raw API code for filing phase.")
    parser.add_argument("--manager-type", help="Raw API code for manager type.")
    parser.add_argument("--working-state", help="Raw API code for working state.")
    parser.add_argument("--fund-type", help="Raw API code for fund type.")
    parser.add_argument("--province", help="Raw API code for province.")
    parser.add_argument("--city", help="Raw API code for city.")
    parser.add_argument("--district", help="Raw API code for district.")
    parser.add_argument(
        "--payload-json",
        help="Extra JSON object merged into the request payload after the named flags.",
    )
    parser.add_argument(
        "--manager-regex",
        help="Python regex applied locally to normalized manager_name.",
    )
    parser.add_argument(
        "--fund-regex",
        help="Python regex applied locally to normalized fund_name.",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=100,
        help="Items per page. The API accepts values larger than the UI default.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        help="Optional hard stop for debugging.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Request timeout in seconds.",
    )
    parser.add_argument(
        "--format",
        choices=("csv", "json", "jsonl", "tsv"),
        default="tsv",
        help="Output format.",
    )
    parser.add_argument("--output", help="Write results to this path instead of stdout.")
    parser.add_argument(
        "--print-total",
        action="store_true",
        help="Print result counts to stderr after export.",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Skip TLS certificate verification if the local environment injects a custom certificate chain.",
    )
    return parser.parse_args()


def validate_date(value: str) -> str:
    datetime.strptime(value, "%Y-%m-%d")
    return value


def build_payload(args: argparse.Namespace) -> dict[str, Any]:
    payload: dict[str, Any] = {}

    direct_fields = {
        "keyword": args.keyword,
        "keywordCode": args.keyword_code,
        "putOnRecordPhase": args.put_on_record_phase,
        "managerType": args.manager_type,
        "workingState": args.working_state,
        "fundType": args.fund_type,
        "province": args.province,
        "city": args.city,
        "district": args.district,
    }
    for key, value in direct_fields.items():
        if value:
            payload[key] = value

    if args.establish_from or args.establish_to:
        payload["establishDateQuery"] = {
            "from": validate_date(args.establish_from) if args.establish_from else "1900-01-01",
            "to": validate_date(args.establish_to) if args.establish_to else "9999-01-01",
        }

    if args.record_from or args.record_to:
        payload["putOnRecordDate"] = {
            "from": validate_date(args.record_from) if args.record_from else "1900-01-01",
            "to": validate_date(args.record_to) if args.record_to else "9999-01-01",
        }

    if args.payload_json:
        extra_payload = json.loads(args.payload_json)
        if not isinstance(extra_payload, dict):
            raise ValueError("--payload-json must be a JSON object.")
        payload.update(extra_payload)

    return payload


def fetch_page(
    payload: dict[str, Any],
    page: int,
    page_size: int,
    timeout: int,
    insecure: bool,
) -> dict[str, Any]:
    url = f"{API_URL}?page={page}&size={page_size}"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Referer": PAGE_URL,
        },
        method="POST",
    )
    context = ssl._create_unverified_context() if insecure else None
    with urlopen(request, timeout=timeout, context=context) as response:
        return json.load(response)


def to_date_string(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    return str(value)


def normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "manager_name": record.get("managerName", "") or "",
        "fund_name": record.get("fundName", "") or "",
        "fund_no": record.get("fundNo", "") or "",
        "record_date": to_date_string(record.get("putOnRecordDate")),
        "establish_date": to_date_string(record.get("establishDate")),
        "manager_type": record.get("managerType", "") or "",
        "working_state": record.get("workingState", "") or "",
        "mandator_name": record.get("mandatorName", "") or "",
        "source_url": urljoin(FUND_BASE_URL, record.get("url", "") or ""),
        "manager_url": urljoin(FUND_BASE_URL, record.get("managerUrl", "") or ""),
    }


def passes_regex_filters(
    row: dict[str, Any],
    manager_pattern: re.Pattern[str] | None,
    fund_pattern: re.Pattern[str] | None,
) -> bool:
    if manager_pattern and not manager_pattern.search(row["manager_name"]):
        return False
    if fund_pattern and not fund_pattern.search(row["fund_name"]):
        return False
    return True


def dedupe_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique_rows: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for row in rows:
        key = tuple(str(row[field]) for field in OUTPUT_FIELDS)
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(row)
    return unique_rows


def sort_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def sort_key(row: dict[str, Any]) -> tuple[Any, ...]:
        date_key = row["record_date"] or "0000-00-00"
        return (-int(date_key.replace("-", "")), row["manager_name"], row["fund_name"])

    return sorted(rows, key=sort_key)


def fetch_all_rows(args: argparse.Namespace, payload: dict[str, Any]) -> list[dict[str, Any]]:
    manager_pattern = re.compile(args.manager_regex) if args.manager_regex else None
    fund_pattern = re.compile(args.fund_regex) if args.fund_regex else None

    page = 0
    rows: list[dict[str, Any]] = []

    while True:
        if args.max_pages is not None and page >= args.max_pages:
            break
        data = fetch_page(
            payload=payload,
            page=page,
            page_size=args.page_size,
            timeout=args.timeout,
            insecure=args.insecure,
        )
        page_records = data.get("content") or []
        for record in page_records:
            row = normalize_record(record)
            if passes_regex_filters(row, manager_pattern, fund_pattern):
                rows.append(row)

        total_pages = data.get("totalPages", 0)
        page += 1
        if page >= total_pages:
            break

    return sort_rows(dedupe_rows(rows))


def write_rows(rows: list[dict[str, Any]], fmt: str, output_path: str | None) -> None:
    destination = None
    try:
        if output_path:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            destination = output_file.open("w", encoding="utf-8", newline="")
        else:
            destination = sys.stdout

        if fmt == "json":
            json.dump(rows, destination, ensure_ascii=False, indent=2)
            destination.write("\n")
            return

        if fmt == "jsonl":
            for row in rows:
                destination.write(json.dumps(row, ensure_ascii=False) + "\n")
            return

        delimiter = "," if fmt == "csv" else "\t"
        writer = csv.DictWriter(destination, fieldnames=OUTPUT_FIELDS, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if output_path and destination is not None:
            destination.close()


def main() -> int:
    args = parse_args()
    try:
        payload = build_payload(args)
        rows = fetch_all_rows(args, payload)
        write_rows(rows, fmt=args.format, output_path=args.output)
        if args.print_total:
            print(f"rows={len(rows)}", file=sys.stderr)
        return 0
    except HTTPError as exc:
        print(f"HTTP error: {exc.code} {exc.reason}", file=sys.stderr)
        return 1
    except URLError as exc:
        hint = ""
        if "CERTIFICATE_VERIFY_FAILED" in str(exc.reason):
            hint = " Retry with --insecure if your local environment injects a custom certificate chain."
        print(f"Network error: {exc.reason}.{hint}".rstrip(), file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
