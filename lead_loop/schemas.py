"""Schemas and defaults for the lead follow-up loop."""

TASK_STATUS = ["待处理", "处理中", "待确认", "已完成"]
LEAD_STAGE = ["新线索", "已联系", "跟进中", "报价中", "成交", "搁置"]
INTENT_LEVEL = ["高", "中", "低"]
CONTENT_STATUS = ["建议中", "待确认", "制作中", "已发布", "已复盘"]
PROJECT_STATUS = ["待启动", "进行中", "待确认", "待交付", "已完成"]
KNOWLEDGE_STATUS = ["草稿", "启用", "归档"]
KNOWLEDGE_TYPE = ["SOP", "模板", "案例", "规则", "复盘"]
BUSINESS_LINE = ["销售", "内容", "交付", "通用"]
SYSTEM_ENABLED = ["是", "否"]
SYSTEM_MODE = ["实时", "5分钟", "日报"]

TABLE_SCHEMAS = {
    "任务表": [
        {"name": "任务ID", "type": "text", "description": "任务唯一标识"},
        {"name": "任务标题", "type": "text", "description": "任务内容摘要"},
        {"name": "任务状态", "type": "single_select", "options": TASK_STATUS},
        {"name": "负责人", "type": "person", "description": "当前执行负责人"},
        {"name": "截止时间", "type": "datetime", "description": "任务要求完成时间"},
        {"name": "关联客户", "type": "link", "description": "指向客户线索表"},
        {"name": "关联项目", "type": "link", "description": "指向项目表"},
        {"name": "关联内容", "type": "link", "description": "指向内容表"},
    ],
    "客户线索表": [
        {"name": "线索ID", "type": "text", "description": "线索唯一标识"},
        {"name": "客户名称", "type": "text", "description": "客户姓名/公司/昵称"},
        {"name": "来源渠道", "type": "single_select", "options": ["群消息", "私聊", "表单", "转介绍"]},
        {"name": "当前阶段", "type": "single_select", "options": LEAD_STAGE},
        {"name": "意向等级", "type": "single_select", "options": INTENT_LEVEL},
        {"name": "负责人", "type": "person", "description": "当前跟进负责人"},
        {"name": "下次跟进时间", "type": "datetime", "description": "下一次应跟进时间"},
        {"name": "最后更新时间", "type": "datetime", "description": "最近状态变化时间"},
    ],
    "内容表": [
        {"name": "内容ID", "type": "text", "description": "内容唯一标识"},
        {"name": "选题标题", "type": "text", "description": "内容主题"},
        {"name": "内容状态", "type": "single_select", "options": CONTENT_STATUS},
        {"name": "渠道", "type": "single_select", "options": ["抖音", "视频号", "小红书", "公众号"]},
        {"name": "负责人", "type": "person", "description": "当前内容负责人"},
        {"name": "发布时间", "type": "datetime", "description": "计划或实际发布时间"},
        {"name": "关联项目", "type": "link", "description": "关联项目或客户主题"},
        {"name": "复盘结论", "type": "text", "description": "发布后结论摘要"},
    ],
    "项目表": [
        {"name": "项目ID", "type": "text", "description": "项目唯一标识"},
        {"name": "项目名称", "type": "text", "description": "项目简称"},
        {"name": "项目状态", "type": "single_select", "options": PROJECT_STATUS},
        {"name": "客户名称", "type": "text", "description": "对应客户或内部项目名"},
        {"name": "负责人", "type": "person", "description": "项目责任人"},
        {"name": "关键节点时间", "type": "datetime", "description": "当前最重要里程碑"},
        {"name": "关联客户", "type": "link", "description": "指向客户线索表"},
        {"name": "风险摘要", "type": "text", "description": "当前主要卡点"},
    ],
    "知识索引表": [
        {"name": "知识ID", "type": "text", "description": "知识条目唯一标识"},
        {"name": "标题", "type": "text", "description": "SOP/模板/案例名称"},
        {"name": "知识类型", "type": "single_select", "options": KNOWLEDGE_TYPE},
        {"name": "所属业务线", "type": "single_select", "options": BUSINESS_LINE},
        {"name": "当前状态", "type": "single_select", "options": KNOWLEDGE_STATUS},
        {"name": "负责人", "type": "person", "description": "维护负责人"},
        {"name": "关联项目", "type": "link", "description": "关联项目或业务对象"},
        {"name": "最后更新时间", "type": "datetime", "description": "最近维护时间"},
    ],
    "系统状态表": [
        {"name": "闭环名称", "type": "text", "description": "如 lead_followup_loop"},
        {"name": "是否启用", "type": "single_select", "options": SYSTEM_ENABLED},
        {"name": "当前版本", "type": "text", "description": "如 v1"},
        {"name": "最后运行时间", "type": "datetime", "description": "最近一次触发时间"},
        {"name": "最后成功时间", "type": "datetime", "description": "最近一次成功时间"},
        {"name": "最近错误摘要", "type": "text", "description": "最近一次异常摘要"},
        {"name": "轮询/监听模式", "type": "single_select", "options": SYSTEM_MODE},
        {"name": "负责人", "type": "person", "description": "闭环责任人"},
    ],
}

DEFAULT_RULES = {
    "loop_name": "lead_followup_loop",
    "version": "v1",
    "mode": "实时",
    "followup_due_hours": 48,
    "followup_escalation_hours": 72,
    "card_delay_hours": 24,
    "scan_interval_minutes": 5,
    "active_task_statuses": ["待处理", "处理中", "待确认"],
    "keywords": ["咨询", "报价", "合作", "需求", "项目", "方案", "预算", "落地"],
    "intent_scoring": {
        "high": ["报价", "预算", "合同", "合作", "尽快"],
        "medium": ["需求", "方案", "介绍", "怎么做"],
    },
}
