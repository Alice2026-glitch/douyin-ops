"""CLI for the single-interface multi-agent operating model."""

from __future__ import annotations

import argparse
import json

from ai_company_agents import (
    AICompanyOrchestrator,
    build_growth_center_report,
    normalize_comment_event,
    normalize_dm_event,
)


def dump_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI company multi-agent helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("entrypoints", help="show reusable module entrypoints")
    sub.add_parser("tree", help="show the one-interface agent tree")
    sub.add_parser("sales-playbook", help="show the sales conversion rules and auto-reply boundaries")
    sub.add_parser("operating-rhythm", help="show the fixed daily operating rhythm")
    sub.add_parser("douyin-prep-spec", help="show the Douyin pre-ingestion contract")

    brief = sub.add_parser("brief", help="build the founder-facing brief")
    brief.add_argument("--offline", action="store_true", help="skip live runtime checks")
    publish = sub.add_parser("publish-brief", help="publish the founder brief into Feishu contents table")
    publish.add_argument("--offline", action="store_true", help="publish a non-live brief")

    preview = sub.add_parser("douyin-preview", help="preview how a Douyin event maps into lead ingestion")
    preview.add_argument("--event-type", choices=["comment", "dm"], required=True)
    preview.add_argument("--text", required=True)
    preview.add_argument("--sender", required=True)
    preview.add_argument("--event-id", default="preview_event")

    growth = sub.add_parser("growth-report-template", help="preview the content growth center report template")
    growth.add_argument("--date", default="2026-03-29")
    growth.add_argument("--topic-count", type=int, default=0)
    growth.add_argument("--script-count", type=int, default=0)
    growth.add_argument("--comment-leads", type=int, default=0)
    growth.add_argument("--dm-leads", type=int, default=0)
    growth.add_argument("--notes", default="")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    orchestrator = AICompanyOrchestrator()

    if args.command == "entrypoints":
        print(dump_json(orchestrator.reusable_entrypoints()))
        return 0
    if args.command == "tree":
        print(dump_json(orchestrator.agent_tree()))
        return 0
    if args.command == "sales-playbook":
        print(dump_json(orchestrator.sales_playbook()))
        return 0
    if args.command == "operating-rhythm":
        print(dump_json(orchestrator.operating_rhythm()))
        return 0
    if args.command == "douyin-prep-spec":
        print(dump_json(orchestrator.douyin_prep_spec()))
        return 0
    if args.command == "brief":
        print(dump_json(orchestrator.founder_brief(include_runtime=not args.offline)))
        return 0
    if args.command == "publish-brief":
        print(dump_json(orchestrator.publish_founder_brief(include_runtime=not args.offline)))
        return 0
    if args.command == "douyin-preview":
        raw = {
            "event_id": args.event_id,
            "content": args.text,
            "nickname": args.sender,
        }
        event = normalize_comment_event(raw) if args.event_type == "comment" else normalize_dm_event(raw)
        print(dump_json(event.as_ingest_payload()))
        return 0
    if args.command == "growth-report-template":
        print(
            build_growth_center_report(
                date_label=args.date,
                topic_count=args.topic_count,
                script_count=args.script_count,
                comment_leads=args.comment_leads,
                dm_leads=args.dm_leads,
                notes=args.notes,
            )
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
