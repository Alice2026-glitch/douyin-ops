"""Watch OpenClaw logs and push the latest error summary into the system state table."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from lead_loop.service import LeadLoopService


def watch_file(log_path: Path) -> int:
    service = LeadLoopService()
    with log_path.open("r", encoding="utf-8", errors="ignore") as handle:
        handle.seek(0, 2)
        while True:
            line = handle.readline()
            if not line:
                continue
            text = line.strip()
            if any(token in text.lower() for token in ("error", "failed", "exception", "timeout")):
                try:
                    parsed = json.loads(text)
                    summary = parsed.get("message") or text[:300]
                except json.JSONDecodeError:
                    summary = text[:300]
                service.record_error(summary)


def main() -> int:
    parser = argparse.ArgumentParser(description="Tail OpenClaw logs and record the latest error summary")
    parser.add_argument("--log-path", required=True)
    args = parser.parse_args()
    return watch_file(Path(args.log_path))


if __name__ == "__main__":
    raise SystemExit(main())
