"""Formal CLI entry for ingesting Xiaohongshu comment/DM events into lead_loop."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict

from ai_company_agents import (
    ingest_xiaohongshu_event,
    normalize_xiaohongshu_comment_event,
    normalize_xiaohongshu_dm_event,
)
from ai_company_agents.douyin_prep import load_json_file, load_json_payload, unwrap_webhook_payload


def dump_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingest Xiaohongshu events into lead_loop")
    parser.add_argument("--event-type", choices=["comment", "dm"], required=True)

    source = parser.add_argument_group("payload source")
    source.add_argument("--json-file", help="read the raw Xiaohongshu event from a UTF-8 JSON file")
    source.add_argument("--payload-json", help="read the raw Xiaohongshu event from an inline JSON object")
    source.add_argument("--stdin-json", action="store_true", help="read the raw Xiaohongshu event from stdin")

    direct = parser.add_argument_group("direct fields")
    direct.add_argument("--text")
    direct.add_argument("--sender")
    direct.add_argument("--event-id")
    direct.add_argument("--note-id", default="")
    direct.add_argument("--user-id", default="")
    direct.add_argument("--created-at", default="")

    parser.add_argument("--webhook-envelope", action="store_true", help="unwrap common webhook envelopes like event/data/payload")
    parser.add_argument("--dry-run", action="store_true", help="only normalize, do not ingest into lead_loop")
    return parser


def build_raw_event_from_args(args: argparse.Namespace) -> Dict[str, Any]:
    if not (args.text and args.sender and args.event_id):
        raise ValueError("direct mode requires --text, --sender and --event-id")

    raw_event: Dict[str, Any] = {
        "event_id": args.event_id,
        "content": args.text,
        "nickname": args.sender,
    }
    if args.note_id:
        raw_event["note_id"] = args.note_id
        raw_event["comment_id"] = args.event_id
    if args.user_id:
        raw_event["user_id"] = args.user_id
        raw_event["conversation_id"] = args.event_id
    if args.created_at:
        raw_event["created_at"] = args.created_at
    return raw_event


def resolve_raw_event(args: argparse.Namespace) -> Dict[str, Any]:
    if args.json_file:
        payload = load_json_file(args.json_file)
    elif args.payload_json:
        payload = load_json_payload(args.payload_json)
    elif args.stdin_json:
        payload = load_json_payload(sys.stdin.read())
    else:
        payload = build_raw_event_from_args(args)

    return unwrap_webhook_payload(payload) if args.webhook_envelope else payload


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        raw_event = resolve_raw_event(args)
    except Exception as exc:  # pragma: no cover
        parser.error(str(exc))
        return 2

    if args.dry_run:
        event = normalize_xiaohongshu_comment_event(raw_event) if args.event_type == "comment" else normalize_xiaohongshu_dm_event(raw_event)
        print(dump_json({"accepted": True, "mode": "dry_run", "normalized": event.as_ingest_payload()}))
        return 0

    print(dump_json(ingest_xiaohongshu_event(args.event_type, raw_event)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
