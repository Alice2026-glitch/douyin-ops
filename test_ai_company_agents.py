"""Tests for the AI company multi-agent skeleton."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from ai_company_agents import AICompanyOrchestrator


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
        self.assertIn("python lead_loop_cli.py scan", entrypoints["lead_loop"]["commands"])
        self.assertEqual(entrypoints["douyin_ops"]["activation_gate"], "douyin_icp_ready")

    def test_founder_brief_offline_keeps_douyin_blocked(self) -> None:
        brief = self.orchestrator.founder_brief(include_runtime=False)
        self.assertEqual(brief["founder_only_talks_to"], "executive_hub")
        blocked_agents = [item["agent"] for item in brief["blocked_items"]]
        self.assertIn("douyin_growth_agent", blocked_agents)
        self.assertEqual(brief["runtime"]["lead_loop"]["mode"], "offline")

    def test_sales_playbook_exposes_scoring_and_manual_takeover_rules(self) -> None:
        playbook = self.orchestrator.sales_playbook()
        self.assertEqual(playbook["scoring_weights"]["pain_clarity"], 30)
        self.assertIn("pricing", playbook["auto_reply_policy"]["manual_takeover"])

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


if __name__ == "__main__":
    unittest.main()
