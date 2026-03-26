"""测试飞书Webhook"""
import requests
import json

webhook_url = 'https://open.feishu.cn/open-apis/bot/v2/hook/6424be04-4e3d-4c69-999b-7a04c33bb5b6'

message = {
    'msg_type': 'text',
    'content': {
        'text': '边总 抖音运营助手测试消息\n\n系统配置成功！\n时间：2026-03-27 02:54\n\n来自：OpenClaw 抖音运营系统'
    }
}

try:
    response = requests.post(webhook_url, json=message, headers={'Content-Type': 'application/json'}, timeout=10)
    result = response.json()
    if result.get('code') == 0:
        print('OK: 飞书推送成功！')
    else:
        print(f'Error: 推送失败：{result}')
except Exception as e:
    print(f'Error: 异常：{e}')
