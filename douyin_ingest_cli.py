"""Formal CLI entry for ingesting Douyin comment/DM events into lead_loop."""

from __future__ import annotations

import argparse
import json

from ai_company_agents import ingest_douyin_event, normalize_comment_event, normalize_dm_event


def dump_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingest Douyin events into lead_loop")
    parser.add_argument("--event-type", choices=["comment", "dm"], required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--sender", required=True)
    parser.add_argument("--event-id", required=True)
    parser.add_argument("--item-id", default="")
    parser.add_argument("--open-id", default="")
    parser.add_argument("--created-at", default="")
    parser.add_argument("--dry-run", action="store_true", help="only normalize, do not ingest into lead_loop")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    raw_event = {
        "event_id": args.event_id,
        "content": args.text,
        "nickname": args.sender,
    }
    if args.item_id:
        raw_event["item_id"] = args.item_id
        raw_event["comment_id"] = args.event_id
        raw_event["aweme_id"] = args.item_id
    if args.open_id:
        raw_event["open_id"] = args.open_id
        raw_event["conversation_id"] = args.event_id
    if args.created_at:
        raw_event["created_at"] = args.created_at

    if args.dry_run:
        event = normalize_comment_event(raw_event) if args.event_type == "comment" else normalize_dm_event(raw_event)
        print(dump_json({"accepted": True, "mode": "dry_run", "normalized": event.as_ingest_payload()}))
        return 0

    print(dump_json(ingest_douyin_event(args.event_type, raw_event)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
