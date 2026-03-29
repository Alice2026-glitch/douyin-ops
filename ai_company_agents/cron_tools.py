"""Helpers for merging AI company jobs into existing cron config."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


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
