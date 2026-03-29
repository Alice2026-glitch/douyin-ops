# AI公司多Agent架构 V1

## 目标

这一版的核心原则只有一条：

- 你只对接 1 个总控Agent

其他 agent 在后台运行，分别负责线索接待、销售推进、交付推进、内容增长汇报，以及后续抖音运营。

## 当前可复用入口

### 1. lead_loop 入口

当前最适合直接复用的，是现有的 `lead_loop_cli.py` 和 `lead_loop.service.LeadLoopService`。

已经可用的能力包括：

- `ingest-message`
  适合做线索接待Agent的消息接入、入库和任务生成。
- `scan`
  适合做销售推进Agent和内容增长中心的超时巡检。
- `daily-report`
  适合做内容增长中心的日报汇总。
- `latest`
  适合现场验收和总控Agent读取最新线索/任务状态。
- `validate-owner`
  适合继续维护负责人字段映射。

这一层现在就是前台自动接待和销售推进的底座。

### 2. 抖音运营入口

当前抖音侧已有 `main.py` 的 `DouyinOps` 主控模块，可复用命令有：

- `python main.py auth`
- `python main.py user`
- `python main.py videos`
- `python main.py stats`
- `python main.py hot`
- `python main.py script --topic ...`
- `python main.py report`

这意味着抖音运营Agent并不是从零开始，而是已有：

- OAuth 授权入口
- 视频数据拉取
- 热点监控
- 脚本生成
- 日报生成

当前不直接启用的原因不是代码缺失，而是业务侧还在等待抖音备案和正式接入时机。

## 单一对接Agent架构

### 总控对接Agent

总控对接Agent是唯一直接向你汇报的 agent，职责是：

- 汇总线索、销售、交付、增长、系统状态
- 告诉你今天最重要的动作
- 告诉你哪些地方卡住了
- 决定哪些事项必须人工接管

### 后台Agent

#### 线索接待Agent

负责：

- 接住新线索
- 自动首轮回复
- 提取关键信息
- 创建线索和任务

当前复用：

- `LeadLoopService.ingest_message`

#### 销售推进Agent

负责：

- 客户分层
- 跟进推进
- 是否该人工接管
- 报价前状态判断

当前复用：

- `LeadLoopService.scan_overdue`
- `LeadLoopService.handle_card_action`
- 现有销售话术和报价规则

#### 交付推进Agent

负责：

- 成交后创建项目任务
- 跟踪交付节点
- 汇总交付风险

当前复用：

- 现有 Feishu 多维表任务/状态写入能力

#### 内容增长中心

负责：

- 汇总线索、成交、交付和系统状态
- 以后汇总抖音内容数据
- 每天向总控对接Agent汇报

这一层是你后面希望“内容增长中心跟我汇报”的直接实现位置。

#### 抖音运营Agent

负责：

- 热点与选题
- 内容脚本
- 视频数据复盘
- 评论/私信线索识别
- 向内容增长中心汇报

当前状态：

- 已定义
- 默认停用
- 激活条件：`douyin_icp_ready`

## 当前落地文件

- `ai_company_agent_rules.json`
  多 agent 静态架构配置。
- `ai_company_agents/orchestrator.py`
  编排器，负责读取配置、整理可复用入口、输出创始人简报，并可发布到飞书内容表。
- `ai_company_cli.py`
  命令行入口。
- `ai_company_cron_jobs.json`
  总控日报的每日节奏定时任务模板。
- `docs/ai_company_daily_rhythm.md`
  总控日报固定模板和每日运营节奏说明。
- `docs/douyin_ingestion_prep.md`
  抖音评论/私信预接入规范。

## 当前可运行命令

### 查看可复用入口

```bash
python ai_company_cli.py entrypoints
```

### 查看单一对接Agent树

```bash
python ai_company_cli.py tree
```

### 查看创始人简报

```bash
python ai_company_cli.py brief
```

如果只想看离线架构，不做实时检查：

```bash
python ai_company_cli.py brief --offline
```

### 查看销售推进规则

```bash
python ai_company_cli.py sales-playbook
```

这会输出：

- 客户分层权重
- A/B/C/D 推荐动作
- 自动回复边界
- 必须人工接管的节点

### 发布总控简报到飞书内容表

```bash
python ai_company_cli.py publish-brief
```

如果只想发布一条离线架构简报：

```bash
python ai_company_cli.py publish-brief --offline
```

当前发布策略是：

- 使用现有 `内容表`
- `选题标题` 写入 `总控Agent日报 YYYY-MM-DD`
- `复盘结论` 写入简报正文
- `内容状态` 标记为 `已复盘`

### 查看每日运营节奏

```bash
python ai_company_cli.py operating-rhythm
```

### 查看抖音预接入规范

```bash
python ai_company_cli.py douyin-prep-spec
```

### 预览抖音评论/私信如何映射到 lead_loop

```bash
python ai_company_cli.py douyin-preview --event-type comment --text "想咨询一下报价" --sender "抖音用户A"
python ai_company_cli.py douyin-preview --event-type dm --text "可以介绍下方案吗" --sender "抖音用户B"
```

## 抖音备案完成后的扩展点

备案完成后，建议按下面顺序扩展：

### 第一步：激活抖音运营Agent

将 `ai_company_agent_rules.json` 里的 `douyin_growth_agent.enabled` 改为 `true`，并保留它向 `growth_reporting_agent` 汇报。

### 第二步：接入评论/私信线索识别

把抖音评论、私信识别结果转成 lead_loop 的输入，直接走现有线索接待流程。

推荐接口方向：

- 抖音评论/私信 -> 抖音运营Agent
- 抖音运营Agent -> `LeadLoopService.ingest_message`

### 第三步：把抖音数据纳入内容增长中心

让内容增长中心每天汇总：

- 热点主题
- 视频表现
- 评论/私信新增线索
- 抖音来源成交线索

这样你就仍然只看总控Agent的单一汇报，不需要被多个系统打扰。

## 建议的后续实现顺序

1. 先用当前骨架跑通“一个总控Agent + 后台多 agent”结构。
2. 继续把销售话术和客户分层规则写入销售推进Agent。
3. 让内容增长中心开始固定产出日报，并写入飞书内容表。
4. 抖音备案完成后再打开抖音运营Agent，并把抖音线索导入 lead_loop。
