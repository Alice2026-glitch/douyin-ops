# 线索闭环第一版

## 模块

- `lead_loop/schemas.py`: 6 张表的最终字段清单与默认规则
- `lead_loop/service.py`: 线索识别、任务生成、状态写回、日报与系统状态更新
- `lead_loop_bridge.py`: 飞书卡片回调 bridge
- `lead_loop_cli.py`: 本地联调 CLI
- `openclaw_error_watcher.py`: OpenClaw 错误摘要捕获器

## 环境变量

```env
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_BITABLE_APP_TOKEN=
FEISHU_LEADS_TABLE_ID=
FEISHU_TASKS_TABLE_ID=
FEISHU_SYSTEM_TABLE_ID=
FEISHU_PROJECTS_TABLE_ID=
FEISHU_CONTENTS_TABLE_ID=
FEISHU_OWNER_ID_TYPE=user_id
FEISHU_OWNER_MAP={"default":{"id":"85682e46","id_type":"user_id"}}
```

## 示例

### 打印 6 张表 schema

```bash
python lead_loop_cli.py schemas
```

### 手工导入一条线索

```bash
python lead_loop_cli.py ingest-message --text "我想咨询一下项目报价" --source 私聊 --sender 张三
```

### 启动卡片回调 bridge

```bash
uvicorn lead_loop_bridge:app --host 0.0.0.0 --port 8090
```

### 运行超时巡检

```bash
python lead_loop_cli.py scan
```

返回结果会包含：

- `overdue_count`: 已超时任务数
- `escalated_count`: 超过升级阈值的任务数
- `overdue_items`: 超时任务明细

### 校验负责人 ID

```bash
python lead_loop_cli.py validate-owner
python lead_loop_cli.py validate-owner --id 64xxxxxxxx
```

返回结果会告诉你当前 `owner_id` 是否能写入飞书人员字段，以及建议使用的 `id_type`。
当前这套环境已经验证通过的默认负责人示例是 `85682e46 / user_id`。

### 监听 OpenClaw 错误日志

```bash
python openclaw_error_watcher.py --log-path C:\path\to\openclaw.log
```

## 卡片动作

`lead_loop_bridge.py` 现在会把以下动作真实回写到飞书多维表：

- `confirm_send`: 任务改为 `处理中`，线索阶段改为 `跟进中`
- `delay_followup`: 延后跟进时间与任务截止时间
- `manual_takeover`: 尝试把操作人写入 `负责人`，写入失败时自动回退但不阻断主流程
