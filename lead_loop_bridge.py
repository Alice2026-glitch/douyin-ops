"""Minimal Feishu card callback bridge for the lead follow-up loop."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Request

from lead_loop.service import LeadLoopService

app = FastAPI(title="Lead Loop Bridge", version="1.0.0")


@lru_cache(maxsize=1)
def get_service() -> LeadLoopService:
    return LeadLoopService()


@app.get("/healthz")
async def healthz() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/feishu/cards")
async def feishu_cards(request: Request) -> Dict[str, Any]:
    payload = await request.json()

    if "challenge" in payload:
        return {"challenge": payload["challenge"]}

    service = get_service()
    try:
        action = (((payload.get("action") or {}).get("value")) or {}).get("action")
        lead_id = (((payload.get("action") or {}).get("value")) or {}).get("lead_id", "")
        task_id = (((payload.get("action") or {}).get("value")) or {}).get("task_id", "")
        operator = (((payload.get("operator") or {}).get("operator_id")) or {}).get("open_id", "unknown")
        result = service.handle_card_action(action=action, lead_id=lead_id, task_id=task_id, operator=operator)
        return {"ok": True, "result": result}
    except Exception as exc:  # pragma: no cover - bridge safety path
        try:
            service.record_error(str(exc))
        finally:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
