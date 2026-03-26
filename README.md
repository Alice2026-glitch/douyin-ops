# 抖音运营系统 (DouyinOps)

基于OpenClaw + 阿里云百炼 + 飞书的抖音自动化运营工具

## 🚀 功能特性

- 🔐 **抖音OAuth授权** - 安全的授权流程
- 📊 **数据监控** - 视频数据、播放统计
- 🔥 **热点监控** - 实时抓取抖音热榜
- 🤖 **AI内容生成** - 基于热点生成选题和脚本
- 📱 **飞书推送** - 定时推送报告到飞书
- ⏰ **定时任务** - OpenClaw cron自动执行

## 📁 项目结构

```
douyin_ops/
├── douyin_auth.py          # 抖音OAuth授权
├── douyin_api.py           # 抖音API封装
├── hot_spot_monitor.py     # 热点监控
├── content_generator.py    # AI内容生成
├── feishu_webhook.py       # 飞书推送
├── main.py                 # 主控模块
├── config.json.example     # 配置模板
├── .env.example            # 环境变量模板
├── requirements.txt        # 依赖列表
└── README.md               # 使用文档
```

## 🔧 安装配置

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填写你的配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
- `DASHSCOPE_API_KEY` - 阿里云百炼API Key
- `FEISHU_WEBHOOK_URL` - 飞书群机器人Webhook地址

### 3. 配置OpenClaw定时任务

复制 `cron_jobs.json` 到OpenClaw配置目录：

```bash
copy cron_jobs.json C:\Users\Administrator\.stepclaw\
```

## 🎮 使用方法

### 命令行交互

```bash
# 抖音授权
python main.py auth

# 查看用户信息
python main.py user

# 查看视频列表
python main.py videos

# 查看视频统计
python main.py stats

# 热点监控
python main.py hot

# 热点监控 + 推送到飞书
python main.py hot --push

# 生成视频脚本
python main.py script --topic "AI工具推荐"

# 生成数据日报
python main.py report

# 数据日报 + 推送到飞书
python main.py report --push

# 查看配置
python main.py config
```

### 定时任务

系统已配置以下定时任务：

| 任务 | 频率 | 命令 |
|------|------|------|
| 热点监控 | 每30分钟 | `python main.py hot --push` |
| 数据日报 | 每天15:30 | `python main.py report --push` |

## 🔑 获取API密钥

### 阿里云百炼

1. 访问 [阿里云百炼](https://bailian.console.aliyun.com/)
2. 创建API Key
3. 复制到 `.env` 文件

### 飞书Webhook

1. 在飞书群中添加"自定义机器人"
2. 复制Webhook地址到 `.env` 文件

## 📝 配置说明

### config.json

```json
{
  "douyin": {
    "client_key": "你的Client Key",
    "client_secret": "你的Client Secret",
    "redirect_uri": "http://localhost:8080/callback"
  },
  "feishu": {
    "webhook_url": "飞书Webhook地址",
    "app_id": "飞书App ID"
  },
  "dashscope": {
    "api_key": "百炼API Key"
  }
}
```

## 🛠️ 开发计划

- [ ] 视频自动发布
- [ ] 评论自动回复
- [ ] 私信管理
- [ ] 数据分析看板
- [ ] 竞品监控

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交Issue和PR！
