"""Execute a routed task via Codex first, then Qwen as fallback."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from task_state_store import get_task, update_task


DEFAULT_NODE = Path(
    r"C:\Users\Administrator\.stepfun\runtimes\node\install_1773161544861_3tchrk6swjk\node-v22.18.0-win-x64\node.exe"
)
DEFAULT_CODEX_JS = Path(r"C:\Users\Administrator\AppData\Roaming\npm\node_modules\@openai\codex\bin\codex.js")
QWEN_BASE_URL = "https://coding.dashscope.aliyuncs.com/v1"
QWEN_API_KEY = "sk-sp-a6581a556341439b9e7111a9e8ccf29d"
QWEN_FALLBACK_MODEL = "qwen3.5-plus"
REPORTS_DIR = REPO_ROOT / "task_state" / "reports"
RUNTIME_CODEX_HOME = REPO_ROOT / ".codex_runtime"
DEFAULT_CODEX_HOME = Path.home() / ".codex"
DEFAULT_OPENCLAW_CONFIG = Path(os.environ.get("OPENCLAW_CONFIG_PATH", r"C:\Users\Administrator\.openclaw_vanilla\openclaw.json"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Codex CLI for one shared task record")
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--workspace", default=str(REPO_ROOT))
    parser.add_argument("--model", default="gpt-5")
    parser.add_argument("--sandbox", default="danger-full-access")
    parser.add_argument("--report-path")
    return parser.parse_args()


def _ensure_reports_dir() -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return REPORTS_DIR


def _default_report_path(task_id: str) -> Path:
    return _ensure_reports_dir() / f"{task_id}.codex.json"


def _runtime_env() -> dict[str, str]:
    env = os.environ.copy()
    RUNTIME_CODEX_HOME.mkdir(parents=True, exist_ok=True)
    env["CODEX_HOME"] = str(RUNTIME_CODEX_HOME)
    proxy = _load_openclaw_openai_proxy()
    if proxy:
        env.pop("OPENAI_BASE_URL", None)
        env.pop("OPENAI_API_BASE", None)
        env.pop("OPENAI_API_KEY", None)
        _write_runtime_codex_profile(proxy["base_url"], proxy["api_key"])
    else:
        source_auth = DEFAULT_CODEX_HOME / "auth.json"
        target_auth = RUNTIME_CODEX_HOME / "auth.json"
        if source_auth.exists() and not target_auth.exists():
            shutil.copy2(source_auth, target_auth)
    return env


def _write_runtime_codex_profile(base_url: str, api_key: str) -> None:
    auth_path = RUNTIME_CODEX_HOME / "auth.json"
    auth_payload = {
        "auth_mode": "apikey",
        "OPENAI_API_KEY": api_key,
    }
    auth_path.write_text(json.dumps(auth_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    config_path = RUNTIME_CODEX_HOME / "config.toml"
    config_path.write_text(
        "\n".join(
            [
                f'openai_base_url = "{base_url}"',
                'forced_login_method = "api"',
                "",
            ]
        ),
        encoding="utf-8",
    )


def _load_openclaw_openai_proxy() -> dict[str, str] | None:
    try:
        raw = DEFAULT_OPENCLAW_CONFIG.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        cfg = json.loads(raw)
    except json.JSONDecodeError:
        return None
    provider = (
        cfg.get("models", {})
        .get("providers", {})
        .get("openai", {})
    )
    base_url = str(provider.get("baseUrl") or "").strip()
    api_key = str(provider.get("apiKey") or "").strip()
    if not base_url or not api_key:
        return None
    return {"base_url": base_url, "api_key": api_key}


def _build_prompt(task: dict[str, Any], workspace: str, report_path: Path) -> str:
    file_context = _collect_local_file_context(str(task.get("goal") or ""))
    return "\n".join(
        [
            "You are the Codex execution layer for an OpenClaw routed task.",
            f"Task ID: {task['task_id']}",
            f"Workspace: {workspace}",
            f"Goal: {task['goal']}",
            file_context,
            "Carry out the task directly in the workspace when feasible.",
            "Return strict JSON only with these keys:",
            '{"result_summary":"string","artifacts":["string"],"risks":["string"],"next_action":"string"}',
            "Keep result_summary concise and factual.",
            f"If you create files, include their absolute paths in artifacts. Also include this report path in artifacts: {report_path}",
            "Do not wrap the JSON in markdown fences.",
        ]
    )


def _read_text_best_effort(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _collect_local_file_context(goal: str) -> str:
    matches = re.findall(r"[A-Za-z]:\\[^\s,，；;\"']+", goal)
    excerpts: list[str] = []
    for raw_path in matches[:3]:
        path = Path(raw_path)
        if not path.exists() or not path.is_file():
            continue
        try:
            content = _read_text_best_effort(path)
        except OSError:
            continue
        lines = content.splitlines()
        excerpt = "\n".join(lines[:20])
        excerpts.append(f"Local file context from {path}:\n{excerpt}")
    if not excerpts:
        return "Local file context: unavailable."
    return "\n\n".join(excerpts)


def _build_codex_command(prompt: str, workspace: str, report_path: Path, model: str, sandbox: str) -> list[str]:
    return [
        str(DEFAULT_NODE),
        str(DEFAULT_CODEX_JS),
        "exec",
        "--cd",
        workspace,
        "--skip-git-repo-check",
        "--dangerously-bypass-approvals-and-sandbox" if sandbox == "danger-full-access" else "--sandbox",
        sandbox if sandbox != "danger-full-access" else "",
        "--model",
        model,
        "--output-last-message",
        str(report_path),
        prompt,
    ]


def _normalize_command(parts: list[str]) -> list[str]:
    return [part for part in parts if part]


def _load_report(report_path: Path) -> dict[str, Any]:
    content = report_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Codex report file is empty: {report_path}")
    return json.loads(content)


def _dedupe_paths(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        ordered.append(value)
    return ordered


def _extract_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```json"):
        text = text.split("```json", 1)[1].split("```", 1)[0].strip()
    elif text.startswith("```"):
        text = text.split("```", 1)[1].split("```", 1)[0].strip()
    return json.loads(text)


def _run_codex_once(task: dict[str, Any], workspace: str, report_path: Path, model: str, sandbox: str) -> dict[str, Any]:
    prompt = _build_prompt(task, workspace, report_path)
    command = _normalize_command(_build_codex_command(prompt, workspace, report_path, model, sandbox))
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=_runtime_env())
    return {
        "provider": "codex",
        "ok": completed.returncode == 0,
        "command": command,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "report_path": str(report_path),
    }


def _run_qwen_once(task: dict[str, Any], workspace: str, report_path: Path) -> dict[str, Any]:
    prompt = _build_prompt(task, workspace, report_path)
    payload = {
        "model": QWEN_FALLBACK_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{QWEN_BASE_URL}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {QWEN_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    stdout = ""
    stderr = ""
    ok = False
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            stdout = response.read().decode("utf-8")
            parsed = json.loads(stdout)
            content = parsed["choices"][0]["message"]["content"]
            report = _extract_json_object(content)
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            ok = True
    except urllib.error.HTTPError as exc:
        stderr = exc.read().decode("utf-8", errors="replace")
    except Exception as exc:
        stderr = str(exc)
    return {
        "provider": "qwen",
        "ok": ok,
        "command": [
            "POST",
            f"{QWEN_BASE_URL}/chat/completions",
            QWEN_FALLBACK_MODEL,
        ],
        "stdout": stdout,
        "stderr": stderr,
        "report_path": str(report_path),
    }


def run_task(task_id: str, workspace: str, model: str = "gpt-5", sandbox: str = "danger-full-access", report_path: str | None = None) -> dict[str, Any]:
    task = get_task(task_id)
    resolved_report = Path(report_path) if report_path else _default_report_path(task_id)
    resolved_report.parent.mkdir(parents=True, exist_ok=True)

    update_task(
        task_id,
        status="running",
        executor="codex",
        next_action="codex_exec_in_progress",
        add_artifacts=[str(resolved_report)],
    )
    attempts: list[dict[str, Any]] = []
    codex_attempt = _run_codex_once(task, workspace, resolved_report, model, sandbox)
    attempts.append(codex_attempt)

    if not codex_attempt["ok"]:
        codex_stderr = resolved_report.with_suffix(".codex.stderr.log")
        codex_stderr.write_text(codex_attempt.get("stderr") or "", encoding="utf-8")
        update_task(
            task_id,
            status="running",
            executor="qwen",
            next_action="qwen_fallback_in_progress",
            add_artifacts=[str(codex_stderr)],
        )
        qwen_attempt = _run_qwen_once(task, workspace, resolved_report)
        attempts.append(qwen_attempt)
        if not qwen_attempt["ok"]:
            qwen_stderr = resolved_report.with_suffix(".qwen.stderr.log")
            qwen_stderr.write_text(qwen_attempt.get("stderr") or "", encoding="utf-8")
            failed = update_task(
                task_id,
                status="failed",
                executor="qwen",
                result_summary="All execution providers failed.",
                next_action="inspect_executor_stderr",
                add_artifacts=[str(qwen_stderr)],
            )
            return {
                "ok": False,
                "task": failed,
                "attempts": attempts,
                "stderr_path": str(qwen_stderr),
                "stdout": qwen_attempt.get("stdout", ""),
                "stderr": qwen_attempt.get("stderr", ""),
            }

    selected = next((attempt for attempt in reversed(attempts) if attempt.get("ok")), attempts[-1])
    provider = str(selected.get("provider") or "codex")
    report = _load_report(resolved_report)
    artifacts = [str(resolved_report)]
    artifacts.extend(str(item) for item in report.get("artifacts", []) if item)
    artifacts = _dedupe_paths(artifacts)
    result_summary = str(report.get("result_summary") or f"{provider} execution completed.")
    next_action = str(report.get("next_action") or "main_prepare_writeback")

    updated = update_task(
        task_id,
        status="review",
        executor=provider,
        result_summary=result_summary,
        next_action=next_action,
        add_artifacts=artifacts,
    )

    return {
        "ok": True,
        "task": updated,
        "attempts": attempts,
        "report_path": str(resolved_report),
        "report": report,
        "stdout": selected.get("stdout", ""),
        "stderr": selected.get("stderr", ""),
    }


def main() -> int:
    args = parse_args()
    result = run_task(
        args.task_id,
        workspace=args.workspace,
        model=args.model,
        sandbox=args.sandbox,
        report_path=args.report_path,
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    try:
        print(payload)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(payload.encode("utf-8", errors="replace"))
        sys.stdout.buffer.write(b"\n")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
