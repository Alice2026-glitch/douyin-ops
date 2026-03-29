"""Preparation helpers for future Xiaohongshu comment/DM ingestion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from lead_loop.service import LeadLoopService


@dataclass
class XiaohongshuLeadEvent:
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


def normalize_xiaohongshu_comment_event(event: Dict[str, Any]) -> XiaohongshuLeadEvent:
    comment_id = str(event.get("comment_id") or event.get("note_id") or event.get("event_id") or "").strip()
    text = str(event.get("content") or event.get("text") or "").strip()
    sender_name = str(event.get("nickname") or event.get("user_name") or "小红书评论用户").strip()
    return XiaohongshuLeadEvent(
        platform="xiaohongshu",
        event_type="xiaohongshu_comment_lead",
        event_id=comment_id or "unknown_xiaohongshu_comment_event",
        text=text,
        sender_name=sender_name,
        source_channel="小红书评论",
        raw_event=event,
    )


def normalize_xiaohongshu_dm_event(event: Dict[str, Any]) -> XiaohongshuLeadEvent:
    conversation_id = str(event.get("conversation_id") or event.get("message_id") or event.get("event_id") or "").strip()
    text = str(event.get("content") or event.get("text") or "").strip()
    sender_name = str(event.get("nickname") or event.get("user_name") or "小红书私信用户").strip()
    return XiaohongshuLeadEvent(
        platform="xiaohongshu",
        event_type="xiaohongshu_dm_lead",
        event_id=conversation_id or "unknown_xiaohongshu_dm_event",
        text=text,
        sender_name=sender_name,
        source_channel="小红书私信",
        raw_event=event,
    )


def ingest_xiaohongshu_event(
    event_type: str,
    event: Dict[str, Any],
    service: LeadLoopService | None = None,
) -> Dict[str, Any]:
    if event_type == "comment":
        normalized = normalize_xiaohongshu_comment_event(event)
    elif event_type == "dm":
        normalized = normalize_xiaohongshu_dm_event(event)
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
