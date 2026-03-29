import unittest
from datetime import timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

import lead_loop_bridge
from lead_loop.feishu_client import FeishuConfig, FeishuOpenAPIClient, FeishuOpenAPIError
from lead_loop.service import LeadLoopService, bitable_timestamp, utcnow


class DummyClient(FeishuOpenAPIClient):
    def __init__(self, *, owner_map=None, fail_owner_write=False):
        self.created = []
        self.updated = []
        self.fail_owner_write = fail_owner_write
        self.config = FeishuConfig(
            app_id="app_id",
            app_secret="app_secret",
            app_token="app_token",
            owner_map=owner_map or {"default": {"id": "ou_test", "id_type": "open_id"}},
            default_owner_id_type="open_id",
        )
        self.records = {
            "tbl_system": [],
            "tbl_leads": [],
            "tbl_tasks": [],
        }
        self.allowed_owner_types = {"open_id"}

    def create_record(self, table_id, fields, *, user_id_type=None):
        if self.fail_owner_write and "负责人" in fields:
            raise FeishuOpenAPIError("create_record failed: UserFieldConvFail")
        if "负责人" in fields and user_id_type and user_id_type not in self.allowed_owner_types:
            raise FeishuOpenAPIError(f"create_record failed: UserFieldConvFail ({user_id_type})")
        self.created.append((table_id, dict(fields), user_id_type))
        record_id = f"rec_{table_id}_{len(self.records.setdefault(table_id, [])) + 1}"
        item = {"record_id": record_id, "fields": dict(fields)}
        self.records.setdefault(table_id, []).append(item)
        return {"code": 0, "data": {"record": {"record_id": record_id}}}

    def update_record(self, table_id, record_id, fields, *, user_id_type=None):
        if self.fail_owner_write and "负责人" in fields:
            raise FeishuOpenAPIError("update_record failed: UserFieldConvFail")
        self.updated.append((table_id, record_id, dict(fields), user_id_type))
        for item in self.records.setdefault(table_id, []):
            if item["record_id"] == record_id:
                item["fields"].update(fields)
                break
        return {"code": 0}

    def list_records(self, table_id, page_size=200, filter_formula=None, page_token=None):
        items = self.records.setdefault(table_id, [])
        return {"data": {"items": items[:page_size], "has_more": False, "page_token": ""}}

    def iter_records(self, table_id, page_size=200):
        yield from self.records.setdefault(table_id, [])

    def delete_record(self, table_id, record_id):
        items = self.records.setdefault(table_id, [])
        self.records[table_id] = [item for item in items if item["record_id"] != record_id]
        return {"code": 0}


class LeadLoopLogicTests(unittest.TestCase):
    def setUp(self):
        self.service = LeadLoopService.__new__(LeadLoopService)
        self.service.rules = {
            "keywords": ["咨询", "报价", "合作", "需求", "项目", "方案", "预算", "落地"],
            "intent_scoring": {
                "high": ["报价", "预算", "合同", "合作", "尽快"],
                "medium": ["需求", "方案", "介绍", "怎么做"],
            },
        }

    def test_detects_lead_candidate(self):
        self.assertTrue(self.service.is_lead_candidate("我想咨询一下你们的项目报价"))
        self.assertFalse(self.service.is_lead_candidate("今天天气不错"))

    def test_intent_level(self):
        self.assertEqual(self.service.intent_level("想看报价和预算范围"), "高")
        self.assertEqual(self.service.intent_level("可以介绍一下方案吗"), "中")
        self.assertEqual(self.service.intent_level("先随便看看"), "低")

    def test_followup_suggestion(self):
        self.assertIn("报价", self.service.followup_suggestion("想咨询报价"))
        self.assertIn("目标", self.service.followup_suggestion("这个项目怎么合作"))


class LeadLoopServiceFlowTests(unittest.TestCase):
    def make_service(self, client=None):
        tables = type(
            "Tables",
            (),
            {
                "leads": "tbl_leads",
                "tasks": "tbl_tasks",
                "system": "tbl_system",
                "projects": "tbl_projects",
                "contents": "tbl_contents",
                "knowledge": "tbl_knowledge",
            },
        )()
        return LeadLoopService(tables=tables, client=client or DummyClient())

    def test_ingest_message_creates_lead_and_task_records(self):
        client = DummyClient()
        service = self.make_service(client)

        result = service.ingest_message("我想咨询一下项目报价", source_channel="私聊", sender_name="张三")

        self.assertTrue(result["accepted"])
        self.assertEqual(result["intent_level"], "高")
        self.assertEqual(len(client.created), 3)
        self.assertEqual(client.created[1][0], "tbl_leads")
        self.assertEqual(client.created[2][0], "tbl_tasks")
        self.assertEqual(client.created[1][2], "open_id")
        self.assertEqual(client.records["tbl_tasks"][0]["fields"]["关联客户"], ["rec_tbl_leads_1"])

    def test_ingest_message_retries_without_owner_when_person_field_fails(self):
        client = DummyClient(fail_owner_write=True)
        service = self.make_service(client)

        result = service.ingest_message("我想咨询一下项目报价", source_channel="私聊", sender_name="张三")

        self.assertTrue(result["accepted"])
        self.assertNotIn("负责人", client.records["tbl_leads"][0]["fields"])
        self.assertNotIn("负责人", client.records["tbl_tasks"][0]["fields"])

    def test_scan_overdue_returns_overdue_and_escalated_items(self):
        client = DummyClient()
        now = utcnow()
        client.records["tbl_tasks"] = [
            {
                "record_id": "rec_task_1",
                "fields": {
                    "任务ID": "task_1",
                    "任务标题": "超时任务",
                    "任务状态": "待处理",
                    "截止时间": bitable_timestamp(now - timedelta(hours=80)),
                },
            },
            {
                "record_id": "rec_task_2",
                "fields": {
                    "任务ID": "task_2",
                    "任务标题": "未超时任务",
                    "任务状态": "处理中",
                    "截止时间": bitable_timestamp(now + timedelta(hours=2)),
                },
            },
        ]
        service = self.make_service(client)

        result = service.scan_overdue()

        self.assertEqual(result["overdue_count"], 1)
        self.assertEqual(result["escalated_count"], 1)
        self.assertEqual(result["overdue_items"][0]["task_id"], "task_1")

    def test_card_action_updates_task_and_lead_records(self):
        client = DummyClient()
        client.records["tbl_leads"] = [
            {"record_id": "rec_lead_1", "fields": {"线索ID": "lead_1", "当前阶段": "新线索"}}
        ]
        client.records["tbl_tasks"] = [
            {"record_id": "rec_task_1", "fields": {"任务ID": "task_1", "任务状态": "待处理"}}
        ]
        service = self.make_service(client)

        result = service.handle_card_action("confirm_send", "lead_1", "task_1", "ou_demo")

        self.assertEqual(result["task_record_id"], "rec_task_1")
        self.assertEqual(client.records["tbl_tasks"][0]["fields"]["任务状态"], "处理中")
        self.assertEqual(client.records["tbl_leads"][0]["fields"]["当前阶段"], "跟进中")

    def test_manual_takeover_assigns_operator_with_open_id_type(self):
        client = DummyClient()
        client.records["tbl_leads"] = [
            {"record_id": "rec_lead_1", "fields": {"线索ID": "lead_1", "当前阶段": "新线索"}}
        ]
        client.records["tbl_tasks"] = [
            {"record_id": "rec_task_1", "fields": {"任务ID": "task_1", "任务状态": "待处理"}}
        ]
        service = self.make_service(client)

        service.handle_card_action("manual_takeover", "lead_1", "task_1", "ou_operator")

        self.assertEqual(client.updated[-2][3], "open_id")
        self.assertEqual(client.records["tbl_tasks"][0]["fields"]["负责人"], [{"id": "ou_operator"}])
        self.assertEqual(client.records["tbl_leads"][0]["fields"]["负责人"], [{"id": "ou_operator"}])

    def test_latest_records_returns_latest_lead_and_task(self):
        client = DummyClient()
        now = utcnow()
        client.records["tbl_leads"] = [
            {"record_id": "rec_lead_old", "fields": {"线索ID": "lead_old", "客户名称": "旧客户", "当前阶段": "新线索", "意向等级": "中", "来源渠道": "私聊", "最后更新时间": bitable_timestamp(now - timedelta(hours=2))}},
            {"record_id": "rec_lead_new", "fields": {"线索ID": "lead_new", "客户名称": "新客户", "当前阶段": "跟进中", "意向等级": "高", "来源渠道": "表单", "最后更新时间": bitable_timestamp(now)}},
        ]
        client.records["tbl_tasks"] = [
            {"record_id": "rec_task_old", "fields": {"任务ID": "task_old", "任务标题": "旧任务", "任务状态": "待处理", "截止时间": bitable_timestamp(now + timedelta(hours=1))}},
            {"record_id": "rec_task_new", "fields": {"任务ID": "task_new", "任务标题": "新任务", "任务状态": "处理中", "截止时间": bitable_timestamp(now + timedelta(hours=4))}},
        ]
        service = self.make_service(client)

        result = service.latest_records()

        self.assertEqual(result["lead"]["record_id"], "rec_lead_new")
        self.assertEqual(result["lead"]["fields"]["线索ID"], "lead_new")
        self.assertEqual(result["task"]["record_id"], "rec_task_new")
        self.assertEqual(result["task"]["fields"]["任务ID"], "task_new")


class FeishuOwnerMappingTests(unittest.TestCase):
    def test_owner_ref_supports_string_and_structured_config(self):
        client = DummyClient(owner_map={"default": "ou_string", "sales": {"id": "user_123", "id_type": "user_id"}})

        default_ref = client.owner_ref("default")
        sales_ref = client.owner_ref("sales")

        self.assertEqual(default_ref.id, "ou_string")
        self.assertEqual(default_ref.id_type, "open_id")
        self.assertEqual(sales_ref.id, "user_123")
        self.assertEqual(sales_ref.id_type, "user_id")

    def test_validate_owner_detects_supported_id_type(self):
        client = DummyClient(owner_map={"default": {"id": "user_123", "id_type": "user_id"}})
        client.allowed_owner_types = {"user_id"}
        tables = type("Tables", (), {"leads": "tbl_leads", "tasks": "tbl_tasks", "system": "tbl_system", "projects": "", "contents": "", "knowledge": ""})()
        service = LeadLoopService(tables=tables, client=client)

        result = service.validate_owner_mapping()

        self.assertTrue(result["validated"])
        self.assertEqual(result["detected_id_type"], "user_id")

    def test_validate_owner_returns_failure_when_all_types_fail(self):
        client = DummyClient(owner_map={"default": {"id": "bad_owner", "id_type": "open_id"}})
        client.allowed_owner_types = set()
        tables = type("Tables", (), {"leads": "tbl_leads", "tasks": "tbl_tasks", "system": "tbl_system", "projects": "", "contents": "", "knowledge": ""})()
        service = LeadLoopService(tables=tables, client=client)

        result = service.validate_owner_mapping()

        self.assertFalse(result["validated"])
        self.assertIn("UserFieldConvFail", result["error"])


class LeadLoopBridgeTests(unittest.TestCase):
    def setUp(self):
        lead_loop_bridge.get_service.cache_clear()
        self.client = TestClient(lead_loop_bridge.app)

    def tearDown(self):
        lead_loop_bridge.get_service.cache_clear()

    def test_healthz(self):
        response = self.client.get("/healthz")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_challenge_does_not_require_service_boot(self):
        with patch("lead_loop_bridge.get_service", side_effect=RuntimeError("should not be called")):
            response = self.client.post("/feishu/cards", json={"challenge": "abc"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"challenge": "abc"})

    def test_card_action_uses_service_result(self):
        fake_service = type(
            "FakeService",
            (),
            {
                "handle_card_action": lambda self, **kwargs: {"ok": True, **kwargs},
                "record_error": lambda self, error: None,
            },
        )()
        payload = {
            "action": {
                "value": {
                    "action": "confirm_send",
                    "lead_id": "lead_1",
                    "task_id": "task_1",
                }
            },
            "operator": {"operator_id": {"open_id": "ou_demo"}},
        }

        with patch("lead_loop_bridge.get_service", return_value=fake_service):
            response = self.client.post("/feishu/cards", json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "ok": True,
                "result": {
                    "ok": True,
                    "action": "confirm_send",
                    "lead_id": "lead_1",
                    "task_id": "task_1",
                    "operator": "ou_demo",
                },
            },
        )


if __name__ == "__main__":
    unittest.main()
