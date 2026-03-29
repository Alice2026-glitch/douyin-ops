# 总控Agent日报与每日运营节奏

## 固定模板

总控Agent日报固定包含以下模块：

- 今日摘要
- 优先动作
- 当前阻塞
- 增长更新
- 交付更新
- 实时状态

标题格式固定为：

- `总控Agent日报 YYYY-MM-DD`

发布位置：

- 飞书 `内容表`

字段映射：

- `选题标题`: 日报标题
- `内容状态`: `已复盘`
- `发布时间`: 生成时间
- `复盘结论`: 日报正文

## 每日运营节奏

### 09:00 早报

目标：

- 给你一份当天的离线运营视图
- 看清今天重点、阻塞和待推进事项

命令：

```bash
python ai_company_cli.py publish-brief --offline
```

### 13:00 午间检查

目标：

- 看销售推进规则
- 看阻塞是否变化
- 判断是否需要人工接管高价值客户

命令：

```bash
python ai_company_cli.py brief
python ai_company_cli.py sales-playbook
```

### 20:30 晚报

目标：

- 输出一份当天实时版总控日报
- 汇总最新线索、任务和抖音预备状态

命令：

```bash
python ai_company_cli.py publish-brief
```

## OpenClaw 定时任务配置

仓库里已经新增：

- `ai_company_cron_jobs.json`

包含两个预设任务：

- `ai-company-morning-brief`
- `ai-company-evening-brief`

如果你要接到现有 OpenClaw 节奏里，可以把这个文件里的 job 合并到你的定时任务配置中。

也可以直接预览合并结果：

```bash
python ai_company_cli.py merge-cron --existing cron_jobs.json --incoming ai_company_cron_jobs.json
```

## 相关命令

### 查看运营节奏

```bash
python ai_company_cli.py operating-rhythm
```

### 手动发布日报

```bash
python ai_company_cli.py publish-brief
```
