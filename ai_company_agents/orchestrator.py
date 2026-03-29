"""Multi-agent orchestration helpers for the AI company operating model."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from lead_loop.feishu_client import FeishuOpenAPIClient
from lead_loop.service import LeadLoopService


@dataclass
class AgentSpec:
    """Static configuration for one agent in the operating model."""

    name: str
    display_name: str
    purpose: str
    enabled: bool = True
    owner: str = ""
    children: List[str] = field(default_factory=list)
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    triggers: List[str] = field(default_factory=list)
    report_to: str = ""
    activation_condition: str = ""
    reports_to_founder: bool = False
    output_sections: List[str] = field(default_factory=list)
    scoring_weights: Dict[str, int] = field(default_factory=dict)
    tiers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    auto_reply_policy: Dict[str, List[str]] = field(default_factory=dict)
    reporting_policy: Dict[str, Any] = field(default_factory=dict)
    daily_brief_template: Dict[str, Any] = field(default_factory=dict)
    operating_rhythm: Dict[str, Any] = field(default_factory=dict)
    ingestion_contract: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentSpec":
        payload = dict(data)
        payload.setdefault("enabled", True)
        payload.setdefault("owner", "")
        payload.setdefault("children", [])
        payload.setdefault("inputs", [])
        payload.setdefault("outputs", [])
        payload.setdefault("triggers", [])
        payload.setdefault("report_to", "")
        payload.setdefault("activation_condition", "")
        payload.setdefault("reports_to_founder", False)
        payload.setdefault("output_sections", [])
        payload.setdefault("scoring_weights", {})
        payload.setdefault("tiers", {})
        payload.setdefault("auto_reply_policy", {})
        payload.setdefault("reporting_policy", {})
        payload.setdefault("daily_brief_template", {})
        payload.setdefault("operating_rhythm", {})
        payload.setdefault("ingestion_contract", {})
        return cls(**payload)


class AICompanyOrchestrator:
    """One front-facing agent plus multiple backstage agents."""

    def __init__(self, config_path: Optional[str] = None) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        self.repo_root = repo_root
        self.config_path = Path(config_path) if config_path else repo_root / "ai_company_agent_rules.json"
        self.agents = self._load_agents()

    def _load_agents(self) -> Dict[str, AgentSpec]:
        raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        return {name: AgentSpec.from_dict(payload) for name, payload in raw.items()}

    def reusable_entrypoints(self) -> Dict[str, Any]:
        """Describe current modules we can wire into the operating model."""

        lead_loop_commands = [
            "python lead_loop_cli.py ingest-message --text ... --source ... --sender ...",
            "python lead_loop_cli.py scan",
            "python lead_loop_cli.py daily-report",
            "python lead_loop_cli.py latest --target both",
            "python lead_loop_cli.py validate-owner",
        ]
        douyin_commands = [
            "python main.py auth",
            "python main.py user",
            "python main.py videos",
            "python main.py stats",
            "python main.py hot",
            "python main.py script --topic ...",
            "python main.py report",
        ]
        douyin_token = self.repo_root / "douyin_token.json"
        douyin_config = self.repo_root / "config.json"

        return {
            "lead_loop": {
                "entry_module": "lead_loop_cli.py",
                "service_class": "lead_loop.service.LeadLoopService",
                "supports": [
                    "lead_intake_agent",
                    "sales_conversion_agent",
                    "delivery_ops_agent",
                    "growth_reporting_agent",
                ],
                "commands": lead_loop_commands,
            },
            "douyin_ops": {
                "entry_module": "main.py",
                "service_class": "main.DouyinOps",
                "supports": [
                    "douyin_growth_agent",
                    "growth_reporting_agent",
                ],
                "commands": douyin_commands,
                "token_present": douyin_token.exists(),
                "config_present": douyin_config.exists(),
                "activation_gate": "douyin_icp_ready",
            },
        }

    def agent_tree(self) -> Dict[str, Any]:
        hub = self.agents["executive_hub"]
        nodes = []
        for child_name in hub.children:
            child = self.agents[child_name]
            nodes.append(
                {
                    "name": child.name,
                    "display_name": child.display_name,
                    "enabled": child.enabled,
                    "report_to": child.report_to or hub.name,
                    "purpose": child.purpose,
                }
            )
        return {
            "interface_agent": hub.display_name,
            "interface_agent_name": hub.name,
            "founder_only_talks_to": hub.name,
            "children": nodes,
        }

    def founder_brief(self, include_runtime: bool = True) -> Dict[str, Any]:
        """Build the single daily brief that the founder sees."""

        entrypoints = self.reusable_entrypoints()
        runtime = self._runtime_snapshot() if include_runtime else self._offline_runtime_snapshot()
        blocked_items = []
        if not self.agents["douyin_growth_agent"].enabled:
            blocked_items.append(
                {
                    "agent": "douyin_growth_agent",
                    "reason": "抖音运营Agent默认停用，等待 ICP 备案完成后激活。",
                }
            )
        if runtime["lead_loop"].get("healthy") is not True:
            blocked_items.append(
                {
                    "agent": "lead_intake_agent",
                    "reason": runtime["lead_loop"].get("error", "lead_loop runtime unavailable"),
                }
            )

        growth_updates = [
            {
                "agent": "growth_reporting_agent",
                "summary": "内容增长中心当前汇总线索、跟进和系统状态；抖音数据通道待备案后接入。",
            }
        ]
        if runtime["lead_loop"].get("latest_lead_id"):
            growth_updates.append(
                {
                    "agent": "lead_intake_agent",
                    "summary": f"最近线索 {runtime['lead_loop']['latest_lead_id']} 已进入线索池。",
                }
            )

        return {
            "interface_agent": self.agents["executive_hub"].display_name,
            "founder_only_talks_to": self.agents["executive_hub"].name,
            "today_summary": [
                "总控对接Agent统一向你汇报，后台 agents 继续分工执行。",
                "当前先复用 lead_loop 做接待、销售、交付和日报骨架。",
                "抖音运营Agent已预留，但保持停用直到抖音 ICP 备案完成。",
            ],
            "priority_actions": [
                "保持 lead_loop 作为前台线索接待和销售推进底座。",
                "让内容增长中心先汇总线索、成交和系统状态。",
                "备案完成后，把抖音选题、脚本、私信/评论线索识别挂到内容增长中心。",
            ],
            "blocked_items": blocked_items,
            "growth_updates": growth_updates,
            "delivery_updates": [
                {
                    "agent": "delivery_ops_agent",
                    "summary": "成交后项目任务可继续复用 lead_loop 的任务/状态写入逻辑。",
                }
            ],
            "entrypoints": entrypoints,
            "runtime": runtime,
        }

    def sales_playbook(self) -> Dict[str, Any]:
        sales = self.agents["sales_conversion_agent"]
        return {
            "agent": sales.display_name,
            "purpose": sales.purpose,
            "scoring_weights": sales.scoring_weights,
            "tiers": sales.tiers,
            "auto_reply_policy": sales.auto_reply_policy,
        }

    def operating_rhythm(self) -> Dict[str, Any]:
        hub = self.agents["executive_hub"]
        return {
            "interface_agent": hub.display_name,
            "timezone": hub.operating_rhythm.get("timezone", "Asia/Shanghai"),
            "checkpoints": [
                {
                    "name": "morning_brief",
                    "time": hub.operating_rhythm.get("morning_brief_time", "09:00"),
                    "action": "publish founder brief",
                    "command": "python ai_company_cli.py publish-brief --offline",
                },
                {
                    "name": "noon_checkpoint",
                    "time": hub.operating_rhythm.get("noon_checkpoint_time", "13:00"),
                    "action": "review sales/playbook and blocked items",
                    "command": "python ai_company_cli.py brief",
                },
                {
                    "name": "evening_brief",
                    "time": hub.operating_rhythm.get("evening_brief_time", "20:30"),
                    "action": "publish live founder brief",
                    "command": "python ai_company_cli.py publish-brief",
                },
            ],
        }

    def douyin_prep_spec(self) -> Dict[str, Any]:
        spec = self.agents["douyin_growth_agent"]
        return {
            "agent": spec.display_name,
            "enabled": spec.enabled,
            "activation_condition": spec.activation_condition,
            "report_to": spec.report_to,
            "ingestion_contract": spec.ingestion_contract,
            "recommended_flow": [
                "抖音评论/私信事件进入预接入层",
                "预接入层标准化字段",
                "识别有效线索后调用 LeadLoopService.ingest_message",
                "内容增长中心汇总抖音线索和内容数据",
                "总控Agent统一向创始人汇报",
            ],
        }

    def publish_founder_brief(self, include_runtime: bool = True) -> Dict[str, Any]:
        """Publish the executive brief into the Feishu contents table."""

        service = LeadLoopService()
        if not service.tables.contents:
            raise RuntimeError("missing FEISHU_CONTENTS_TABLE_ID")

        brief = self.founder_brief(include_runtime=include_runtime)
        reporting = self.agents["growth_reporting_agent"].reporting_policy
        title_prefix = reporting.get("brief_title_prefix", "总控Agent日报")
        title = f"{title_prefix} {self._today_label()}"
        summary = self._render_brief_text(brief)
        fields: Dict[str, Any] = {
            "内容ID": f"brief_{self._today_label().replace('-', '')}",
            "选题标题": title,
            "内容状态": "已复盘",
            "发布时间": self._bitable_now(),
            "复盘结论": summary,
        }
        owner_value = service._owner_value()
        if owner_value:
            fields["负责人"] = owner_value

        response = service._create_record(service.tables.contents, fields)
        record = ((response.get("data") or {}).get("record")) or {}
        return {
            "accepted": True,
            "table": "内容表",
            "record_id": record.get("record_id", ""),
            "title": title,
            "summary": summary,
        }

    def _offline_runtime_snapshot(self) -> Dict[str, Any]:
        return {
            "lead_loop": {
                "healthy": None,
                "mode": "offline",
                "error": "runtime check skipped",
            },
            "douyin_ops": {
                "enabled": self.agents["douyin_growth_agent"].enabled,
                "activation_condition": self.agents["douyin_growth_agent"].activation_condition,
            },
        }

    def _runtime_snapshot(self) -> Dict[str, Any]:
        lead_runtime: Dict[str, Any]
        try:
            service = LeadLoopService()
            latest = service.latest_records(target="both")
            overdue = service.scan_overdue()
            lead_runtime = {
                "healthy": True,
                "latest_lead_id": (((latest.get("lead") or {}).get("fields")) or {}).get("线索ID", ""),
                "latest_task_id": (((latest.get("task") or {}).get("fields")) or {}).get("任务ID", ""),
                "overdue_count": overdue.get("overdue_count", 0),
                "escalated_count": overdue.get("escalated_count", 0),
            }
        except Exception as exc:  # pragma: no cover - guarded by tests with include_runtime=False
            lead_runtime = {
                "healthy": False,
                "error": str(exc),
            }

        douyin_entry = self.reusable_entrypoints()["douyin_ops"]
        return {
            "lead_loop": lead_runtime,
            "douyin_ops": {
                "enabled": self.agents["douyin_growth_agent"].enabled,
                "activation_condition": self.agents["douyin_growth_agent"].activation_condition,
                "token_present": douyin_entry["token_present"],
                "config_present": douyin_entry["config_present"],
            },
        }

    def _render_brief_text(self, brief: Dict[str, Any]) -> str:
        lines: List[str] = []
        lines.append(f"汇报对象：{brief['interface_agent']}")
        lines.append("")
        lines.append("今日摘要：")
        for item in brief.get("today_summary", []):
            lines.append(f"- {item}")
        lines.append("")
        lines.append("优先动作：")
        for item in brief.get("priority_actions", []):
            lines.append(f"- {item}")
        blocked_items = brief.get("blocked_items", [])
        if blocked_items:
            lines.append("")
            lines.append("当前阻塞：")
            for item in blocked_items:
                lines.append(f"- {item['agent']}: {item['reason']}")
        growth_updates = brief.get("growth_updates", [])
        if growth_updates:
            lines.append("")
            lines.append("增长更新：")
            for item in growth_updates:
                lines.append(f"- {item['agent']}: {item['summary']}")
        delivery_updates = brief.get("delivery_updates", [])
        if delivery_updates:
            lines.append("")
            lines.append("交付更新：")
            for item in delivery_updates:
                lines.append(f"- {item['agent']}: {item['summary']}")
        runtime = brief.get("runtime", {})
        lead_runtime = runtime.get("lead_loop", {})
        if lead_runtime:
            lines.append("")
            lines.append("实时状态：")
            if lead_runtime.get("healthy") is True:
                lines.append(f"- 最新线索: {lead_runtime.get('latest_lead_id', '') or '无'}")
                lines.append(f"- 最新任务: {lead_runtime.get('latest_task_id', '') or '无'}")
                lines.append(f"- 超时任务: {lead_runtime.get('overdue_count', 0)}")
                lines.append(f"- 升级任务: {lead_runtime.get('escalated_count', 0)}")
            else:
                lines.append(f"- lead_loop: {lead_runtime.get('error', 'unknown error')}")
        return "\n".join(lines)

    def _today_label(self) -> str:
        from datetime import datetime

        return datetime.now().strftime("%Y-%m-%d")

    def _bitable_now(self) -> int:
        from datetime import datetime

        return int(datetime.utcnow().timestamp() * 1000)
