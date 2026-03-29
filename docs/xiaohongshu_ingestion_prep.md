# 小红书导入入口说明

## 一、目标

这份说明用于把小红书评论/私信事件接入现有 `lead_loop` 线索池，同时保持和抖音链路完全隔离。

对应入口文件：

- [xiaohongshu_ingest_cli.py](/E:/AI/codex/repo_eval/xiaohongshu_ingest_cli.py)

## 二、支持的输入方式

### 1. 直接参数

适合手工测试：

```powershell
python E:\AI\codex\repo_eval\xiaohongshu_ingest_cli.py `
  --event-type comment `
  --text "想了解一下怎么合作" `
  --sender "小红书用户A" `
  --event-id xhs_cmt_001 `
  --note-id note_001 `
  --dry-run
```

### 2. JSON 文件

适合对接落地后的日志文件或中间层输出：

```powershell
python E:\AI\codex\repo_eval\xiaohongshu_ingest_cli.py `
  --event-type comment `
  --json-file E:\AI\codex\repo_eval\examples\xiaohongshu_comment_event.json `
  --dry-run
```

### 3. webhook payload

适合未来直接对接 webhook 包裹：

```powershell
python E:\AI\codex\repo_eval\xiaohongshu_ingest_cli.py `
  --event-type dm `
  --json-file E:\AI\codex\repo_eval\examples\xiaohongshu_dm_webhook.json `
  --webhook-envelope `
  --dry-run
```

## 三、标准化输出

评论会被标准化成：

- `platform = xiaohongshu`
- `event_type = xiaohongshu_comment_lead`
- `source_channel = 小红书评论`

私信会被标准化成：

- `platform = xiaohongshu`
- `event_type = xiaohongshu_dm_lead`
- `source_channel = 小红书私信`

## 四、与抖音隔离规则

- 不复用 `douyin_*` 事件类型
- 不复用 `抖音评论 / 抖音私信` 来源字段
- 不复用抖音 note/item 字段
- 不共用抖音 session 命名约定

一句话：

小红书和抖音共用的是“线索底座”，不是“平台身份”。
