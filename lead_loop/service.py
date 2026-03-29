"""Lead follow-up loop orchestration service."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, Optional

from dotenv import load_dotenv

from .feishu_client import FeishuConfig, FeishuOpenAPIClient, FeishuOpenAPIError, FeishuOwnerRef
from .schemas import DEFAULT_RULES

load_dotenv()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def isoformat(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def bitable_timestamp(dt: datetime) -> int:
    return int(dt.astimezone(timezone.utc).timestamp() * 1000)


def text_hash(*parts: str) -> str:
    joined = "::".join(parts)
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:12]


@dataclass
class LeadLoopTables:
    leads: str
    tasks: str
    system: str
    projects: str = ""
    contents: str = ""
    knowledge: str = ""

    @classmethod
    def from_env(cls) -> "LeadLoopTables":
        return cls(
            leads=_must_env("FEISHU_LEADS_TABLE_ID"),
            tasks=_must_env("FEISHU_TASKS_TABLE_ID"),
            system=_must_env("FEISHU_SYSTEM_TABLE_ID"),
            projects=_opt_env("FEISHU_PROJECTS_TABLE_ID"),
            contents=_opt_env("FEISHU_CONTENTS_TABLE_ID"),
            knowledge=_opt_env("FEISHU_KNOWLEDGE_TABLE_ID"),
        )


def _must_env(name: str) -> str:
    import os
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"missing env: {name}")
    return value


def _opt_env(name: str) -> str:
    import os
    return os.getenv(name, "").strip()


class LeadLoopService:
    """Business logic for the lead follow-up loop."""

    def __init__(
        self,
        *,
        tables: Optional[LeadLoopTables] = None,
        client: Optional[FeishuOpenAPIClient] = None,
        owner_key: str = "default",
        rules: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.tables = tables or LeadLoopTables.from_env()
        self.client = client or FeishuOpenAPIClient(FeishuConfig.from_env())
        self.owner_key = owner_key
        self.rules = {**DEFAULT_RULES, **(rules or {})}

    def ingest_message(self, text: str, *, source_channel: str, sender_name: str) -> Dict[str, Any]:
        self._record_loop_run()
        if not self.is_lead_candidate(text):
            return {"accepted": False, "reason": "message did not match lead keywords"}

        lead_id = f"lead_{text_hash(sender_name, text[:50])}"
        task_id = f"task_{text_hash(lead_id, '首次联系')}"
        intent = self.intent_level(text)
        now = utcnow()
        next_followup = now + timedelta(hours=self.rules["followup_due_hours"])

        lead_fields = {
            "线索ID": lead_id,
            "客户名称": sender_name or "未命名线索",
            "来源渠道": source_channel,
            "当前阶段": "新线索",
            "意向等级": intent,
            "下次跟进时间": bitable_timestamp(next_followup),
            "最后更新时间": bitable_timestamp(now),
        }
        owner_value = self._owner_value()
        if owner_value:
            lead_fields["负责人"] = owner_value

        lead_resp = self._create_record(self.tables.leads, lead_fields)
        lead_record_id = (((lead_resp.get("data") or {}).get("record")) or {}).get("record_id", "")

        task_fields = {
            "任务ID": task_id,
            "任务标题": f"首次联系 {sender_name or '线索'}",
            "任务状态": "待处理",
            "截止时间": bitable_timestamp(next_followup),
            "关联客户": [lead_record_id] if lead_record_id else [],
            "关联项目": [],
            "关联内容": [],
        }
        if owner_value:
            task_fields["负责人"] = owner_value

        self._create_record(self.tables.tasks, task_fields)
        self._record_loop_success()

        return {
            "accepted": True,
            "lead_id": lead_id,
            "task_id": task_id,
            "intent_level": intent,
            "summary": self.summarize_message(text),
            "suggestion": self.followup_suggestion(text),
        }

    def scan_overdue(self) -> Dict[str, Any]:
        self._record_loop_run()
        now = utcnow()
        overdue_items = []
        escalated_items = []
        statuses = set(self.rules.get("active_task_statuses", ["待处理", "处理中", "待确认"]))

        for task in self.client.iter_records(self.tables.tasks):
            fields = task.get("fields", {})
            due_at = self._field_datetime(fields.get("截止时间"))
            if not due_at:
                continue
            if fields.get("任务状态") not in statuses:
                continue
            if due_at > now:
                continue

            task_entry = {
                "record_id": task.get("record_id", ""),
                "task_id": fields.get("任务ID", ""),
                "title": fields.get("任务标题", ""),
                "status": fields.get("任务状态", ""),
                "due_at": isoformat(due_at),
                "overdue_hours": round((now - due_at).total_seconds() / 3600, 2),
            }
            overdue_items.append(task_entry)
            if now - due_at >= timedelta(hours=self.rules["followup_escalation_hours"]):
                escalated_items.append(task_entry)

        self._record_loop_success()
        return {
            "accepted": True,
            "mode": "polling",
            "interval_minutes": self.rules["scan_interval_minutes"],
            "followup_due_hours": self.rules["followup_due_hours"],
            "followup_escalation_hours": self.rules["followup_escalation_hours"],
            "overdue_count": len(overdue_items),
            "escalated_count": len(escalated_items),
            "overdue_items": overdue_items,
            "escalated_items": escalated_items,
        }

    def daily_report(self) -> Dict[str, Any]:
        self._record_loop_run()
        report = {
            "loop_name": self.rules["loop_name"],
            "generated_at": isoformat(utcnow()),
            "summary": "线索日报已生成，请结合客户线索表和任务表查看新增、推进与超时记录。",
        }
        self._record_loop_success()
        return report

    def validate_owner_mapping(self, owner_key: str = "default", owner_id: Optional[str] = None) -> Dict[str, Any]:
        self._record_loop_run()
        configured_ref = None
        if owner_id is None:
            configured_ref = self._resolve_owner_ref(owner_key)
            owner_id = configured_ref.id
        if not owner_id:
            raise FeishuOpenAPIError(f"owner mapping not found for '{owner_key}'")

        candidates = []
        if configured_ref:
            candidates.append(configured_ref.id_type)
        for id_type in ("open_id", "user_id", "union_id"):
            if id_type not in candidates:
                candidates.append(id_type)

        last_error = ""
        for id_type in candidates:
            probe_name = f"owner_probe::{owner_key}::{id_type}::{text_hash(owner_id, id_type)}"
            probe_fields = {
                "闭环名称": probe_name,
                "是否启用": "是",
                "当前版本": self.rules["version"],
                "轮询/监听模式": self.rules["mode"],
                "负责人": [{"id": owner_id}],
            }
            try:
                response = self.client.create_record(self.tables.system, probe_fields, user_id_type=id_type)
                record_id = (((response.get("data") or {}).get("record")) or {}).get("record_id", "")
                if record_id:
                    self.client.delete_record(self.tables.system, record_id)
                self._record_loop_success()
                return {
                    "accepted": True,
                    "owner_key": owner_key,
                    "owner_id": owner_id,
                    "detected_id_type": id_type,
                    "validated": True,
                }
            except FeishuOpenAPIError as exc:
                last_error = str(exc)

        self._record_loop_success()
        return {
            "accepted": False,
            "owner_key": owner_key,
            "owner_id": owner_id,
            "validated": False,
            "error": last_error or "owner validation failed",
        }

    def latest_records(self, target: str = "both") -> Dict[str, Any]:
        result: Dict[str, Any] = {"accepted": True, "target": target}
        if target in {"lead", "both"}:
            result["lead"] = self._latest_record_payload(
                table_id=self.tables.leads,
                datetime_fields=("最后更新时间", "下次跟进时间"),
                fallback_fields=("线索ID", "客户名称", "当前阶段", "意向等级", "来源渠道"),
            )
        if target in {"task", "both"}:
            result["task"] = self._latest_record_payload(
                table_id=self.tables.tasks,
                datetime_fields=("截止时间",),
                fallback_fields=("任务ID", "任务标题", "任务状态"),
            )
        return result

    def handle_card_action(self, action: str, lead_id: str, task_id: str, operator: str) -> Dict[str, Any]:
        self._record_loop_run()
        if action not in {"confirm_send", "delay_followup", "manual_takeover"}:
            raise FeishuOpenAPIError(f"unsupported card action: {action}")

        now = utcnow()
        task_status = {"confirm_send": "处理中", "delay_followup": "待处理", "manual_takeover": "待确认"}[action]
        lead_stage = {"confirm_send": "跟进中", "delay_followup": "新线索", "manual_takeover": "已联系"}[action]
        delay_hours = int(self.rules.get("card_delay_hours", 24))
        next_followup = now + timedelta(hours=delay_hours)

        task_record = self._find_record_by_field(self.tables.tasks, "任务ID", task_id)
        lead_record = self._find_record_by_field(self.tables.leads, "线索ID", lead_id)

        if not task_record:
            raise FeishuOpenAPIError(f"task not found: {task_id}")
        if not lead_record:
            raise FeishuOpenAPIError(f"lead not found: {lead_id}")

        task_fields = {"任务状态": task_status}
        lead_fields = {"当前阶段": lead_stage, "最后更新时间": bitable_timestamp(now)}

        if action == "delay_followup":
            task_fields["截止时间"] = bitable_timestamp(next_followup)
            lead_fields["下次跟进时间"] = bitable_timestamp(next_followup)

        if action == "manual_takeover":
            operator_ref = FeishuOwnerRef(id=operator, id_type="open_id")
            task_fields["负责人"] = operator_ref.as_bitable_value()
            lead_fields["负责人"] = operator_ref.as_bitable_value()

        self._update_record(self.tables.tasks, task_record["record_id"], task_fields, owner_ref=operator_ref if action == "manual_takeover" else None)
        self._update_record(self.tables.leads, lead_record["record_id"], lead_fields, owner_ref=operator_ref if action == "manual_takeover" else None)

        response = {
            "action": action,
            "lead_id": lead_id,
            "task_id": task_id,
            "operator": operator,
            "task_status": task_status,
            "lead_stage": lead_stage,
            "task_record_id": task_record["record_id"],
            "lead_record_id": lead_record["record_id"],
        }
        if action == "delay_followup":
            response["next_followup_at"] = isoformat(next_followup)
        self._record_loop_success()
        return response

    def is_lead_candidate(self, text: str) -> bool:
        return any(keyword in text for keyword in self.rules["keywords"])

    def intent_level(self, text: str) -> str:
        for level, keywords in self.rules["intent_scoring"].items():
            if any(keyword in text for keyword in keywords):
                return {"high": "高", "medium": "中"}[level]
        return "低"

    def summarize_message(self, text: str) -> str:
        clean = " ".join(text.split())
        return clean[:120]

    def followup_suggestion(self, text: str) -> str:
        if "报价" in text or "预算" in text:
            return "建议补充预算和交付范围后，再发送报价说明。"
        if "合作" in text or "项目" in text:
            return "建议先确认目标、时间和交付方式，再推进下一步沟通。"
        return "建议先补齐需求背景与预期结果，再进入正式跟进。"

    def record_error(self, error: str) -> None:
        self._record_loop_run(error=error)

    def _record_loop_run(self, error: Optional[str] = None) -> None:
        self._upsert_system_status(last_run=True, error=error)

    def _record_loop_success(self) -> None:
        self._upsert_system_status(last_success=True)

    def _upsert_system_status(self, *, last_run: bool = False, last_success: bool = False, error: Optional[str] = None) -> None:
        record_id = self._system_record_id()
        try:
            if record_id:
                self.client.patch_system_status(self.tables.system, record_id, last_run=last_run, last_success=last_success, error=error)
                return
        except Exception:
            pass

        fields = {
            "闭环名称": self.rules["loop_name"],
            "是否启用": "是",
            "当前版本": self.rules["version"],
            "最后运行时间": bitable_timestamp(utcnow()) if last_run else None,
            "最后成功时间": bitable_timestamp(utcnow()) if last_success else None,
            "最近错误摘要": error or "",
            "轮询/监听模式": self.rules["mode"],
        }
        owner_value = self._owner_value()
        if owner_value:
            fields["负责人"] = owner_value
        self._create_record(self.tables.system, fields)

    def _system_record_id(self) -> Optional[str]:
        try:
            data = self.client.list_records(self.tables.system)
        except Exception:
            return None
        items = (((data.get("data") or {}).get("items")) or [])
        for item in items:
            fields = item.get("fields", {})
            if fields.get("闭环名称") == self.rules["loop_name"]:
                return item.get("record_id")
        return None

    def _owner_value(self) -> Optional[list[dict[str, str]]]:
        try:
            return self._resolve_owner_ref(self.owner_key).as_bitable_value()
        except Exception:
            return None

    def _create_record(self, table_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        owner_ref = self._default_owner_ref()
        try:
            return self.client.create_record(table_id, fields, user_id_type=owner_ref.id_type if owner_ref else None)
        except FeishuOpenAPIError as exc:
            if "UserFieldConvFail" in str(exc) and "负责人" in fields:
                retry_fields = dict(fields)
                retry_fields.pop("负责人", None)
                return self.client.create_record(table_id, retry_fields)
            raise

    def _update_record(
        self,
        table_id: str,
        record_id: str,
        fields: Dict[str, Any],
        *,
        owner_ref: Optional[FeishuOwnerRef] = None,
    ) -> Dict[str, Any]:
        try:
            return self.client.update_record(table_id, record_id, fields, user_id_type=owner_ref.id_type if owner_ref else None)
        except FeishuOpenAPIError as exc:
            if "UserFieldConvFail" in str(exc) and "负责人" in fields:
                retry_fields = dict(fields)
                retry_fields.pop("负责人", None)
                return self.client.update_record(table_id, record_id, retry_fields)
            raise

    def _default_owner_ref(self) -> Optional[FeishuOwnerRef]:
        try:
            return self._resolve_owner_ref(self.owner_key)
        except Exception:
            return None

    def _resolve_owner_ref(self, owner_key: str) -> FeishuOwnerRef:
        return self.client.owner_ref(owner_key)

    def _find_record_by_field(self, table_id: str, field_name: str, expected_value: str) -> Optional[Dict[str, Any]]:
        if not expected_value:
            return None
        for item in self.client.iter_records(table_id):
            fields = item.get("fields", {})
            if fields.get(field_name) == expected_value:
                return item
        return None

    def _field_datetime(self, value: Any) -> Optional[datetime]:
        if value in (None, "", []):
            return None
        if isinstance(value, (int, float)):
            timestamp = value / 1000 if value > 10_000_000_000 else value
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)
        if isinstance(value, str):
            if value.endswith("Z"):
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            try:
                timestamp = int(value)
            except ValueError:
                return None
            return datetime.fromtimestamp(timestamp / 1000 if timestamp > 10_000_000_000 else timestamp, tz=timezone.utc)
        return None

    def _latest_record_payload(
        self,
        *,
        table_id: str,
        datetime_fields: tuple[str, ...],
        fallback_fields: tuple[str, ...],
    ) -> Optional[Dict[str, Any]]:
        best_item: Optional[Dict[str, Any]] = None
        best_dt: Optional[datetime] = None

        for item in self.client.iter_records(table_id):
            fields = item.get("fields", {})
            candidate_dt = None
            for field_name in datetime_fields:
                candidate_dt = self._field_datetime(fields.get(field_name))
                if candidate_dt:
                    break
            if candidate_dt is None:
                if best_item is None:
                    best_item = item
                continue
            if best_dt is None or candidate_dt > best_dt:
                best_dt = candidate_dt
                best_item = item

        if not best_item:
            return None

        payload = {
            "record_id": best_item.get("record_id", ""),
            "fields": {},
        }
        fields = best_item.get("fields", {})
        for key in fallback_fields:
            payload["fields"][key] = fields.get(key)
        for key in datetime_fields:
            raw_value = fields.get(key)
            if raw_value is None:
                payload["fields"][key] = raw_value
                continue
            dt_value = self._field_datetime(raw_value)
            payload["fields"][key] = isoformat(dt_value) if dt_value else raw_value
        return payload


def dump_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)
