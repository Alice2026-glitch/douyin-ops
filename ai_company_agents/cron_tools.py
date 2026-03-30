"""Helpers for building and merging OpenClaw cron configs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_ROOTS = {
    "repo_eval_root": "E:\\AI\\codex\\repo_eval",
    "douyin_ops_root": "E:\\Agent1\\douyin_ops",
}


def default_root_config() -> Dict[str, str]:
    return dict(DEFAULT_ROOTS)


def launcher_command(job_name: str) -> str:
    return (
        "powershell -NoProfile -ExecutionPolicy Bypass "
        '-File "C:\\Users\\Administrator\\.stepclaw\\run_openclaw_job.ps1" '
        f'-JobName "{job_name}"'
    )


def with_launcher(job: Dict[str, Any]) -> Dict[str, Any]:
    updated = dict(job)
    payload = dict(updated.get("payload", {}))
    payload["text"] = launcher_command(str(updated["name"]))
    updated["payload"] = payload
    return updated


def apply_launcher(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [with_launcher(job) for job in jobs]


def load_jobs(path: str | Path) -> List[Dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(payload.get("jobs", []))


def merge_jobs(existing_jobs: List[Dict[str, Any]], incoming_jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    merged = {job["name"]: job for job in existing_jobs}
    for job in incoming_jobs:
        merged[job["name"]] = job
    return list(merged.values())


def merge_job_files(existing_path: str | Path, incoming_path: str | Path) -> Dict[str, Any]:
    existing_jobs = load_jobs(existing_path)
    incoming_jobs = load_jobs(incoming_path)
    merged_jobs = merge_jobs(existing_jobs, incoming_jobs)
    return {
        "jobs": merged_jobs,
        "existing_count": len(existing_jobs),
        "incoming_count": len(incoming_jobs),
        "merged_count": len(merged_jobs),
    }


def write_merged_job_file(existing_path: str | Path, incoming_path: str | Path, output_path: str | Path) -> Dict[str, Any]:
    merged = merge_job_files(existing_path, incoming_path)
    target = Path(output_path)
    target.write_text(json.dumps({"jobs": merged["jobs"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        **merged,
        "output_path": str(target),
    }


def write_root_config(path: str | Path, roots: Dict[str, str] | None = None) -> Dict[str, Any]:
    target = Path(path)
    payload = roots or default_root_config()
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "output_path": str(target),
        "roots": payload,
    }
