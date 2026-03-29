"""Preparation helpers for future Douyin comment/DM ingestion."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from lead_loop.service import LeadLoopService


@dataclass
class DouyinLeadEvent:
    platform: str
    event_type: str
    event_id: str
    text: str
    sender_name: str
    source_channel: str
    raw_event: Dict[str, Any]

    def as_ingest_payload(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "event_type": self.event_type,
            "event_id": self.event_id,
            "text": self.text,
            "sender_name": self.sender_name,
            "source_channel": self.source_channel,
            "raw_event": self.raw_event,
        }


def normalize_comment_event(event: Dict[str, Any]) -> DouyinLeadEvent:
    comment_id = str(event.get("comment_id") or event.get("item_id") or event.get("event_id") or "").strip()
    text = str(event.get("content") or event.get("text") or "").strip()
    sender_name = str(event.get("nickname") or event.get("user_name") or "抖音评论用户").strip()
    return DouyinLeadEvent(
        platform="douyin",
        event_type="douyin_comment_lead",
        event_id=comment_id or "unknown_comment_event",
        text=text,
        sender_name=sender_name,
        source_channel="抖音评论",
        raw_event=event,
    )


def normalize_dm_event(event: Dict[str, Any]) -> DouyinLeadEvent:
    conversation_id = str(event.get("conversation_id") or event.get("message_id") or event.get("event_id") or "").strip()
    text = str(event.get("content") or event.get("text") or "").strip()
    sender_name = str(event.get("nickname") or event.get("user_name") or "抖音私信用户").strip()
    return DouyinLeadEvent(
        platform="douyin",
        event_type="douyin_dm_lead",
        event_id=conversation_id or "unknown_dm_event",
        text=text,
        sender_name=sender_name,
        source_channel="抖音私信",
        raw_event=event,
    )


def load_json_payload(payload_json: str) -> Dict[str, Any]:
    payload = json.loads(payload_json)
    if not isinstance(payload, dict):
        raise ValueError("payload_json must decode to a JSON object")
    return payload


def load_json_file(path: str) -> Dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("json file must contain a JSON object")
    return payload


def unwrap_webhook_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the inner event object from common webhook envelope shapes."""

    for key in ("event", "data", "payload"):
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return payload


def build_growth_center_report(
    *,
    date_label: str,
    topic_count: int,
    script_count: int,
    comment_leads: int,
    dm_leads: int,
    notes: str = "",
) -> str:
    lines = [
        f"日期：{date_label}",
        "",
        "抖音预备汇报：",
        f"- 今日选题数：{topic_count}",
        f"- 今日脚本数：{script_count}",
        f"- 评论线索数：{comment_leads}",
        f"- 私信线索数：{dm_leads}",
    ]
    if notes:
        lines.extend(["", "备注：", notes])
    return "\n".join(lines)


def ingest_douyin_event(event_type: str, event: Dict[str, Any], service: LeadLoopService | None = None) -> Dict[str, Any]:
    if event_type == "comment":
        normalized = normalize_comment_event(event)
    elif event_type == "dm":
        normalized = normalize_dm_event(event)
    else:
        raise ValueError(f"unsupported event_type: {event_type}")

    lead_service = service or LeadLoopService()
    result = lead_service.ingest_message(
        normalized.text,
        source_channel=normalized.source_channel,
        sender_name=normalized.sender_name,
    )
    return {
        "accepted": result.get("accepted", False),
        "normalized": normalized.as_ingest_payload(),
        "lead_loop_result": result,
    }
