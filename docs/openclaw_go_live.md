# OpenClaw 上线配置说明

## 一、目标

本说明用于把当前已经生成好的 [`cron_jobs_merged.json`](/E:/AI/codex/repo_eval/cron_jobs_merged.json) 作为 OpenClaw 的最终定时任务配置上线使用。

当前配置已经把两类任务合并完成：

- 抖音运营侧任务
- AI 公司总控日报任务

你后续只需要把这份合并后的配置作为 OpenClaw 的定时任务来源，或把其中的 `jobs` 合并进现有主配置即可。

## 二、当前最终配置文件

最终配置文件路径：

- [`cron_jobs_merged.json`](/E:/AI/codex/repo_eval/cron_jobs_merged.json)

如需重新生成，可执行：

```powershell
python E:\AI\codex\repo_eval\ai_company_cli.py export-merged-cron `
  --existing E:\AI\codex\repo_eval\cron_jobs.json `
  --incoming E:\AI\codex\repo_eval\ai_company_cron_jobs.json `
  --output E:\AI\codex\repo_eval\cron_jobs_merged.json
```

## 三、当前包含的 4 个任务

### 1. `douyin-hot-spot-monitor`

用途：
- 每 30 分钟执行一次抖音热点监控

命令：

```text
python E:\Agent1\douyin_ops\main.py hot --push
```

### 2. `douyin-daily-report`

用途：
- 每天下午生成一次抖音日报

命令：

```text
python E:\Agent1\douyin_ops\main.py report --push
```

### 3. `ai-company-morning-brief`

用途：
- 每天 09:00 生成一次离线总控日报
- 适合作为晨间运营检查

命令：

```text
python E:\AI\codex\repo_eval\ai_company_cli.py publish-brief --offline
```

### 4. `ai-company-evening-brief`

用途：
- 每天 20:30 生成一次实时总控日报
- 适合作为晚间收口和第二天安排依据

命令：

```text
python E:\AI\codex\repo_eval\ai_company_cli.py publish-brief
```

## 四、推荐上线方式

推荐顺序：

1. 先保留原有 `cron_jobs.json`
2. 用 [`cron_jobs_merged.json`](/E:/AI/codex/repo_eval/cron_jobs_merged.json) 做新配置
3. 先手工跑一遍 4 个命令，确认机器路径和 Python 环境无误
4. 再切到 OpenClaw 定时执行

## 五、上线前检查项

上线前至少确认以下内容：

- OpenClaw 运行机器能访问 `E:\AI\codex\repo_eval`
- OpenClaw 运行机器能访问 `E:\Agent1\douyin_ops`
- Python 环境可直接执行 `python`
- [`.env`](/E:/AI/codex/repo_eval/.env) 已保留真实飞书配置
- 飞书 `内容表` 仍可正常写入
- `lead_loop` 相关 CLI 在当前机器可运行

建议先手工运行：

```powershell
python E:\AI\codex\repo_eval\ai_company_cli.py publish-brief --offline
python E:\AI\codex\repo_eval\ai_company_cli.py publish-brief
python E:\Agent1\douyin_ops\main.py hot --push
python E:\Agent1\douyin_ops\main.py report --push
```

## 六、失败排查顺序

如果上线后任务未跑通，优先按下面顺序排查：

1. 路径是否存在
2. Python 命令是否可执行
3. [`.env`](/E:/AI/codex/repo_eval/.env) 是否仍是当前有效配置
4. 飞书 token / base / table id 是否变化
5. OpenClaw 是否使用了错误的工作目录
6. 抖音侧 `E:\Agent1\douyin_ops` 是否已具备所需配置文件

## 七、抖音正式接入说明

当前 cron 已把抖音任务节奏预留好，但抖音评论/私信正式接入还依赖 ICP 备案完成和正式 webhook/事件源。

为避免与后续小红书运营系统冲突，当前这套接入已经按“平台隔离”方式设计：

- cron 名称全部保留 `douyin-` 前缀
- 事件类型固定为 `douyin_comment_lead` / `douyin_dm_lead`
- 线索来源固定写入 `抖音评论` / `抖音私信`
- 标准化 payload 固定带 `platform = douyin`

后面如果再接小红书，建议保持同样规则：

- cron 用 `xiaohongshu-` 前缀
- 事件类型用 `xiaohongshu_*`
- 来源渠道写入 `小红书评论` / `小红书私信`
- 不复用抖音 event id 和 session 配置

备案完成后，推荐接法是：

1. 抖音真实评论/私信 webhook 到达
2. 通过 [`douyin_ingest_cli.py`](/E:/AI/codex/repo_eval/douyin_ingest_cli.py) 或后续 webhook 包装器读取 payload
3. 标准化成 `lead_loop` 可识别格式
4. 调用 `LeadLoopService.ingest_message(...)`
5. 自动写入飞书线索表和任务表
6. 最终由总控 Agent 汇总给你

## 八、推荐的正式导入命令

### 1. 直接读取 JSON 文件

```powershell
python E:\AI\codex\repo_eval\douyin_ingest_cli.py `
  --event-type comment `
  --json-file E:\AI\codex\repo_eval\examples\douyin_comment_event.json `
  --dry-run
```

### 2. 读取 webhook 原始包裹

```powershell
python E:\AI\codex\repo_eval\douyin_ingest_cli.py `
  --event-type dm `
  --json-file E:\AI\codex\repo_eval\examples\douyin_dm_webhook.json `
  --webhook-envelope `
  --dry-run
```

### 3. 读取内联 JSON

```powershell
python E:\AI\codex\repo_eval\douyin_ingest_cli.py `
  --event-type comment `
  --payload-json "{\"event\":{\"comment_id\":\"cmt_001\",\"content\":\"想咨询一下报价\",\"nickname\":\"抖音用户A\"}}" `
  --webhook-envelope `
  --dry-run
```

## 九、建议的日常使用方式

你的实际对接方式建议保持不变：

- 你只看总控 Agent 日报
- 内容增长中心负责抖音增长汇报
- 线索接待 Agent 负责导入评论/私信线索
- 销售推进 Agent 负责后续跟进

一句话：

OpenClaw 负责“按节奏跑”，总控 Agent 负责“按结果汇报”。
