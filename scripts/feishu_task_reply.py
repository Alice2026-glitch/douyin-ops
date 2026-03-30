"""Format and optionally send a standard Feishu reply for a routed task."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from feishu_webhook import FeishuWebhook


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build or send a standard Feishu reply from task payload data")
    parser.add_argument("--payload-json", help="Inline JSON payload")
    parser.add_argument("--stdin-json", action="store_true", help="Read payload JSON from stdin")
    parser.add_argument("--task-id")
    parser.add_argument("--task-goal")
    parser.add_argument("--status")
    parser.add_argument("--summary")
    parser.add_argument("--approval-needed", choices=["true", "false"], default="false")
    parser.add_argument("--next-action", default="")
    parser.add_argument("--artifact", action="append", default=[])
    parser.add_argument("--send", action="store_true", help="Send the reply to Feishu via webhook")
    parser.add_argument("--title", default="AI任务回执")
    return parser.parse_args()


def load_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.payload_json:
        return json.loads(args.payload_json)
    if args.stdin_json:
        return json.load(sys.stdin)
    return {
        "task_id": args.task_id,
        "task_goal": args.task_goal,
        "status": args.status,
        "summary": args.summary,
        "approval_needed": args.approval_needed == "true",
        "next_action": args.next_action,
        "artifacts": args.artifact,
    }


def sanitize_text(value: str) -> str:
    return value.encode("utf-8", errors="replace").decode("utf-8", errors="replace")


def sanitize_data(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_data(item) for item in value]
    if isinstance(value, dict):
        return {str(key): sanitize_data(item) for key, item in value.items()}
    return value


def normalize_payload(raw: dict[str, Any]) -> dict[str, Any]:
    preview = raw.get("feishu_reply_preview") if isinstance(raw.get("feishu_reply_preview"), dict) else raw
    task = raw.get("task") if isinstance(raw.get("task"), dict) else {}

    artifacts = preview.get("artifacts")
    if not isinstance(artifacts, list):
        artifacts = task.get("artifacts") if isinstance(task.get("artifacts"), list) else []

    return {
        "task_id": task.get("task_id") or raw.get("task_id") or preview.get("task_id") or "",
        "task_goal": preview.get("task_goal") or task.get("goal") or raw.get("task_goal") or "",
        "status": preview.get("status") or task.get("status") or raw.get("status") or "",
        "summary": preview.get("summary") or task.get("result_summary") or raw.get("summary") or "",
        "custom_markdown": preview.get("custom_markdown") or raw.get("custom_markdown") or "",
        "approval_needed": bool(preview.get("approval_needed") if "approval_needed" in preview else task.get("approval_needed", raw.get("approval_needed", False))),
        "next_action": preview.get("next_action") or task.get("next_action") or raw.get("next_action") or "",
        "artifacts": artifacts,
    }


def build_markdown(payload: dict[str, Any]) -> str:
    if payload.get("custom_markdown"):
        return str(payload["custom_markdown"])
    artifacts = payload.get("artifacts") or []
    artifact_lines = "\n".join(f"- `{item}`" for item in artifacts) if artifacts else "- 无"
    approval_text = "需要人工确认" if payload.get("approval_needed") else "无需人工确认"
    return "\n".join(
        [
            f"**任务ID**：`{payload.get('task_id') or 'pending'}`",
            f"**任务目标**：{payload.get('task_goal') or '未提供'}",
            f"**当前状态**：`{payload.get('status') or 'unknown'}`",
            f"**执行摘要**：{payload.get('summary') or '暂无摘要'}",
            f"**审批要求**：{approval_text}",
            f"**下一步**：{payload.get('next_action') or '待定'}",
            "**产物**：",
            artifact_lines,
        ]
    )


def build_reply_result(raw_payload: dict[str, Any], title: str = "AI任务回执", send: bool = False) -> dict[str, Any]:
    payload = sanitize_data(normalize_payload(raw_payload))
    markdown = build_markdown(payload)
    result = {
        "ok": True,
        "title": title,
        "markdown": markdown,
        "payload": payload,
        "sent": False,
    }

    if send:
        sender = FeishuWebhook()
        result["sent"] = sender.send_markdown(markdown, title=title)

    return result


def main() -> int:
    args = parse_args()
    result = build_reply_result(load_payload(args), title=args.title, send=args.send)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
