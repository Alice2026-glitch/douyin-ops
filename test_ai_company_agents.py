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
    ingest_xiaohongshu_event,
    normalize_comment_event,
    normalize_dm_event,
    normalize_xiaohongshu_comment_event,
    normalize_xiaohongshu_dm_event,
)
from ai_company_agents.cron_tools import merge_job_files
from ai_company_agents.douyin_prep import load_json_file, load_json_payload, unwrap_webhook_payload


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

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _create_record(self, table_id, fields):
                self.table_id = table_id
                self.fields = fields
                return {"data": {"record": {"record_id": "rec_brief_1"}}}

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

            def _owner_value(self):
                return [{"id": "85682e46"}]

            def _create_record(self, table_id, fields):
                self.calls.append((table_id, fields))
                return {"data": {"record": {"record_id": f"rec_{len(self.calls)}"}}}

        fake_service = FakeService()
        with patch("ai_company_agents.orchestrator.LeadLoopService", return_value=fake_service):
            result = self.orchestrator.publish_content_playbooks()

        self.assertTrue(result["accepted"])
        self.assertEqual(len(result["published"]), 2)
        self.assertEqual(len(fake_service.calls), 2)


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
        self.assertEqual(merged["merged_count"], 4)


if __name__ == "__main__":
    unittest.main()
