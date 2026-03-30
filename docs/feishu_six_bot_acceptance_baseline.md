# 6 Bot 最终拓扑与凭证归属验收表

更新时间：2026-03-30  
用途：作为后续排障、巡检、迁移时的固定基线；只记录映射与归属，不记录明文密钥。

## 1. 最终拓扑验收表

| 逻辑角色 | 实际 Agent ID | 飞书账号别名 | 入口定位 | 工作区 / Agent 目录 | 当前验收状态 | 备注 |
| --- | --- | --- | --- | --- | --- | --- |
| 边氏AI-生产中枢 | `main` | `production` | 默认主入口，统一接单与分发 | workspace=`C:\Users\Administrator\.openclaw_vanilla\workspace` | `normal` | ACP `defaultAgent=main` |
| 边氏AI-内容增长中心 | `video` | `video` | 内容增长、人设内容相关入口 | workspace=`...\workspace\video_ops`；agent=`...\agents\video\agent` | `normal` | 对应 `content_growth_center` |
| 边氏AI-交易研究中心 | `trading` | `research` | 研究/投研类专用入口 | workspace=`...\workspace\trading_ops`；agent=`...\agents\trading\agent` | `normal` | 账号别名与 agent id 不同 |
| 边氏AI-测试中枢 | `testing` | `testing` | 验证、测试、回归类入口 | workspace=`...\workspace\manager` | `normal` | 当前配置未单列 `agentDir`，健康检查通过 |
| 边氏AI-云端节点 | `cloud` | `cloud` | 后台执行桥、云端节点 | workspace=`...\workspace\cloud_ops`；agent=`...\agents\cloud\agent` | `normal` | 已有独立路由 |
| 边氏AI-公网接入与运维哨兵 | `sentinel` | `sentinel` | 公网接入/运维哨兵入口 | workspace=`...\workspace\public_sentinel`；agent=`...\agents\sentinel\agent` | `manual_review` | live 配置已存在，但健康协议仍按人工确认项管理 |

## 2. 凭证归属验收表

| 凭证域 | 归属对象 | 当前存放位置 | 使用边界 | 验收结论 |
| --- | --- | --- | --- | --- |
| 飞书 Bot 应用凭证 | `production/video/research/testing/cloud/sentinel` 六个飞书账号 | `C:\Users\Administrator\.openclaw_vanilla\openclaw.json` 的 `channels.feishu.accounts` | 每个账号一套 `appId/appSecret`，按 `bindings` 路由到各自 agent | 已完成账号级拆分 |
| 飞书路由绑定 | `production->main`、`video->video`、`research->trading`、`testing->testing`、`cloud->cloud`、`sentinel->sentinel` | `C:\Users\Administrator\.openclaw_vanilla\openclaw.json` 的 `bindings` | 决定消息落到哪个 agent | 已完成 6 路由映射 |
| OpenClaw 默认执行凭证 | `main` 主入口 | `C:\Users\Administrator\.openclaw_vanilla\openclaw.json` 的 `acp/defaultAgent` | 未命中特殊路由时默认走主入口 | 已固定为 `main` |
| Lead Loop / 飞书多维表凭证 | 线索、任务、系统、项目、内容表 | `E:\AI\codex\repo_eval\.env` | 由业务层脚本共享使用，不按 bot 单独拆分 | 属于共享业务凭证 |
| 飞书 webhook 凭证 | 仓库业务通知链路 | `E:\AI\codex\repo_eval\.env` | 用于 webhook 推送，不等同于六 bot 应用凭证 | 属于共享通知凭证 |
| 抖音开放平台凭证 | Douyin 业务链路 | `E:\AI\codex\repo_eval\.env` | 供 Douyin 采集/运营脚本使用，与六 bot 路由分离 | 属于共享外部平台凭证 |
| DashScope 凭证 | 模型/外部 AI 能力 | `E:\AI\codex\repo_eval\.env` | 业务脚本共享使用，与六 bot 飞书身份分离 | 属于共享外部服务凭证 |

## 3. 当前基线结论

- 2026-03-30 实测 `python ai_company_cli.py health-check`：`production_hub`、`content_growth_center`、`trading_research_center`、`testing_center`、`cloud_node` 为 `normal`。
- 同次实测中，`public_sentinel` 为 `manual_review`；原因不是 live 配置缺失，而是 [openclaw_health_map.json](/E:/AI/codex/repo_eval/openclaw_health_map.json) 仍将其 `source` 定义为 `manual`。
- 因此“6 bot live 拓扑”已齐，但“6 bot 全部自动纳入健康协议”尚未完全闭环；后续若要把哨兵也纳入自动验收，需要先更新映射协议，再跑一次健康检查。

## 4. 后续排障时优先核对的三处

1. `C:\Users\Administrator\.openclaw_vanilla\openclaw.json`
2. [openclaw_health_map.json](/E:/AI/codex/repo_eval/openclaw_health_map.json)
3. `E:\AI\codex\repo_eval\.env`
