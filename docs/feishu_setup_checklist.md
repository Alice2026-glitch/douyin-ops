# 飞书后台待配置清单

以下动作仍需在飞书后台或飞书多维表界面完成，完成后再将 ID 填入 `.env`。

## 1. 自建应用

- 创建或确认现有自建应用可用
- 开启 `Bot` 能力
- 事件订阅模式改为 `长连接 / WebSocket`
- 添加事件 `im.message.receive_v1`
- 发布版本

## 2. 权限

- 开通消息接收、消息发送、群聊访问权限
- 开通多维表读取、写入、更新权限
- 确认应用可读写 `人员` 字段

## 3. 多维表

- 创建 6 张表
- 确认自建应用已经被授予该多维表/目标表的访问权限，否则调用会返回 `91403 Forbidden`
- 至少先完成：
  - `客户线索表`
  - `任务表`
  - `系统状态表`
- 记录以下 ID 并填入 `.env`
  - `FEISHU_BITABLE_APP_TOKEN`
  - `FEISHU_LEADS_TABLE_ID`
  - `FEISHU_TASKS_TABLE_ID`
  - `FEISHU_SYSTEM_TABLE_ID`
  - `FEISHU_PROJECTS_TABLE_ID`（可后补）
  - `FEISHU_CONTENTS_TABLE_ID`（可后补）

## 4. 人员映射

- 为默认负责人准备飞书人员 ID
- 推荐优先使用当前租户下稳定的 `user_id`；如果使用 `open_id`，需确认它是当前应用下生成的 open_id
- 将 `FEISHU_OWNER_MAP` 填成 JSON，例如：

```json
{"default":{"id":"85682e46","id_type":"user_id"}}
```

- 如果多个负责人来源不同，可以按 key 分开配置：

```json
{"default":{"id":"64xxxx","id_type":"user_id"},"sales":{"id":"ou_xxxxxxxx","id_type":"open_id"}}
```

- 当前环境已验证可用的一组默认负责人配置是：

```json
{"default":{"id":"85682e46","id_type":"user_id"}}
```

## 5. 群与回调

- 准备 `测试群`
- 准备 `销售群`
- 将应用 Bot 加入测试群
- 如果启用卡片交互，将回调地址指向 bridge，例如：

```text
https://<your-host>/feishu/cards
```
