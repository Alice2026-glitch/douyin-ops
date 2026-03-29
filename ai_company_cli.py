"""CLI for the single-interface multi-agent operating model."""

from __future__ import annotations

import argparse
import json

from ai_company_agents import AICompanyOrchestrator


def dump_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI company multi-agent helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("entrypoints", help="show reusable module entrypoints")
    sub.add_parser("tree", help="show the one-interface agent tree")
    sub.add_parser("sales-playbook", help="show the sales conversion rules and auto-reply boundaries")

    brief = sub.add_parser("brief", help="build the founder-facing brief")
    brief.add_argument("--offline", action="store_true", help="skip live runtime checks")
    publish = sub.add_parser("publish-brief", help="publish the founder brief into Feishu contents table")
    publish.add_argument("--offline", action="store_true", help="publish a non-live brief")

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
    if args.command == "brief":
        print(dump_json(orchestrator.founder_brief(include_runtime=not args.offline)))
        return 0
    if args.command == "publish-brief":
        print(dump_json(orchestrator.publish_founder_brief(include_runtime=not args.offline)))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
