"""CLI helpers for the lead follow-up loop."""

from __future__ import annotations

import argparse

from lead_loop.schemas import TABLE_SCHEMAS
from lead_loop.feishu_client import FeishuOpenAPIError
from lead_loop.service import LeadLoopService, dump_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lead follow-up loop tools")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("schemas", help="print the 6 table schemas")

    ingest = sub.add_parser("ingest-message", help="ingest one candidate message")
    ingest.add_argument("--text", required=True)
    ingest.add_argument("--source", default="私聊")
    ingest.add_argument("--sender", default="未知客户")

    sub.add_parser("scan", help="run overdue scan")
    sub.add_parser("daily-report", help="generate the daily report summary")
    latest = sub.add_parser("latest", help="show the latest lead/task record for verification")
    latest.add_argument("--target", choices=["lead", "task", "both"], default="both")
    owner = sub.add_parser("validate-owner", help="validate one owner mapping against Feishu bitable")
    owner.add_argument("--key", default="default")
    owner.add_argument("--id")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "schemas":
            print(dump_json(TABLE_SCHEMAS))
            return 0

        service = LeadLoopService()

        if args.command == "ingest-message":
            print(dump_json(service.ingest_message(args.text, source_channel=args.source, sender_name=args.sender)))
            return 0
        if args.command == "scan":
            print(dump_json(service.scan_overdue()))
            return 0
        if args.command == "daily-report":
            print(dump_json(service.daily_report()))
            return 0
        if args.command == "latest":
            print(dump_json(service.latest_records(target=args.target)))
            return 0
        if args.command == "validate-owner":
            print(dump_json(service.validate_owner_mapping(owner_key=args.key, owner_id=args.id)))
            return 0
        return 1
    except (FeishuOpenAPIError, RuntimeError) as exc:
        print(dump_json({"accepted": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
