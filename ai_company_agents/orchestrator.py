"""Multi-agent orchestration helpers for the AI company operating model."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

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
    content_policy: Dict[str, Any] = field(default_factory=dict)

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
        payload.setdefault("content_policy", {})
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
            "xiaohongshu_ops": {
                "entry_module": "pending",
                "service_class": "pending",
                "supports": [
                    "xiaohongshu_growth_agent",
                    "growth_reporting_agent",
                ],
                "commands": [
                    "pending xiaohongshu auth",
                    "pending xiaohongshu note-sync",
                    "pending xiaohongshu report",
                ],
                "token_present": False,
                "config_present": False,
                "activation_gate": "xiaohongshu_channel_ready",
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
        if not self.agents["xiaohongshu_growth_agent"].enabled:
            blocked_items.append(
                {
                    "agent": "xiaohongshu_growth_agent",
                    "reason": "小红书运营Agent默认停用，等待小红书通道和接口方案明确后激活。",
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
                "summary": "内容增长中心当前统一汇总抖音、小红书预备架构、线索与系统状态，再交给总控Agent向你汇报。",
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
                "抖音运营Agent和小红书运营Agent都已预留，但保持停用直到各自通道准备完成。",
            ],
            "priority_actions": [
                "保持 lead_loop 作为前台线索接待和销售推进底座。",
                "让内容增长中心先汇总线索、成交和系统状态。",
                "抖音和小红书都通过各自独立命名、独立事件、独立来源接入，避免冲突。",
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

    def fixed_agent_tasks(self) -> Dict[str, Any]:
        return {
            "timezone": self.agents["executive_hub"].operating_rhythm.get("timezone", "Asia/Shanghai"),
            "agents": [
                {
                    "agent": "lead_intake_agent",
                    "task": "lead-intake-pulse",
                    "schedule": "08:50 daily",
                    "command": "python ai_company_cli.py run-fixed-task --task lead-intake-pulse",
                    "purpose": "Check the newest lead intake status before the day starts.",
                },
                {
                    "agent": "sales_conversion_agent",
                    "task": "sales-conversion-scan",
                    "schedule": "every 30 minutes from 09:00 to 21:00",
                    "command": "python ai_company_cli.py run-fixed-task --task sales-conversion-scan",
                    "purpose": "Scan overdue follow-ups and expose escalations for manual takeover.",
                },
                {
                    "agent": "delivery_ops_agent",
                    "task": "delivery-ops-sync",
                    "schedule": "10:00 daily",
                    "command": "python ai_company_cli.py run-fixed-task --task delivery-ops-sync",
                    "purpose": "Sync delivery workload and project readiness from the lead loop.",
                },
                {
                    "agent": "growth_reporting_agent",
                    "task": "growth-reporting-sync",
                    "schedule": "20:00 daily",
                    "command": "python ai_company_cli.py run-fixed-task --task growth-reporting-sync",
                    "purpose": "Publish a lead-loop snapshot into the production hub before the executive brief.",
                },
                {
                    "agent": "executive_hub",
                    "task": "executive-hub-brief",
                    "schedule": "09:00 offline, 20:30 live",
                    "commands": [
                        "python ai_company_cli.py run-fixed-task --task executive-hub-brief --offline",
                        "python ai_company_cli.py run-fixed-task --task executive-hub-brief",
                    ],
                    "purpose": "Publish founder-facing daily briefs from the single-interface hub.",
                },
            ],
        }

    def run_fixed_task(self, task_name: str, *, include_runtime: bool = True) -> Dict[str, Any]:
        if task_name == "lead-intake-pulse":
            service = LeadLoopService()
            return {
                "accepted": True,
                "task": task_name,
                "agent": "lead_intake_agent",
                "latest": service.latest_records(target="lead"),
            }
        if task_name == "sales-conversion-scan":
            service = LeadLoopService()
            return {
                "accepted": True,
                "task": task_name,
                "agent": "sales_conversion_agent",
                "scan": service.scan_overdue(),
            }
        if task_name == "delivery-ops-sync":
            return self.delivery_ops_snapshot()
        if task_name == "growth-reporting-sync":
            return self.publish_production_hub_snapshot(include_runtime=include_runtime)
        if task_name == "executive-hub-brief":
            return {
                "accepted": True,
                "task": task_name,
                "agent": "executive_hub",
                "brief": self.publish_founder_brief(include_runtime=include_runtime),
            }
        raise ValueError(f"unsupported fixed task: {task_name}")

    def delivery_ops_snapshot(self, *, service: Optional[LeadLoopService] = None) -> Dict[str, Any]:
        lead_service = service or LeadLoopService()
        latest = lead_service.latest_records(target="both")
        overdue = lead_service.scan_overdue()
        return {
            "accepted": True,
            "task": "delivery-ops-sync",
            "agent": "delivery_ops_agent",
            "latest": latest,
            "delivery_summary": {
                "open_followups": overdue.get("overdue_count", 0),
                "escalated_followups": overdue.get("escalated_count", 0),
                "projects_table_configured": bool(lead_service.tables.projects),
            },
            "next_action": "Use escalated follow-ups as the handoff queue for delivery and project kickoff.",
        }

    def production_hub_snapshot(
        self,
        *,
        include_runtime: bool = True,
        service: Optional[LeadLoopService] = None,
    ) -> Dict[str, Any]:
        lead_service = service or LeadLoopService()
        latest = lead_service.latest_records(target="both")
        overdue = lead_service.scan_overdue()
        daily_report = lead_service.daily_report()
        return {
            "accepted": True,
            "generated_at": self._today_label(),
            "hub": "growth_reporting_agent",
            "lead_loop": {
                "latest": latest,
                "overdue": overdue,
                "daily_report": daily_report,
            },
            "delivery_ops": self.delivery_ops_snapshot(service=lead_service),
            "founder_brief": self.founder_brief(include_runtime=include_runtime),
        }

    def publish_production_hub_snapshot(
        self,
        *,
        include_runtime: bool = True,
        service: Optional[LeadLoopService] = None,
    ) -> Dict[str, Any]:
        lead_service = service or LeadLoopService()
        snapshot = self.production_hub_snapshot(include_runtime=include_runtime, service=lead_service)
        if not lead_service.tables.contents and not lead_service.tables.knowledge:
            raise RuntimeError("missing FEISHU_CONTENTS_TABLE_ID and FEISHU_KNOWLEDGE_TABLE_ID")

        published: Dict[str, Any] = {
            "accepted": True,
            "task": "growth-reporting-sync",
            "agent": "growth_reporting_agent",
            "snapshot": snapshot,
            "published": {},
        }
        title = f"Production Hub Lead Loop {self._today_label()}"
        summary = self._render_production_hub_text(snapshot)
        owner_value = lead_service._owner_value()

        if lead_service.tables.contents:
            content_fields: Dict[str, Any] = {
                "内容ID": f"production_hub_{self._today_label().replace('-', '')}",
                "选题标题": title,
                "内容状态": "已复盘",
                "发布时间": self._bitable_now(),
                "复盘结论": summary,
            }
            if owner_value:
                content_fields["负责人"] = owner_value
            response = self._upsert_record_by_field(
                service=lead_service,
                table_id=lead_service.tables.contents,
                unique_field="内容ID",
                unique_value=content_fields["内容ID"],
                fields=content_fields,
            )
            record = ((response.get("data") or {}).get("record")) or {}
            published["published"]["contents"] = {
                "table": "内容表",
                "record_id": record.get("record_id", ""),
                "title": title,
            }

        if lead_service.tables.knowledge:
            knowledge_fields: Dict[str, Any] = {
                "知识ID": f"knowledge_production_hub_{self._today_label().replace('-', '')}",
                "标题": title,
                "知识类型": "复盘",
                "所属业务线": "销售",
                "当前状态": "启用",
                "最后更新时间": self._bitable_now(),
            }
            if owner_value:
                knowledge_fields["负责人"] = owner_value
            response = self._upsert_record_by_field(
                service=lead_service,
                table_id=lead_service.tables.knowledge,
                unique_field="知识ID",
                unique_value=knowledge_fields["知识ID"],
                fields=knowledge_fields,
            )
            record = ((response.get("data") or {}).get("record")) or {}
            published["published"]["knowledge"] = {
                "table": "知识索引表",
                "record_id": record.get("record_id", ""),
                "title": title,
            }

        return published

    def douyin_prep_spec(self) -> Dict[str, Any]:
        spec = self.agents["douyin_growth_agent"]
        return {
            "agent": spec.display_name,
            "enabled": spec.enabled,
            "activation_condition": spec.activation_condition,
            "report_to": spec.report_to,
            "ingestion_contract": spec.ingestion_contract,
            "content_policy": spec.content_policy,
            "recommended_flow": [
                "抖音评论/私信事件进入预接入层",
                "预接入层标准化字段",
                "识别有效线索后调用 LeadLoopService.ingest_message",
                "内容增长中心汇总抖音线索和内容数据",
                "总控Agent统一向创始人汇报",
            ],
        }

    def xiaohongshu_prep_spec(self) -> Dict[str, Any]:
        spec = self.agents["xiaohongshu_growth_agent"]
        return {
            "agent": spec.display_name,
            "enabled": spec.enabled,
            "activation_condition": spec.activation_condition,
            "report_to": spec.report_to,
            "ingestion_contract": spec.ingestion_contract,
            "content_policy": spec.content_policy,
            "recommended_flow": [
                "小红书评论/私信事件进入预接入层",
                "预接入层标准化字段",
                "识别有效线索后调用 LeadLoopService.ingest_message",
                "内容增长中心汇总小红书线索和内容数据",
                "总控Agent统一向创始人汇报",
            ],
        }

    def channel_isolation_rules(self) -> Dict[str, Any]:
        douyin = self.agents["douyin_growth_agent"].ingestion_contract
        xiaohongshu = self.agents["xiaohongshu_growth_agent"].ingestion_contract
        return {
            "douyin": douyin.get("isolation_rules", {}),
            "xiaohongshu": xiaohongshu.get("isolation_rules", {}),
            "principle": "不同平台必须使用独立 cron 前缀、独立事件前缀、独立来源渠道，不共享 session 和 event id 命名。",
        }

    def content_center_policy(self) -> Dict[str, Any]:
        center = self.agents["growth_reporting_agent"]
        douyin = self.agents["douyin_growth_agent"]
        xiaohongshu = self.agents["xiaohongshu_growth_agent"]
        return {
            "content_center": {
                "agent": center.display_name,
                "policy": center.content_policy,
            },
            "douyin_growth": {
                "agent": douyin.display_name,
                "policy": douyin.content_policy,
            },
            "xiaohongshu_growth": {
                "agent": xiaohongshu.display_name,
                "policy": xiaohongshu.content_policy,
            },
        }

    def content_center_sop_text(self) -> str:
        return (
            "抖音与小红书内容增长中心SOP\n\n"
            "一、定位\n"
            "内容增长中心负责持续产出真实、有转化价值的内容，把内容带来的评论、私信和咨询导入线索池，并每天向总控Agent汇报内容、线索和增长情况。\n\n"
            "二、内容生产流程\n"
            "1. 收集真实输入：当天客户问题、最近成交或丢单原因、项目复盘片段、创始人判断、近期热点与行业变化。\n"
            "2. 内容选题：AI先生成3到5个候选选题，人工只选最贴近业务、最容易讲真实内容的1到2个。\n"
            "3. 脚本初稿：AI生成脚本提纲和口播草稿，但不能直接发布。\n"
            "4. 人工重写：改成创始人口吻，补真实案例、真实时间、真实判断，删除套话和模板感表达。\n"
            "5. 发布前质检：确认真实性、自然度、可承接性、合规风险和转化价值。\n"
            "6. 发布与跟踪：记录发布时间、主题和目标，跟踪播放、互动、评论、私信，并把有效咨询导入线索池。\n"
            "7. 每日复盘：看哪些内容带来更多咨询，哪些只有播放没有转化，哪些表达更自然。\n\n"
            "三、平台隔离原则\n"
            "抖音和小红书必须使用独立的 cron 命名、事件类型、来源渠道和导入入口，统一汇报到内容增长中心，但不能共享平台 session、event id 规则或来源字段。\n\n"
            "四、角色分工\n"
            "AI负责选题发散、脚本初稿、标题备选、数据整理和评论初筛；人负责最终选题、最终脚本、发布审核、高价值回复、风险把关和真实性负责。\n\n"
            "五、内容选题优先级\n"
            "优先顺序是：真实客户高频问题、最近推进中的真实业务问题、最近成交或丢单原因、能讲出真实判断的行业观点、热点嫁接到业务上的内容。\n\n"
            "六、内容增长中心日报\n"
            "每天至少汇报：今日选题数、今日脚本数、已发布内容数、评论线索数、私信线索数、需要人工接管的高价值咨询、当天复盘结论。"
        )

    def human_review_checklist_text(self) -> str:
        return (
            "内容发布前人工质检清单\n\n"
            "一、真实性\n"
            "这条内容必须有真实业务来源，不能编造案例、编造结果、编造客户反馈。\n\n"
            "二、表达自然度\n"
            "确认这条内容是不是创始人本人真的会这样说，是否有明显AI套话、过度工整或没有信息量的表达。\n\n"
            "三、可承接性\n"
            "确认如果客户私信追问，团队能接住；确认内容不会把自己引到不想接的方向；确认对应服务和观点是真的能提供。\n\n"
            "四、风险与合规\n"
            "检查是否有夸大收益、效果承诺、敏感误导内容，是否涉及需要披露或标注的场景。\n\n"
            "五、转化价值\n"
            "确认这条内容吸引的是不是你想要的客户，以及它是为引流、信任还是转化服务。\n\n"
            "六、发布前最后确认\n"
            "标题自然、封面正常、口播顺、文案像人写的、评论区高频问题有准备。\n\n"
            "七、不发布条件\n"
            "明显像AI批量生成、没有真实信息量、有夸大承诺、有虚构案例、可能触发平台高风险、创始人自己都不会当面这样讲。"
        )

    def publish_content_playbooks(self) -> Dict[str, Any]:
        service = LeadLoopService()
        if not service.tables.contents:
            raise RuntimeError("missing FEISHU_CONTENTS_TABLE_ID")

        published = []
        for content_id, title, summary in [
            ("playbook_content_center_sop", "内容增长中心SOP", self.content_center_sop_text()),
            ("playbook_human_review_checklist", "内容发布前人工质检清单", self.human_review_checklist_text()),
        ]:
            fields: Dict[str, Any] = {
                "内容ID": content_id,
                "选题标题": title,
                "内容状态": "已复盘",
                "发布时间": self._bitable_now(),
                "复盘结论": summary,
            }
            owner_value = service._owner_value()
            if owner_value:
                fields["负责人"] = owner_value
            response = self._upsert_record_by_field(
                service=service,
                table_id=service.tables.contents,
                unique_field="内容ID",
                unique_value=content_id,
                fields=fields,
            )
            record = ((response.get("data") or {}).get("record")) or {}
            published.append(
                {
                    "title": title,
                    "record_id": record.get("record_id", ""),
                }
            )
        return {"accepted": True, "table": "内容表", "published": published}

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

        response = self._upsert_record_by_field(
            service=service,
            table_id=service.tables.contents,
            unique_field="内容ID",
            unique_value=fields["内容ID"],
            fields=fields,
        )
        record = ((response.get("data") or {}).get("record")) or {}
        return {
            "accepted": True,
            "table": "内容表",
            "record_id": record.get("record_id", ""),
            "title": title,
            "summary": summary,
        }

    def cleanup_known_duplicate_publications(self, duplicates: Dict[str, list[str]]) -> Dict[str, Any]:
        service = LeadLoopService()
        deleted: Dict[str, list[str]] = {}
        for table_name, record_ids in duplicates.items():
            table_id = {
                "contents": service.tables.contents,
                "knowledge": service.tables.knowledge,
            }.get(table_name, "")
            if not table_id:
                continue
            deleted[table_name] = []
            for record_id in record_ids:
                if not record_id:
                    continue
                service.client.delete_record(table_id, record_id)
                deleted[table_name].append(record_id)
        return {"accepted": True, "deleted": deleted}

    def _upsert_record_by_field(
        self,
        *,
        service: LeadLoopService,
        table_id: str,
        unique_field: str,
        unique_value: str,
        fields: Dict[str, Any],
    ) -> Dict[str, Any]:
        existing = service._find_record_by_field(table_id, unique_field, unique_value)
        if existing:
            return service._update_record(table_id, existing["record_id"], fields)
        return service._create_record(table_id, fields)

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
            "xiaohongshu_ops": {
                "enabled": self.agents["xiaohongshu_growth_agent"].enabled,
                "activation_condition": self.agents["xiaohongshu_growth_agent"].activation_condition,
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
        except Exception as exc:  # pragma: no cover
            lead_runtime = {
                "healthy": False,
                "error": str(exc),
            }

        entrypoints = self.reusable_entrypoints()
        douyin_entry = entrypoints["douyin_ops"]
        xhs_entry = entrypoints["xiaohongshu_ops"]
        return {
            "lead_loop": lead_runtime,
            "douyin_ops": {
                "enabled": self.agents["douyin_growth_agent"].enabled,
                "activation_condition": self.agents["douyin_growth_agent"].activation_condition,
                "token_present": douyin_entry["token_present"],
                "config_present": douyin_entry["config_present"],
            },
            "xiaohongshu_ops": {
                "enabled": self.agents["xiaohongshu_growth_agent"].enabled,
                "activation_condition": self.agents["xiaohongshu_growth_agent"].activation_condition,
                "token_present": xhs_entry["token_present"],
                "config_present": xhs_entry["config_present"],
            },
        }

    def _render_brief_text(self, brief: Dict[str, Any]) -> str:
        lines: List[str] = []
        lines.append(f"汇报对象：{brief['interface_agent']}")
        lines.append("")
        lines.append("一、今天概况")
        for item in brief.get("today_summary", []):
            lines.append(f"- {item}")
        lines.append("")
        lines.append("二、你今天最该盯的事")
        for item in brief.get("priority_actions", []):
            lines.append(f"- {item}")
        blocked_items = brief.get("blocked_items", [])
        if blocked_items:
            lines.append("")
            lines.append("三、当前卡点")
            for item in blocked_items:
                lines.append(f"- {item['agent']}: {item['reason']}")
        growth_updates = brief.get("growth_updates", [])
        if growth_updates:
            lines.append("")
            lines.append("四、增长侧更新")
            for item in growth_updates:
                lines.append(f"- {item['agent']}: {item['summary']}")
        delivery_updates = brief.get("delivery_updates", [])
        if delivery_updates:
            lines.append("")
            lines.append("五、交付侧更新")
            for item in delivery_updates:
                lines.append(f"- {item['agent']}: {item['summary']}")
        runtime = brief.get("runtime", {})
        lead_runtime = runtime.get("lead_loop", {})
        if lead_runtime:
            lines.append("")
            lines.append("六、实时数据")
            if lead_runtime.get("healthy") is True:
                lines.append(f"- 最新线索：{lead_runtime.get('latest_lead_id', '') or '无'}")
                lines.append(f"- 最新任务：{lead_runtime.get('latest_task_id', '') or '无'}")
                lines.append(f"- 超时任务：{lead_runtime.get('overdue_count', 0)}")
                lines.append(f"- 升级任务：{lead_runtime.get('escalated_count', 0)}")
            else:
                lines.append(f"- lead_loop: {lead_runtime.get('error', 'unknown error')}")
        return "\n".join(lines)

    def _render_production_hub_text(self, snapshot: Dict[str, Any]) -> str:
        lead_loop = snapshot.get("lead_loop", {})
        latest = lead_loop.get("latest", {})
        overdue = lead_loop.get("overdue", {})
        daily_report = lead_loop.get("daily_report", {})
        delivery_summary = ((snapshot.get("delivery_ops") or {}).get("delivery_summary")) or {}

        latest_lead = (((latest.get("lead") or {}).get("fields")) or {}).get("线索ID", "") or "none"
        latest_task = (((latest.get("task") or {}).get("fields")) or {}).get("任务ID", "") or "none"

        lines = [
            "Production hub snapshot",
            "",
            f"- Latest lead: {latest_lead}",
            f"- Latest task: {latest_task}",
            f"- Overdue follow-ups: {overdue.get('overdue_count', 0)}",
            f"- Escalated follow-ups: {overdue.get('escalated_count', 0)}",
            f"- Projects table configured: {delivery_summary.get('projects_table_configured', False)}",
            "",
            f"- Daily report loop: {daily_report.get('loop_name', '')}",
            f"- Generated at: {daily_report.get('generated_at', '')}",
            f"- Summary: {daily_report.get('summary', '')}",
        ]
        return "\n".join(lines)

    def _today_label(self) -> str:
        from datetime import datetime

        return datetime.now().strftime("%Y-%m-%d")

    def _bitable_now(self) -> int:
        from datetime import datetime

        return int(datetime.utcnow().timestamp() * 1000)
