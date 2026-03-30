"""Minimal Feishu/OpenClaw request entrypoint for routed task creation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from ai_company_agents import classify_request, preview_route
from task_state_store import create_task, update_task


IDENTITY_PROFILES: dict[str, dict[str, str]] = {
    "production": {
        "name": "边氏AI-生产中枢",
        "responsibility": "统筹销售、内容、交付与任务推进，做经营助理和生产调度中枢",
    },
    "video": {
        "name": "边氏AI-内容增长中心",
        "responsibility": "选题、脚本、发布计划、内容复盘，以及文档/附件内容处理支持",
    },
    "research": {
        "name": "边氏AI-交易研究中心",
        "responsibility": "负责研究、复盘、行情跟踪与交易分析支持",
    },
    "testing": {
        "name": "边氏AI-测试中枢",
        "responsibility": "负责验收、回归、问题复现与上线前测试支持",
    },
}


def _is_identity_query(text: str) -> bool:
    normalized = re.sub(r"\s+", "", text)
    name_signals = ("你的名称", "你的名字", "你叫什么", "名称是什么", "名字是什么")
    duty_signals = ("你负责什么", "负责什么", "职责是什么")
    return any(signal in normalized for signal in name_signals) and any(signal in normalized for signal in duty_signals)


def _build_identity_reply(channel_account: str) -> dict[str, Any] | None:
    profile = IDENTITY_PROFILES.get(channel_account)
    if not profile:
        return None
    return {
        "custom_markdown": f"我的名称：{profile['name']}\n我负责：{profile['responsibility']}",
        "task_goal": "identity_intro",
        "status": "direct_reply",
        "summary": f"direct identity reply for {channel_account}",
        "approval_needed": False,
        "next_action": "none",
        "artifacts": [],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a routed task from a Feishu/OpenClaw request payload")
    parser.add_argument("--text", help="Raw request text")
    parser.add_argument("--source", default="feishu_dm")
    parser.add_argument("--requester", default="founder")
    parser.add_argument("--channel-account", default="production")
    parser.add_argument("--payload-json", help="Inline JSON payload with text/source/requester/channel_account")
    parser.add_argument("--stdin-json", action="store_true", help="Read the payload JSON from stdin")
    return parser.parse_args()


def load_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.payload_json:
        return json.loads(args.payload_json)
    if args.stdin_json:
        import sys

        return json.load(sys.stdin)
    return {
        "text": args.text,
        "source": args.source,
        "requester": args.requester,
        "channel_account": args.channel_account,
    }


def build_task_result(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text") or "").strip()
    if not text:
        raise ValueError("Request text is required.")

    source = str(payload.get("source") or "feishu_dm")
    requester = str(payload.get("requester") or "founder")
    channel_account = str(payload.get("channel_account") or "production")
    if _is_identity_query(text):
        identity_reply = _build_identity_reply(channel_account)
        if identity_reply:
            return {
                "ok": True,
                "route": {
                    "domain": "identity_guardrail",
                    "executor": "main",
                    "delegate_chain": ["main"],
                    "approval_policy": "auto",
                    "reason": f"matched identity intro guardrail for {channel_account}",
                },
                "feishu_reply_preview": identity_reply,
            }

    decision = classify_request(text)
    task = create_task(
        goal=text,
        source=source,
        requester=requester,
        channel_account=channel_account,
        domain=decision.domain,
        executor="main",
        approval_policy=decision.approval_policy,
        context_summary=f"route_reason: {decision.reason}",
    )
    task = update_task(
        task["task_id"],
        status="classified",
        executor=decision.executor,
        domain=decision.domain,
        add_delegates=decision.delegate_chain[1:],
        next_action=f"route_to: {decision.domain}",
    )

    result = {
        "ok": True,
        "route": preview_route(text),
        "task": task,
        "feishu_reply_preview": {
            "task_goal": task["goal"],
            "status": task["status"],
            "summary": f"任务已创建，并已路由到 {decision.domain}",
            "approval_needed": task.get("approval_needed", False),
            "next_action": task.get("next_action", ""),
        },
    }
    return result


def main() -> int:
    args = parse_args()
    payload = load_payload(args)
    result = build_task_result(payload)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
