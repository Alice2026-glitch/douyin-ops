"""Tests for the AI company multi-agent skeleton."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_company_agents import (
    AICompanyOrchestrator,
    build_growth_center_report,
    classify_request,
    ingest_xiaohongshu_event,
    normalize_comment_event,
    normalize_dm_event,
    preview_route,
    normalize_xiaohongshu_comment_event,
    normalize_xiaohongshu_dm_event,
)
from ai_company_agents.cron_tools import apply_launcher, default_root_config, merge_job_files
from ai_company_agents.douyin_prep import load_json_file, load_json_payload, unwrap_webhook_payload
from task_state_store import create_task
from task_state_store import _rebuild_index
from scripts.codex_task_runner import _dedupe_paths
from scripts.codex_task_runner import _runtime_env, RUNTIME_CODEX_HOME
from scripts.codex_task_runner import _extract_json_object, QWEN_FALLBACK_MODEL
from scripts.codex_task_runner import _collect_local_file_context
from scripts.openclaw_main_bridge import finalize_task_for_reply
from scripts.feishu_task_entry import build_task_result
from scripts.feishu_task_reply import build_reply_result


class AICompanyOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.orchestrator = AICompanyOrchestrator()

    def test_loads_interface_agent(self) -> None:
        tree = self.orchestrator.agent_tree()
        self.assertEqual(tree["interface_agent_name"], "executive_hub")
        self.assertEqual(tree["founder_only_talks_to"], "executive_hub")

    def test_reusable_entrypoints_include_lead_loop_and_douyin(self) -> None:
        entrypoints = self.orchestrator.reusable_entrypoints()
        self.assertIn("lead_loop", entrypoints)
        self.assertIn("douyin_ops", entrypoints)
        self.assertIn("xiaohongshu_ops", entrypoints)
        self.assertIn("python lead_loop_cli.py scan", entrypoints["lead_loop"]["commands"])
        self.assertEqual(entrypoints["douyin_ops"]["activation_gate"], "douyin_icp_ready")
        self.assertEqual(entrypoints["xiaohongshu_ops"]["activation_gate"], "xiaohongshu_channel_ready")

    def test_founder_brief_offline_keeps_growth_channels_blocked(self) -> None:
        brief = self.orchestrator.founder_brief(include_runtime=False)
        self.assertEqual(brief["founder_only_talks_to"], "executive_hub")
        blocked_agents = [item["agent"] for item in brief["blocked_items"]]
        self.assertIn("douyin_growth_agent", blocked_agents)
        self.assertIn("xiaohongshu_growth_agent", blocked_agents)
        self.assertEqual(brief["runtime"]["lead_loop"]["mode"], "offline")

    def test_sales_playbook_exposes_scoring_and_manual_takeover_rules(self) -> None:
        playbook = self.orchestrator.sales_playbook()
        self.assertEqual(playbook["scoring_weights"]["pain_clarity"], 30)
        self.assertIn("pricing", playbook["auto_reply_policy"]["manual_takeover"])

    def test_operating_rhythm_contains_morning_and_evening_briefs(self) -> None:
        rhythm = self.orchestrator.operating_rhythm()
        checkpoint_names = [item["name"] for item in rhythm["checkpoints"]]
        self.assertIn("morning_brief", checkpoint_names)
        self.assertIn("evening_brief", checkpoint_names)

    def test_fixed_tasks_cover_five_active_agents(self) -> None:
        fixed = self.orchestrator.fixed_agent_tasks()
        agents = [item["agent"] for item in fixed["agents"]]
        self.assertEqual(len(agents), 5)
        self.assertIn("lead_intake_agent", agents)
        self.assertIn("sales_conversion_agent", agents)
        self.assertIn("delivery_ops_agent", agents)
        self.assertIn("growth_reporting_agent", agents)
        self.assertIn("executive_hub", agents)

    def test_health_protocol_exposes_required_fields(self) -> None:
        protocol = self.orchestrator.health_protocol()
        self.assertEqual(protocol["meta"]["version"], "v1")
        self.assertIn("role_id", protocol["required_fields"])
        self.assertIn("normal", protocol["status_rules"])

    def test_health_check_snapshot_marks_missing_and_manual_roles(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            state = root / ".openclaw_vanilla"
            (state / "agents" / "main" / "agent").mkdir(parents=True)
            (state / "agents" / "video" / "agent").mkdir(parents=True)
            (state / "agents" / "trading" / "agent").mkdir(parents=True)
            (state / "agents" / "testing" / "agent").mkdir(parents=True)
            (state / "workspace").mkdir(parents=True)
            (state / "workspace" / "video_ops").mkdir()
            (state / "workspace" / "trading_ops").mkdir()
            (state / "workspace" / "manager").mkdir()
            config_path = state / "openclaw.json"
            config_path.write_text(
                json.dumps(
                    {
                        "agents": {
                            "list": [
                                {"id": "main", "workspace": str(state / "workspace")},
                                {"id": "video", "workspace": str(state / "workspace" / "video_ops")},
                                {"id": "trading", "workspace": str(state / "workspace" / "trading_ops")},
                                {"id": "testing", "workspace": str(state / "workspace" / "manager")},
                                {"id": "cloud", "workspace": str(state / "workspace" / "cloud_ops")}
                            ]
                        },
                        "bindings": [
                            {"agentId": "main", "match": {"accountId": "production"}},
                            {"agentId": "video", "match": {"accountId": "video"}},
                            {"agentId": "trading", "match": {"accountId": "research"}},
                            {"agentId": "testing", "match": {"accountId": "testing"}}
                        ]
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            snapshot = self.orchestrator.health_check_snapshot(openclaw_config_path=str(config_path))

        roles = {item["role_id"]: item for item in snapshot["roles"]}
        self.assertEqual(roles["production_hub"]["status"], "normal")
        self.assertEqual(roles["cloud_node"]["status"], "degraded")
        self.assertEqual(roles["public_sentinel"]["status"], "manual_review")

    def test_douyin_prep_spec_exposes_ingestion_contract(self) -> None:
        spec = self.orchestrator.douyin_prep_spec()
        self.assertEqual(spec["activation_condition"], "douyin_icp_ready")
        self.assertIn("comment_event_fields", spec["ingestion_contract"])

    def test_xiaohongshu_prep_spec_exposes_ingestion_contract(self) -> None:
        spec = self.orchestrator.xiaohongshu_prep_spec()
        self.assertEqual(spec["activation_condition"], "xiaohongshu_channel_ready")
        self.assertEqual(spec["ingestion_contract"]["platform"], "xiaohongshu")

    def test_channel_isolation_rules_keep_platform_prefixes_separate(self) -> None:
        rules = self.orchestrator.channel_isolation_rules()
        self.assertEqual(rules["douyin"]["cron_prefix"], "douyin-")
        self.assertEqual(rules["xiaohongshu"]["cron_prefix"], "xiaohongshu-")
        self.assertEqual(rules["douyin"]["event_prefix"], "douyin_")
        self.assertEqual(rules["xiaohongshu"]["event_prefix"], "xiaohongshu_")

    def test_content_center_policy_exposes_human_review_rules(self) -> None:
        policy = self.orchestrator.content_center_policy()
        self.assertIn("AI负责提效", policy["content_center"]["policy"]["principle"])
        self.assertIn("明显像AI批量生成", policy["douyin_growth"]["policy"]["do_not_publish_if"])
        self.assertIn("真实经验支撑", "".join(policy["xiaohongshu_growth"]["policy"]["do_not_publish_if"]))

    def test_content_playbook_texts_include_expected_sections(self) -> None:
        sop = self.orchestrator.content_center_sop_text()
        checklist = self.orchestrator.human_review_checklist_text()
        self.assertIn("内容生产流程", sop)
        self.assertIn("平台隔离原则", sop)
        self.assertIn("不发布条件", checklist)
        self.assertIn("你今天最该盯的事", self.orchestrator._render_brief_text(self.orchestrator.founder_brief(include_runtime=False)))

    def test_publish_founder_brief_uses_contents_table(self) -> None:
        class FakeService:
            def __init__(self) -> None:
                self.tables = type("Tables", (), {"contents": "tbl_contents"})()
                self.updated = []

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _create_record(self, table_id, fields):
                self.table_id = table_id
                self.fields = fields
                return {"data": {"record": {"record_id": "rec_brief_1"}}}

            def _find_record_by_field(self, table_id, field_name, expected_value):
                return None

            def _update_record(self, table_id, record_id, fields):
                self.updated.append((table_id, record_id, fields))
                return {"data": {"record": {"record_id": record_id}}}

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.publish_founder_brief(include_runtime=False)

        self.assertTrue(result["accepted"])
        self.assertEqual(result["table"], "内容表")
        self.assertEqual(result["record_id"], "rec_brief_1")
        self.assertEqual(fake_service.table_id, "tbl_contents")
        self.assertIn("总控Agent日报", fake_service.fields["选题标题"])
        self.assertEqual(fake_service.fields["内容状态"], "已复盘")
        self.assertIn("负责人", fake_service.fields)

    def test_publish_content_playbooks_uses_contents_table(self) -> None:
        class FakeService:
            def __init__(self) -> None:
                self.tables = type("Tables", (), {"contents": "tbl_contents"})()
                self.calls = []
                self.updated = []

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _create_record(self, table_id, fields):
                self.calls.append((table_id, fields))
                return {"data": {"record": {"record_id": f"rec_{len(self.calls)}"}}}

            def _find_record_by_field(self, table_id, field_name, expected_value):
                return None

            def _update_record(self, table_id, record_id, fields):
                self.updated.append((table_id, record_id, fields))
                return {"data": {"record": {"record_id": record_id}}}

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.publish_content_playbooks()

        self.assertTrue(result["accepted"])
        self.assertEqual(len(result["published"]), 2)
        self.assertEqual(len(fake_service.calls), 2)

    def test_publish_production_hub_snapshot_writes_contents_and_knowledge(self) -> None:
        class FakeService:
            def __init__(self) -> None:
                self.tables = type(
                    "Tables",
                    (),
                    {
                        "contents": "tbl_contents",
                        "knowledge": "tbl_knowledge",
                        "projects": "tbl_projects",
                    },
                )()
                self.calls = []
                self.updated = []

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _create_record(self, table_id, fields):
                self.calls.append((table_id, fields))
                return {"data": {"record": {"record_id": f"rec_{len(self.calls)}"}}}

            def _find_record_by_field(self, table_id, field_name, expected_value):
                return None

            def _update_record(self, table_id, record_id, fields):
                self.updated.append((table_id, record_id, fields))
                return {"data": {"record": {"record_id": record_id}}}

            def latest_records(self, target="both"):
                return {
                    "lead": {"fields": {"线索ID": "lead_001"}},
                    "task": {"fields": {"任务ID": "task_001"}},
                }

            def scan_overdue(self):
                return {"overdue_count": 1, "escalated_count": 1}

            def daily_report(self):
                return {
                    "loop_name": "lead_followup_loop",
                    "generated_at": "2026-03-30T12:00:00Z",
                    "summary": "lead loop ok",
                }

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.publish_production_hub_snapshot(include_runtime=False)

        self.assertTrue(result["accepted"])
        self.assertIn("contents", result["published"])
        self.assertIn("knowledge", result["published"])
        self.assertEqual(len(fake_service.calls), 2)

    def test_run_fixed_task_growth_reporting_uses_production_hub(self) -> None:
        with patch.object(self.orchestrator, "publish_production_hub_snapshot", return_value={"accepted": True, "task": "growth-reporting-sync"}) as mocked:
            result = self.orchestrator.run_fixed_task("growth-reporting-sync", include_runtime=False)
        self.assertTrue(result["accepted"])
        mocked.assert_called_once()

    def test_upsert_founder_brief_updates_existing_same_day_record(self) -> None:
        class FakeService:
            def __init__(self) -> None:
                self.tables = type("Tables", (), {"contents": "tbl_contents"})()
                self.updated = []

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _find_record_by_field(self, table_id, field_name, expected_value):
                return {"record_id": "rec_existing"}

            def _update_record(self, table_id, record_id, fields):
                self.updated.append((table_id, record_id, fields))
                return {"data": {"record": {"record_id": record_id}}}

            def _create_record(self, table_id, fields):
                raise AssertionError("should update existing brief instead of creating")

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.publish_founder_brief(include_runtime=False)

        self.assertEqual(result["record_id"], "rec_existing")
        self.assertEqual(len(fake_service.updated), 1)

    def test_cleanup_known_duplicate_publications_deletes_given_record_ids(self) -> None:
        class FakeClient:
            def __init__(self) -> None:
                self.deleted = []

            def delete_record(self, table_id, record_id):
                self.deleted.append((table_id, record_id))
                return {"code": 0}

        class FakeService:
            def __init__(self) -> None:
                self.tables = type("Tables", (), {"contents": "tbl_contents", "knowledge": "tbl_knowledge"})()
                self.client = FakeClient()

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.cleanup_known_duplicate_publications(
                {"contents": ["rec_a"], "knowledge": ["rec_b"]}
            )

        self.assertTrue(result["accepted"])
        self.assertEqual(fake_service.client.deleted, [("tbl_contents", "rec_a"), ("tbl_knowledge", "rec_b")])


class ChannelPrepTests(unittest.TestCase):
    def test_normalize_comment_event(self) -> None:
        event = normalize_comment_event(
            {
                "comment_id": "cmt_001",
                "content": "想咨询一下报价",
                "nickname": "抖音用户A",
            }
        )
        self.assertEqual(event.platform, "douyin")
        self.assertEqual(event.event_type, "douyin_comment_lead")
        self.assertEqual(event.source_channel, "抖音评论")
        self.assertEqual(event.sender_name, "抖音用户A")

    def test_normalize_dm_event(self) -> None:
        event = normalize_dm_event(
            {
                "conversation_id": "dm_001",
                "content": "可以介绍下方案吗",
                "nickname": "抖音用户B",
            }
        )
        self.assertEqual(event.platform, "douyin")
        self.assertEqual(event.event_type, "douyin_dm_lead")
        self.assertEqual(event.source_channel, "抖音私信")

    def test_normalize_xiaohongshu_comment_event(self) -> None:
        event = normalize_xiaohongshu_comment_event(
            {
                "comment_id": "xhs_cmt_001",
                "content": "想了解一下怎么合作",
                "nickname": "小红书用户A",
            }
        )
        self.assertEqual(event.platform, "xiaohongshu")
        self.assertEqual(event.event_type, "xiaohongshu_comment_lead")
        self.assertEqual(event.source_channel, "小红书评论")
        self.assertEqual(event.sender_name, "小红书用户A")

    def test_normalize_xiaohongshu_dm_event(self) -> None:
        event = normalize_xiaohongshu_dm_event(
            {
                "conversation_id": "xhs_dm_001",
                "content": "方便发下介绍吗",
                "nickname": "小红书用户B",
            }
        )
        self.assertEqual(event.platform, "xiaohongshu")
        self.assertEqual(event.event_type, "xiaohongshu_dm_lead")
        self.assertEqual(event.source_channel, "小红书私信")

    def test_ingest_xiaohongshu_event_passes_channel_specific_source(self) -> None:
        class FakeService:
            def ingest_message(self, text, source_channel, sender_name):
                self.text = text
                self.source_channel = source_channel
                self.sender_name = sender_name
                return {"accepted": True, "lead_id": "lead_xhs_001"}

        service = FakeService()
        result = ingest_xiaohongshu_event(
            "comment",
            {
                "comment_id": "xhs_cmt_009",
                "content": "想聊合作",
                "nickname": "小红书用户C",
            },
            service=service,
        )
        self.assertTrue(result["accepted"])
        self.assertEqual(service.source_channel, "小红书评论")
        self.assertEqual(result["normalized"]["platform"], "xiaohongshu")

    def test_growth_center_report_template(self) -> None:
        report = build_growth_center_report(
            date_label="2026-03-29",
            topic_count=3,
            script_count=2,
            comment_leads=5,
            dm_leads=1,
            notes="备案未完成",
        )
        self.assertIn("评论线索数：5", report)
        self.assertIn("备注：", report)

    def test_load_json_payload_accepts_object(self) -> None:
        payload = load_json_payload('{"event_id":"evt_1","content":"hello"}')
        self.assertEqual(payload["event_id"], "evt_1")

    def test_load_json_file_accepts_object(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            payload_path = Path(temp_dir) / "comment.json"
            payload_path.write_text(json.dumps({"event_id": "evt_file", "content": "from file"}, ensure_ascii=False), encoding="utf-8")
            payload = load_json_file(str(payload_path))
        self.assertEqual(payload["event_id"], "evt_file")

    def test_unwrap_webhook_payload_prefers_event_data_payload(self) -> None:
        payload = unwrap_webhook_payload({"event": {"event_id": "evt_inner"}})
        self.assertEqual(payload["event_id"], "evt_inner")
        fallback = unwrap_webhook_payload({"event_id": "evt_root"})
        self.assertEqual(fallback["event_id"], "evt_root")


class CronToolsTests(unittest.TestCase):
    def test_merge_job_files_keeps_existing_and_incoming_jobs(self) -> None:
        merged = merge_job_files("cron_jobs.json", "ai_company_cron_jobs.json")
        names = [job["name"] for job in merged["jobs"]]
        self.assertIn("douyin-hot-spot-monitor", names)
        self.assertIn("ai-company-morning-brief", names)
        self.assertIn("ai-company-growth-reporting-sync", names)
        self.assertEqual(merged["merged_count"], 8)

    def test_apply_launcher_rewrites_payload_text(self) -> None:
        jobs = apply_launcher(
            [
                {
                    "name": "douyin-hot-spot-monitor",
                    "payload": {"kind": "systemEvent", "text": "python main.py hot --push"},
                }
            ]
        )
        self.assertIn("run_openclaw_job.ps1", jobs[0]["payload"]["text"])
        self.assertIn("douyin-hot-spot-monitor", jobs[0]["payload"]["text"])

    def test_default_root_config_contains_known_roots(self) -> None:
        roots = default_root_config()
        self.assertEqual(roots["repo_eval_root"], "E:\\AI\\codex\\repo_eval")
        self.assertEqual(roots["douyin_ops_root"], "E:\\Agent1\\douyin_ops")


class TaskRouterTests(unittest.TestCase):
    def test_classify_request_routes_code_work_to_codex(self) -> None:
        route = classify_request("让 Codex 在本地修复这个配置并验证")
        self.assertEqual(route.domain, "codex_execution")
        self.assertEqual(route.executor, "codex")

    def test_preview_route_routes_growth_work_to_growth_center(self) -> None:
        route = preview_route("生成今天的抖音内容复盘日报")
        self.assertEqual(route["domain"], "growth_center")
        self.assertEqual(route["executor"], "main")


class TaskStateStoreTests(unittest.TestCase):
    def test_create_task_generates_unique_ids(self) -> None:
        first = create_task(
            goal="test task one",
            source="test",
            requester="tester",
            channel_account="sandbox",
        )
        second = create_task(
            goal="test task two",
            source="test",
            requester="tester",
            channel_account="sandbox",
        )
        self.assertNotEqual(first["task_id"], second["task_id"])

    def test_rebuild_index_returns_task_list(self) -> None:
        rebuilt = _rebuild_index()
        self.assertIn("tasks", rebuilt)


class CodexTaskRunnerTests(unittest.TestCase):
    def test_dedupe_paths_keeps_order(self) -> None:
        values = ["a.json", "a.json", "b.json", "", "b.json", "c.json"]
        self.assertEqual(_dedupe_paths(values), ["a.json", "b.json", "c.json"])

    def test_runtime_env_uses_isolated_codex_home(self) -> None:
        env = _runtime_env()
        self.assertEqual(env["CODEX_HOME"], str(RUNTIME_CODEX_HOME))

    def test_extract_json_object_handles_fenced_json(self) -> None:
        payload = _extract_json_object("```json\n{\"result_summary\":\"ok\",\"artifacts\":[],\"risks\":[],\"next_action\":\"none\"}\n```")
        self.assertEqual(payload["result_summary"], "ok")

    def test_qwen_fallback_model_is_configured(self) -> None:
        self.assertEqual(QWEN_FALLBACK_MODEL, "qwen3.5-plus")

    def test_collect_local_file_context_reads_existing_file(self) -> None:
        context = _collect_local_file_context("read E:\\AI\\codex\\repo_eval\\README.md please")
        self.assertIn("Local file context from", context)


class OpenClawMainBridgeTests(unittest.TestCase):
    def test_identity_profiles_cover_all_feishu_accounts_without_legacy_nickname(self) -> None:
        from scripts.feishu_task_entry import IDENTITY_PROFILES

        self.assertEqual(set(IDENTITY_PROFILES), {"production", "video", "research", "testing"})
        for profile in IDENTITY_PROFILES.values():
            self.assertNotIn("灏忚秴", profile["name"])
            self.assertNotIn("灏忚秴", profile["responsibility"])

    def test_identity_query_short_circuits_to_production_profile(self) -> None:
        result = build_task_result(
            {
                "text": "请先只回答两行：你的名称是什么，你负责什么",
                "source": "feishu_group_mention",
                "requester": "founder",
                "channel_account": "production",
            }
        )
        self.assertEqual(result["route"]["domain"], "identity_guardrail")
        markdown = build_reply_result(result, send=False)["markdown"]
        self.assertIn("我的名称：边氏AI-生产中枢", markdown)
        self.assertIn("我负责：统筹销售、内容、交付与任务推进", markdown)
        self.assertNotIn("小超", markdown)

    def test_identity_query_short_circuits_to_video_profile(self) -> None:
        result = build_task_result(
            {
                "text": "你的名称是什么，你负责什么",
                "source": "feishu_group_mention",
                "requester": "founder",
                "channel_account": "video",
            }
        )
        markdown = build_reply_result(result, send=False)["markdown"]
        self.assertIn("我的名称：边氏AI-内容增长中心", markdown)
        self.assertIn("我负责：选题、脚本、发布计划、内容复盘", markdown)

    def test_identity_query_short_circuits_to_research_profile(self) -> None:
        result = build_task_result(
            {
                "text": "浣犵殑鍚嶇О鏄粈涔堬紝浣犺礋璐ｄ粈涔?",
                "source": "feishu_group_mention",
                "requester": "founder",
                "channel_account": "research",
            }
        )
        markdown = build_reply_result(result, send=False)["markdown"]
        self.assertIn("鎴戠殑鍚嶇О锛氳竟姘廇I-浜ゆ槗鐮旂┒涓績", markdown)
        self.assertIn("鐮旂┒", markdown)
        self.assertNotIn("灏忚秴", markdown)

    def test_identity_query_short_circuits_to_testing_profile(self) -> None:
        result = build_task_result(
            {
                "text": "浣犵殑鍚嶇О鏄粈涔堬紝浣犺礋璐ｄ粈涔?",
                "source": "feishu_group_mention",
                "requester": "founder",
                "channel_account": "testing",
            }
        )
        markdown = build_reply_result(result, send=False)["markdown"]
        self.assertIn("鎴戠殑鍚嶇О锛氳竟姘廇I-娴嬭瘯涓灑", markdown)
        self.assertIn("娴嬭瘯", markdown)
        self.assertNotIn("灏忚秴", markdown)

    def test_finalize_task_for_reply_marks_writeback_without_send(self) -> None:
        task = create_task(
            goal="bridge preview task",
            source="test",
            requester="tester",
            channel_account="sandbox",
        )
        task_result = {
            "task": task,
            "feishu_reply_preview": {
                "summary": "preview only",
            },
        }
        reply_result = {
            "payload": {
                "summary": "preview only",
            },
            "sent": False,
        }
        updated = finalize_task_for_reply(task_result, reply_result, send_requested=False)
        self.assertEqual(updated["task"]["status"], "writeback")
        self.assertEqual(updated["task"]["executor"], "main")

    def test_finalize_task_for_reply_marks_done_after_send(self) -> None:
        task = create_task(
            goal="bridge sent task",
            source="test",
            requester="tester",
            channel_account="sandbox",
        )
        task_result = {
            "task": task,
            "feishu_reply_preview": {
                "summary": "sent summary",
            },
        }
        reply_result = {
            "payload": {
                "summary": "sent summary",
            },
            "sent": True,
        }
        updated = finalize_task_for_reply(task_result, reply_result, send_requested=True)
        self.assertEqual(updated["task"]["status"], "done")
        self.assertEqual(updated["task"]["next_action"], "feishu_reply_sent")

    def test_finalize_task_for_reply_preserves_failed_status(self) -> None:
        task = create_task(
            goal="bridge failed task",
            source="test",
            requester="tester",
            channel_account="sandbox",
        )
        task["status"] = "failed"
        task["result_summary"] = "Codex execution failed."
        task["next_action"] = "inspect_codex_stderr"
        task_result = {
            "task": task,
            "feishu_reply_preview": {
                "summary": "Codex execution failed.",
            },
        }
        reply_result = {
            "payload": {
                "summary": "Codex execution failed.",
            },
            "sent": False,
        }
        updated = finalize_task_for_reply(task_result, reply_result, send_requested=False)
        self.assertEqual(updated["task"]["status"], "failed")
        self.assertEqual(updated["task"]["next_action"], "inspect_codex_stderr")


def _patched_research_identity_test(self) -> None:
    result = build_task_result(
        {
            "text": "\u4f60\u7684\u540d\u79f0\u662f\u4ec0\u4e48\uff0c\u4f60\u8d1f\u8d23\u4ec0\u4e48",
            "source": "feishu_group_mention",
            "requester": "founder",
            "channel_account": "research",
        }
    )
    self.assertEqual(result["route"]["domain"], "identity_guardrail")
    markdown = build_reply_result(result, send=False)["markdown"]
    self.assertIn("\u6211\u7684\u540d\u79f0\uff1a\u8fb9\u6c0fAI-\u4ea4\u6613\u7814\u7a76\u4e2d\u5fc3", markdown)
    self.assertIn("\u6211\u8d1f\u8d23\uff1a", markdown)
    self.assertNotIn("\u5c0f\u8d85", markdown)


def _patched_testing_identity_test(self) -> None:
    result = build_task_result(
        {
            "text": "\u4f60\u7684\u540d\u79f0\u662f\u4ec0\u4e48\uff0c\u4f60\u8d1f\u8d23\u4ec0\u4e48",
            "source": "feishu_group_mention",
            "requester": "founder",
            "channel_account": "testing",
        }
    )
    self.assertEqual(result["route"]["domain"], "identity_guardrail")
    markdown = build_reply_result(result, send=False)["markdown"]
    self.assertIn("\u6211\u7684\u540d\u79f0\uff1a\u8fb9\u6c0fAI-\u6d4b\u8bd5\u4e2d\u67a2", markdown)
    self.assertIn("\u6211\u8d1f\u8d23\uff1a", markdown)
    self.assertNotIn("\u5c0f\u8d85", markdown)


OpenClawMainBridgeTests.test_identity_query_short_circuits_to_research_profile = _patched_research_identity_test
OpenClawMainBridgeTests.test_identity_query_short_circuits_to_testing_profile = _patched_testing_identity_test


if __name__ == "__main__":
    unittest.main()
