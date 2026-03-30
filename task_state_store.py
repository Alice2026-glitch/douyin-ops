"""Lightweight JSON task state store for Feishu/OpenClaw/Codex coordination."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


TASK_STATE_ROOT = Path(__file__).resolve().parent / "task_state"
TASKS_DIR = TASK_STATE_ROOT / "tasks"
INDEX_PATH = TASK_STATE_ROOT / "index.json"

DEFAULT_INDEX: dict[str, list[dict[str, Any]]] = {"tasks": []}
VALID_STATUSES = {
    "queued",
    "classified",
    "delegated",
    "running",
    "review",
    "writeback",
    "done",
    "failed",
    "cancelled",
}


def _dedupe_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        ordered.append(value)
    return ordered


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _ensure_root() -> None:
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    if not INDEX_PATH.exists():
        INDEX_PATH.write_text(json.dumps(DEFAULT_INDEX, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_index() -> dict[str, list[dict[str, Any]]]:
    _ensure_root()
    try:
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return _rebuild_index()


def _write_index(index_data: dict[str, list[dict[str, Any]]]) -> None:
    INDEX_PATH.write_text(json.dumps(index_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _task_path(task_id: str) -> Path:
    return TASKS_DIR / f"{task_id}.json"


def _rebuild_index() -> dict[str, list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    for path in sorted(TASKS_DIR.glob("*.json")):
        try:
            task = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        tasks.append(
            {
                "task_id": task.get("task_id", path.stem),
                "status": task.get("status", "queued"),
                "domain": task.get("domain", "general"),
                "executor": task.get("executor", "main"),
                "updated_at": task.get("updated_at", ""),
                "goal": task.get("goal", ""),
            }
        )
    rebuilt = {"tasks": tasks}
    _write_index(rebuilt)
    return rebuilt


def init_store() -> dict[str, str]:
    _ensure_root()
    return {
        "root": str(TASK_STATE_ROOT),
        "tasks_dir": str(TASKS_DIR),
        "index_path": str(INDEX_PATH),
    }


def list_tasks() -> dict[str, list[dict[str, Any]]]:
    index_data = _read_index()
    items = sorted(index_data.get("tasks", []), key=lambda item: item.get("updated_at", ""), reverse=True)
    return {"tasks": items}


def get_task(task_id: str) -> dict[str, Any]:
    path = _task_path(task_id)
    if not path.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def create_task(
    *,
    goal: str,
    source: str,
    requester: str,
    channel_account: str,
    domain: str = "general",
    executor: str = "main",
    approval_policy: str = "auto",
    context_summary: str = "",
) -> dict[str, Any]:
    _ensure_root()
    now = _now_iso()
    task_id = f"task-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}-{uuid.uuid4().hex[:6]}"
    task = {
        "task_id": task_id,
        "source": source,
        "requester": requester,
        "channel_account": channel_account,
        "goal": goal,
        "domain": domain,
        "executor": executor,
        "status": "queued",
        "approval_policy": approval_policy,
        "created_at": now,
        "updated_at": now,
        "context_summary": context_summary,
        "artifacts": [],
        "delegate_chain": [executor],
        "approval_needed": False,
        "next_action": "",
    }
    _task_path(task_id).write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    index_data = _read_index()
    index_data.setdefault("tasks", []).append(
        {
            "task_id": task_id,
            "status": task["status"],
            "domain": task["domain"],
            "executor": task["executor"],
            "updated_at": task["updated_at"],
            "goal": task["goal"],
        }
    )
    _write_index(index_data)
    return task


def update_task(
    task_id: str,
    *,
    status: str | None = None,
    executor: str | None = None,
    domain: str | None = None,
    result_summary: str | None = None,
    next_action: str | None = None,
    approval_needed: bool | None = None,
    approval_decision: str | None = None,
    add_artifacts: list[str] | None = None,
    add_delegates: list[str] | None = None,
) -> dict[str, Any]:
    task = get_task(task_id)

    if status is not None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {status}")
        task["status"] = status
    if executor is not None:
        task["executor"] = executor
    if domain is not None:
        task["domain"] = domain
    if result_summary is not None:
        task["result_summary"] = result_summary
    if next_action is not None:
        task["next_action"] = next_action
    if approval_needed is not None:
        task["approval_needed"] = approval_needed
    if approval_decision is not None:
        task["approval_decision"] = approval_decision
    if add_artifacts:
        task.setdefault("artifacts", []).extend(add_artifacts)
        task["artifacts"] = _dedupe_strings([str(item) for item in task.get("artifacts", [])])
    if add_delegates:
        task.setdefault("delegate_chain", []).extend(add_delegates)

    task["updated_at"] = _now_iso()
    _task_path(task_id).write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    index_data = _read_index()
    for item in index_data.get("tasks", []):
        if item.get("task_id") == task_id:
            item["status"] = task["status"]
            item["domain"] = task["domain"]
            item["executor"] = task["executor"]
            item["updated_at"] = task["updated_at"]
            item["goal"] = task["goal"]
            break
    _write_index(index_data)
    return task
