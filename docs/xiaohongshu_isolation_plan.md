# 小红书运营系统隔离预案

## 一、目标

这份预案用于提前把小红书运营系统从架构上独立出来，避免未来接入时与抖音运营系统冲突。

当前原则是：

- 两个平台各自独立运行
- 都统一向内容增长中心汇报
- 都最终由总控Agent向创始人汇报

## 二、隔离原则

### 1. 命名隔离

- 抖音使用 `douyin_*`
- 小红书使用 `xiaohongshu_*`

包括：

- agent 名称
- 事件类型
- cron 任务名前缀
- payload 平台标识

### 2. 事件隔离

抖音固定使用：

- `douyin_comment_lead`
- `douyin_dm_lead`

小红书固定使用：

- `xiaohongshu_comment_lead`
- `xiaohongshu_dm_lead`

### 3. 来源隔离

抖音来源固定写入：

- `抖音评论`
- `抖音私信`

小红书来源固定写入：

- `小红书评论`
- `小红书私信`

### 4. cron 隔离

抖音保留：

- `douyin-hot-spot-monitor`
- `douyin-daily-report`

小红书后续建议使用：

- `xiaohongshu-hot-note-monitor`
- `xiaohongshu-daily-report`

## 三、当前预埋结果

当前已经预埋：

- [ai_company_agent_rules.json](/E:/AI/codex/repo_eval/ai_company_agent_rules.json) 中的 `xiaohongshu_growth_agent`
- [xiaohongshu_prep.py](/E:/AI/codex/repo_eval/ai_company_agents/xiaohongshu_prep.py) 标准化入口
- [orchestrator.py](/E:/AI/codex/repo_eval/ai_company_agents/orchestrator.py) 中的：
  - `xiaohongshu_prep_spec()`
  - `channel_isolation_rules()`

## 四、推荐接入顺序

1. 明确小红书的正式数据入口
2. 单独创建小红书 token / config
3. 接入 `xiaohongshu_*` 事件标准化层
4. 映射到 `lead_loop` 的 `ingest_message(...)`
5. 将汇总结果继续交给内容增长中心

## 五、禁止事项

后续接小红书时，不建议做这些事：

- 复用抖音 event id 命名
- 复用抖音 cron 名称
- 共用抖音 sessionTarget 作为默认约束
- 把小红书线索写成抖音来源
- 把两个平台的 webhook payload 混成同一种事件类型

一句话：

两个运营系统可以共用“总控架构”，但不能共用“平台身份”。
