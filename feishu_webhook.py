"""
飞书消息推送模块
支持文本消息和卡片消息
"""

import json
import os
from typing import Dict, Any, Optional, List
import requests


class FeishuWebhook:
    """飞书Webhook推送器"""
    
    def __init__(
        self,
        webhook_url: Optional[str] = None,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None
    ):
        """
        初始化飞书推送器
        
        Args:
            webhook_url: Webhook地址（用于群机器人）
            app_id: 飞书应用App ID（用于应用API）
            app_secret: 飞书应用App Secret
        """
        self.webhook_url = webhook_url or os.getenv("FEISHU_WEBHOOK_URL")
        self.app_id = app_id or os.getenv("FEISHU_APP_ID")
        self.app_secret = app_secret or os.getenv("FEISHU_APP_SECRET")
        self._access_token: Optional[str] = None
    
    def send_text(self, content: str, title: Optional[str] = None) -> bool:
        """
        发送文本消息
        
        Args:
            content: 消息内容
            title: 标题（可选）
            
        Returns:
            是否成功
        """
        if not self.webhook_url:
            print("Webhook URL未设置")
            return False
        
        message = {
            "msg_type": "text",
            "content": {
                "text": f"{title}\n\n{content}" if title else content
            }
        }
        
        return self._send_webhook(message)
    
    def send_markdown(self, content: str, title: str = "") -> bool:
        """
        发送Markdown消息
        
        Args:
            content: Markdown内容
            title: 标题
            
        Returns:
            是否成功
        """
        if not self.webhook_url:
            print("Webhook URL未设置")
            return False
        
        message = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": title
                    }
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": content
                        }
                    }
                ]
            }
        }
        
        return self._send_webhook(message)
    
    def send_hot_spot_card(
        self,
        hot_list: List[Dict[str, Any]],
        generated_topics: Optional[List[Dict]] = None
    ) -> bool:
        """
        发送热点监控卡片
        
        Args:
            hot_list: 热榜列表
            generated_topics: 生成的选题建议
            
        Returns:
            是否成功
        """
        if not self.webhook_url:
            print("Webhook URL未设置")
            return False
        
        # 构建热榜元素
        hot_elements = []
        for item in hot_list[:10]:
            rank_emoji = "🥇" if item["rank"] == 1 else "🥈" if item["rank"] == 2 else "🥉" if item["rank"] == 3 else f"{item['rank']}."
            hot_value = item.get("hot_value", "")
            hot_text = f"{rank_emoji} **{item['title']}**"
            if hot_value:
                hot_text += f" 🔥 {hot_value}"
            
            hot_elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": hot_text
                }
            })
        
        # 构建选题建议元素
        topic_elements = []
        if generated_topics:
            topic_elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": "---\n\n💡 **AI选题建议**"
                }
            })
            
            for idx, topic in enumerate(generated_topics[:3], 1):
                topic_elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"\n**{idx}. {topic.get('title', '')}**\n"
                                   f"• 切入角度：{topic.get('angle', '')}\n"
                                   f"• 目标受众：{topic.get('target_audience', '')}\n"
                                   f"• 预估完播率：{topic.get('estimated_completion_rate', '')}"
                    }
                })
        
        message = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": "🔥 抖音热点监控"
                    },
                    "template": "blue"
                },
                "elements": hot_elements + topic_elements
            }
        }
        
        return self._send_webhook(message)
    
    def send_video_report(
        self,
        user_info: Dict[str, Any],
        video_stats: List[Dict[str, Any]],
        analysis: Optional[Dict] = None
    ) -> bool:
        """
        发送视频数据报告
        
        Args:
            user_info: 用户信息
            video_stats: 视频统计数据
            analysis: AI分析结果
            
        Returns:
            是否成功
        """
        if not self.webhook_url:
            print("Webhook URL未设置")
            return False
        
        # 计算总数据
        total_plays = sum(v.get("play_count", 0) for v in video_stats)
        total_likes = sum(v.get("like_count", 0) for v in video_stats)
        total_comments = sum(v.get("comment_count", 0) for v in video_stats)
        
        # 构建视频列表
        video_elements = []
        for v in video_stats[:5]:
            video_elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"• {v.get('title', '无标题')[:30]}...\n"
                               f"  👁 {v.get('play_count', 0)}  ❤ {v.get('like_count', 0)}  💬 {v.get('comment_count', 0)}"
                }
            })
        
        # 构建分析元素
        analysis_elements = []
        if analysis:
            analysis_elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": "---\n\n📊 **AI分析建议**\n"
                               f"账号健康度：{analysis.get('account_health', '未知')}\n\n"
                               "优化建议："
                }
            })
            
            for rec in analysis.get("recommendations", [])[:3]:
                analysis_elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"• {rec}"
                    }
                })
        
        message = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"📈 账号数据日报 - {user_info.get('nickname', '未知账号')}"
                    },
                    "template": "green"
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**总播放量：**{total_plays}  |  **总点赞：**{total_likes}  |  **总评论：**{total_comments}\n"
                                       f"**视频数：**{len(video_stats)}"
                        }
                    },
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": "---\n\n**近期视频表现：**"
                        }
                    }
                ] + video_elements + analysis_elements
            }
        }
        
        return self._send_webhook(message)
    
    def _send_webhook(self, message: Dict[str, Any]) -> bool:
        """
        发送Webhook请求
        
        Args:
            message: 消息体
            
        Returns:
            是否成功
        """
        try:
            response = requests.post(
                self.webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            response.raise_for_status()
            
            result = response.json()
            if result.get("code") == 0:
                return True
            else:
                print(f"发送失败: {result.get('msg')}")
                return False
                
        except Exception as e:
            print(f"发送异常: {e}")
            return False
    
    def get_tenant_access_token(self) -> Optional[str]:
        """
        获取租户访问令牌（用于应用API）
        
        Returns:
            Access Token
        """
        if not self.app_id or not self.app_secret:
            return None
        
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        data = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        
        try:
            response = requests.post(url, json=data)
            result = response.json()
            
            if result.get("code") == 0:
                self._access_token = result["tenant_access_token"]
                return self._access_token
            else:
                print(f"获取Token失败: {result}")
                return None
        except Exception as e:
            print(f"获取Token异常: {e}")
            return None


if __name__ == "__main__":
    # 测试代码
    print("飞书推送模块已加载")
    print("使用方法:")
    print("  webhook = FeishuWebhook(webhook_url='xxx')")
    print("  webhook.send_text('测试消息')")
    print("  webhook.send_hot_spot_card(hot_list)")
