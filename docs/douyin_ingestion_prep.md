# 抖音预接入规范

## 目标

在抖音 ICP 备案完成前，先把评论和私信导入规范、字段映射和汇报模板固定下来。

这样备案一通过，就可以直接把抖音事件接入现有 `lead_loop`。

## 接入原则

- 抖音事件先进入预接入层
- 预接入层只做标准化，不直接承诺业务动作
- 识别为有效线索后，再调用 `LeadLoopService.ingest_message`
- 抖音运营Agent不直接越过内容增长中心向创始人汇报

## 评论事件字段

必填字段：

- `event_id`
- `comment_id`
- `content`
- `nickname`
- `aweme_id`
- `created_at`

标准化结果：

- `event_type`: `douyin_comment_lead`
- `text`: 取 `content`
- `sender_name`: 取 `nickname`
- `source_channel`: `抖音评论`

## 私信事件字段

必填字段：

- `event_id`
- `conversation_id`
- `content`
- `nickname`
- `open_id`
- `created_at`

标准化结果：

- `event_type`: `douyin_dm_lead`
- `text`: 取 `content`
- `sender_name`: 取 `nickname`
- `source_channel`: `抖音私信`

## lead_loop 映射

预接入层完成标准化后，统一调用：

```python
LeadLoopService.ingest_message(
    text=normalized["text"],
    source_channel=normalized["source_channel"],
    sender_name=normalized["sender_name"],
)
```

## 内容增长中心汇报模板

建议内容包括：

- 今日选题数
- 今日脚本数
- 评论线索数
- 私信线索数
- 备注和异常

命令行预览：

```bash
python ai_company_cli.py growth-report-template --date 2026-03-29 --topic-count 3 --script-count 2 --comment-leads 5 --dm-leads 2 --notes "备案未完成，仍处于预接入模式"
```

## 预览命令

### 查看接入规范

```bash
python ai_company_cli.py douyin-prep-spec
```

### 预览评论事件导入

```bash
python ai_company_cli.py douyin-preview --event-type comment --text "想咨询一下报价" --sender "抖音用户A" --event-id cmt_001
```

### 预览私信事件导入

```bash
python ai_company_cli.py douyin-preview --event-type dm --text "可以介绍下方案吗" --sender "抖音用户B" --event-id dm_001
```

### 直接导入到 lead_loop

如果你已经拿到真实事件，并且现在就想模拟正式接入流程：

```bash
python ai_company_cli.py douyin-preview --event-type comment --text "想咨询一下报价" --sender "抖音用户A" --event-id cmt_001 --ingest
python ai_company_cli.py douyin-preview --event-type dm --text "可以介绍下方案吗" --sender "抖音用户B" --event-id dm_001 --ingest
```

`--ingest` 会在标准化后直接调用 `LeadLoopService.ingest_message(...)`，等于是把“抖音事件 -> 线索闭环”这条正式链路先预埋好了。

## 备案完成后的启用方式

1. 完成抖音 ICP 和正式账号能力配置
2. 准备 `config.json` 和 `douyin_token.json`
3. 把 `ai_company_agent_rules.json` 里的 `douyin_growth_agent.enabled` 改为 `true`
4. 把真实评论/私信 webhook 或拉取结果送入预接入层
5. 让内容增长中心开始汇总抖音线索与内容数据
