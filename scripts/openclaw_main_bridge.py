"""Single bridge entry for OpenClaw main: create routed task and format Feishu reply."""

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

from scripts.feishu_task_entry import build_task_result
from scripts.feishu_task_reply import build_reply_result
from scripts.codex_task_runner import run_task as run_codex_task
from task_state_store import update_task


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bridge a Feishu/OpenClaw request into task creation and reply formatting")
    parser.add_argument("--text", help="Raw request text")
    parser.add_argument("--source", default="feishu_dm")
    parser.add_argument("--requester", default="founder")
    parser.add_argument("--channel-account", default="production")
    parser.add_argument("--payload-json", help="Inline JSON payload")
    parser.add_argument("--stdin-json", action="store_true", help="Read payload JSON from stdin")
    parser.add_argument("--send", action="store_true", help="Send the Feishu reply through the configured webhook")
    parser.add_argument("--title", default="AI任务回执")
    parser.add_argument("--output", help="Optional JSON output path")
    return parser.parse_args()


def load_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.payload_json:
        return json.loads(args.payload_json)
    if args.stdin_json:
        return json.load(sys.stdin)
    return {
        "text": args.text,
        "source": args.source,
        "requester": args.requester,
        "channel_account": args.channel_account,
    }


def finalize_task_for_reply(task_result: dict[str, Any], reply_result: dict[str, Any], send_requested: bool) -> dict[str, Any]:
    task = task_result.get("task")
    if not isinstance(task, dict) or not task.get("task_id"):
        return task_result

    task_id = str(task["task_id"])
    current_status = str(task.get("status") or "")
    if current_status == "failed":
        finalized = task
        task_result["task"] = finalized
        task_result["feishu_reply_preview"] = {
            "task_id": finalized.get("task_id"),
            "task_goal": finalized.get("goal"),
            "status": finalized.get("status"),
            "summary": finalized.get("result_summary", ""),
            "approval_needed": finalized.get("approval_needed", False),
            "next_action": finalized.get("next_action", ""),
            "artifacts": finalized.get("artifacts", []),
        }
        return task_result

    if send_requested and reply_result.get("sent"):
        finalized = update_task(
            task_id,
            status="done",
            executor="main",
            result_summary=str(task.get("result_summary") or reply_result.get("payload", {}).get("summary") or ""),
            next_action="feishu_reply_sent",
        )
    elif send_requested and not reply_result.get("sent"):
        finalized = update_task(
            task_id,
            status="failed",
            executor="main",
            result_summary="Feishu writeback failed.",
            next_action="inspect_feishu_delivery",
        )
    else:
        finalized = update_task(
            task_id,
            status="writeback",
            executor="main",
            result_summary=str(task.get("result_summary") or reply_result.get("payload", {}).get("summary") or ""),
            next_action="send_or_return_reply",
        )

    task_result["task"] = finalized
    task_result["feishu_reply_preview"] = {
        "task_id": finalized.get("task_id"),
        "task_goal": finalized.get("goal"),
        "status": finalized.get("status"),
        "summary": finalized.get("result_summary", ""),
        "approval_needed": finalized.get("approval_needed", False),
        "next_action": finalized.get("next_action", ""),
        "artifacts": finalized.get("artifacts", []),
    }
    return task_result


def main() -> int:
    args = parse_args()
    payload = load_payload(args)
    task_result = build_task_result(payload)
    task = task_result.get("task", {})
    route = task_result.get("route", {})
    execution_result = None

    if route.get("domain") == "codex_execution" and task.get("task_id"):
        execution_result = run_codex_task(task["task_id"], workspace=str(REPO_ROOT))
        task_result["execution_result"] = execution_result
        if execution_result.get("ok"):
            task_result["task"] = execution_result["task"]
            task_result["feishu_reply_preview"] = {
                "task_id": execution_result["task"].get("task_id"),
                "task_goal": execution_result["task"].get("goal"),
                "status": execution_result["task"].get("status"),
                "summary": execution_result["task"].get("result_summary", ""),
                "approval_needed": execution_result["task"].get("approval_needed", False),
                "next_action": execution_result["task"].get("next_action", ""),
                "artifacts": execution_result["task"].get("artifacts", []),
            }
        else:
            task_result["task"] = execution_result["task"]
            task_result["feishu_reply_preview"] = {
                "task_id": execution_result["task"].get("task_id"),
                "task_goal": execution_result["task"].get("goal"),
                "status": execution_result["task"].get("status"),
                "summary": execution_result["task"].get("result_summary", "Codex execution failed."),
                "approval_needed": True,
                "next_action": execution_result["task"].get("next_action", "inspect_codex_stderr"),
                "artifacts": execution_result["task"].get("artifacts", []),
            }

    reply_result = build_reply_result(task_result, title=args.title, send=args.send)
    original_sent = reply_result.get("sent", False)
    task_result = finalize_task_for_reply(task_result, reply_result, send_requested=args.send)
    reply_result = build_reply_result(task_result, title=args.title, send=False)
    reply_result["sent"] = original_sent

    bridge_result = {
        "ok": task_result.get("ok", False) and reply_result.get("ok", False) and (execution_result.get("ok", True) if execution_result else True),
        "task_result": task_result,
        "reply_result": reply_result,
    }
    rendered = json.dumps(bridge_result, ensure_ascii=False, indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
