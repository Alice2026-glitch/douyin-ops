"""
抖音运营系统主控模块
整合各功能模块，提供命令行交互
"""

import os
import sys
import json
import argparse
from datetime import datetime
from typing import Optional

from douyin_auth import DouyinAuth
from douyin_api import DouyinAPI
from hot_spot_monitor import HotSpotMonitor
from content_generator import ContentGenerator
from feishu_webhook import FeishuWebhook


class DouyinOps:
    """抖音运营系统主类"""
    
    def __init__(self):
        """初始化系统"""
        self.config = self._load_config()
        self.auth: Optional[DouyinAuth] = None
        self.api: Optional[DouyinAPI] = None
        self.hot_monitor = HotSpotMonitor()
        self.content_gen = ContentGenerator()
        self.feishu = FeishuWebhook()
        
        self._init_components()
    
    def _load_config(self) -> dict:
        """加载配置文件"""
        config_paths = [
            "config.json",
            os.path.expanduser("~/.douyin_ops/config.json")
        ]
        
        for path in config_paths:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        
        # 默认配置
        return {
            "douyin": {
                "client_key": "aw02orej4qi6wprp",
                "client_secret": "3330be60bcfc68b75792b4715212baf5",
                "redirect_uri": "http://localhost:8080/callback"
            },
            "feishu": {
                "webhook_url": "",
                "app_id": "cli_a92797b008785bcc"
            },
            "dashscope": {
                "api_key": ""
            }
        }
    
    def _init_components(self):
        """初始化组件"""
        # 初始化抖音授权
        douyin_config = self.config.get("douyin", {})
        self.auth = DouyinAuth(
            client_key=douyin_config.get("client_key", ""),
            client_secret=douyin_config.get("client_secret", ""),
            redirect_uri=douyin_config.get("redirect_uri", "http://localhost:8080/callback")
        )
        
        # 尝试加载已有token
        token_file = "douyin_token.json"
        token_info = self.auth.load_token(token_file)
        if token_info:
            access_token = token_info.get("access_token")
            open_id = token_info.get("open_id")
            if access_token and open_id:
                self.api = DouyinAPI(access_token, open_id)
                print("✅ 已加载抖音授权信息")
        
        # 初始化飞书
        feishu_config = self.config.get("feishu", {})
        self.feishu = FeishuWebhook(
            webhook_url=feishu_config.get("webhook_url"),
            app_id=feishu_config.get("app_id")
        )
        
        # 初始化内容生成器
        dashscope_config = self.config.get("dashscope", {})
        if dashscope_config.get("api_key"):
            self.content_gen = ContentGenerator(api_key=dashscope_config.get("api_key"))
    
    def cmd_auth(self):
        """授权命令"""
        print("\n📱 抖音授权")
        print("=" * 50)
        
        auth_url = self.auth.get_auth_url(state="douyin_ops")
        print(f"\n请访问以下链接进行授权：\n{auth_url}\n")
        
        auth_code = input("授权完成后，请输入返回的code: ").strip()
        
        if not auth_code:
            print("❌ 未输入授权码")
            return
        
        try:
            token_info = self.auth.get_access_token(auth_code)
            self.auth.save_token("douyin_token.json")
            
            access_token = token_info.get("access_token")
            open_id = token_info.get("open_id")
            self.api = DouyinAPI(access_token, open_id)
            
            print("✅ 授权成功！")
            print(f"OpenID: {open_id}")
            
        except Exception as e:
            print(f"❌ 授权失败: {e}")
    
    def cmd_user_info(self):
        """获取用户信息"""
        if not self.api:
            print("❌ 请先完成授权 (python main.py auth)")
            return
        
        try:
            result = self.api.get_user_info()
            data = result.get("data", {})
            
            print("\n👤 用户信息")
            print("=" * 50)
            print(f"昵称: {data.get('nickname', '未知')}")
            print(f"头像: {data.get('avatar', '无')}")
            print(f"性别: {'男' if data.get('gender') == 1 else '女' if data.get('gender') == 2 else '未知'}")
            print(f"地区: {data.get('country', '')} {data.get('province', '')} {data.get('city', '')}")
            
        except Exception as e:
            print(f"❌ 获取失败: {e}")
    
    def cmd_video_list(self):
        """获取视频列表"""
        if not self.api:
            print("❌ 请先完成授权")
            return
        
        try:
            videos = self.api.get_all_videos()
            
            print(f"\n🎬 视频列表 (共{len(videos)}个)")
            print("=" * 50)
            
            for idx, video in enumerate(videos[:10], 1):
                title = video.get("title", "无标题")[:30]
                create_time = video.get("create_time", "")
                print(f"{idx}. {title}... ({create_time})")
            
        except Exception as e:
            print(f"❌ 获取失败: {e}")
    
    def cmd_video_stats(self):
        """获取视频统计"""
        if not self.api:
            print("❌ 请先完成授权")
            return
        
        try:
            stats = self.api.get_video_stats()
            
            print(f"\n📊 视频统计 (共{len(stats)}个)")
            print("=" * 50)
            
            total_plays = 0
            total_likes = 0
            
            for idx, stat in enumerate(stats[:10], 1):
                title = stat.get("title", "无标题")[:30]
                plays = stat.get("play_count", 0)
                likes = stat.get("like_count", 0)
                comments = stat.get("comment_count", 0)
                
                total_plays += plays
                total_likes += likes
                
                print(f"{idx}. {title}...")
                print(f"   👁 {plays}  ❤ {likes}  💬 {comments}")
            
            print(f"\n总计: 👁 {total_plays}  ❤ {total_likes}")
            
        except Exception as e:
            print(f"❌ 获取失败: {e}")
    
    def cmd_hot_spot(self, push: bool = False):
        """
        热点监控
        
        Args:
            push: 是否推送到飞书
        """
        print("\n🔥 抖音热点监控")
        print("=" * 50)
        
        hot_list = self.hot_monitor.fetch_hot_list(use_cache=False)
        
        if not hot_list:
            print("❌ 获取热榜失败")
            return
        
        print(f"\n获取到 {len(hot_list)} 条热榜数据\n")
        
        # 显示热榜
        print(self.hot_monitor.format_for_feishu(hot_list))
        
        # 生成选题建议
        print("\n💡 正在生成选题建议...")
        topics = self.content_gen.generate_topics(
            hot_topics=[h["title"] for h in hot_list[:10]],
            content_type="知识分享",
            count=3
        )
        
        if topics:
            print("\nAI选题建议：")
            for idx, topic in enumerate(topics, 1):
                print(f"\n{idx}. {topic.get('title', '')}")
                print(f"   切入角度：{topic.get('angle', '')}")
                print(f"   目标受众：{topic.get('target_audience', '')}")
        
        # 推送到飞书
        if push and self.feishu.webhook_url:
            print("\n📤 正在推送到飞书...")
            success = self.feishu.send_hot_spot_card(hot_list, topics)
            if success:
                print("✅ 推送成功")
            else:
                print("❌ 推送失败")
    
    def cmd_generate_script(self, topic: str = ""):
        """
        生成视频脚本
        
        Args:
            topic: 选题主题
        """
        if not topic:
            topic = input("\n请输入选题主题: ").strip()
        
        if not topic:
            print("❌ 主题不能为空")
            return
        
        print(f"\n📝 正在生成脚本: {topic}")
        print("=" * 50)
        
        script = self.content_gen.generate_script(
            topic=topic,
            content_points=["引入话题", "核心内容", "总结升华"],
            style="轻松幽默",
            duration=30
        )
        
        if not script:
            print("❌ 生成失败")
            return
        
        print(f"\n📌 视频标题: {script.get('title', '')}")
        print(f"⏱ 时长: {script.get('duration', 0)}秒")
        
        # 钩子
        hook = script.get("hook", {})
        print(f"\n🎣 开头钩子 ({hook.get('time', '')}):")
        print(f"   画面: {hook.get('visual', '')}")
        print(f"   台词: {hook.get('dialogue', '')}")
        
        # 正文
        print(f"\n📖 正文内容:")
        for item in script.get("body", []):
            print(f"\n   [{item.get('time', '')}]")
            print(f"   画面: {item.get('visual', '')}")
            print(f"   台词: {item.get('dialogue', '')}")
        
        # 结尾
        ending = script.get("ending", {})
        print(f"\n🔚 结尾 ({ending.get('time', '')}):")
        print(f"   画面: {ending.get('visual', '')}")
        print(f"   台词: {ending.get('dialogue', '')}")
        print(f"   CTA: {ending.get('cta', '')}")
        
        # 其他建议
        print(f"\n🎵 配乐建议: {script.get('music_suggestion', '')}")
        print(f"🏷 推荐话题: {', '.join(script.get('hashtags', []))}")
    
    def cmd_daily_report(self, push: bool = False):
        """
        生成数据日报
        
        Args:
            push: 是否推送到飞书
        """
        if not self.api:
            print("❌ 请先完成授权")
            return
        
        print("\n📈 生成数据日报...")
        print("=" * 50)
        
        try:
            # 获取用户信息
            user_result = self.api.get_user_info()
            user_info = user_result.get("data", {})
            
            # 获取视频统计
            video_stats = self.api.get_video_stats()
            
            # AI分析
            analysis = self.content_gen.analyze_content_performance(video_stats)
            
            # 显示报告
            print(f"\n账号: {user_info.get('nickname', '未知')}")
            print(f"视频数: {len(video_stats)}")
            
            total_plays = sum(v.get("play_count", 0) for v in video_stats)
            total_likes = sum(v.get("like_count", 0) for v in video_stats)
            print(f"总播放: {total_plays}")
            print(f"总点赞: {total_likes}")
            
            if analysis:
                print(f"\n账号健康度: {analysis.get('account_health', '未知')}")
                print("\n优化建议:")
                for rec in analysis.get("recommendations", [])[:3]:
                    print(f"  • {rec}")
            
            # 推送到飞书
            if push and self.feishu.webhook_url:
                print("\n📤 正在推送到飞书...")
                success = self.feishu.send_video_report(user_info, video_stats, analysis)
                if success:
                    print("✅ 推送成功")
                else:
                    print("❌ 推送失败")
            
        except Exception as e:
            print(f"❌ 生成失败: {e}")
    
    def cmd_config(self):
        """显示配置信息"""
        print("\n⚙️ 系统配置")
        print("=" * 50)
        print(json.dumps(self.config, ensure_ascii=False, indent=2))
    
    def run(self):
        """运行主循环"""
        parser = argparse.ArgumentParser(description="抖音运营系统")
        subparsers = parser.add_subparsers(dest="command", help="可用命令")
        
        # 授权
        subparsers.add_parser("auth", help="抖音授权")
        
        # 用户信息
        subparsers.add_parser("user", help="获取用户信息")
        
        # 视频列表
        subparsers.add_parser("videos", help="获取视频列表")
        
        # 视频统计
        subparsers.add_parser("stats", help="获取视频统计")
        
        # 热点监控
        hot_parser = subparsers.add_parser("hot", help="热点监控")
        hot_parser.add_argument("--push", action="store_true", help="推送到飞书")
        
        # 生成脚本
        script_parser = subparsers.add_parser("script", help="生成视频脚本")
        script_parser.add_argument("--topic", type=str, default="", help="选题主题")
        
        # 数据日报
        report_parser = subparsers.add_parser("report", help="生成数据日报")
        report_parser.add_argument("--push", action="store_true", help="推送到飞书")
        
        # 配置
        subparsers.add_parser("config", help="显示配置")
        
        args = parser.parse_args()
        
        if args.command == "auth":
            self.cmd_auth()
        elif args.command == "user":
            self.cmd_user_info()
        elif args.command == "videos":
            self.cmd_video_list()
        elif args.command == "stats":
            self.cmd_video_stats()
        elif args.command == "hot":
            self.cmd_hot_spot(push=args.push)
        elif args.command == "script":
            self.cmd_generate_script(topic=args.topic)
        elif args.command == "report":
            self.cmd_daily_report(push=args.push)
        elif args.command == "config":
            self.cmd_config()
        else:
            parser.print_help()
            print("\n💡 快速开始:")
            print("  1. python main.py auth          # 抖音授权")
            print("  2. python main.py user          # 查看用户信息")
            print("  3. python main.py hot           # 热点监控")
            print("  4. python main.py report        # 数据日报")


def main():
    """入口函数"""
    ops = DouyinOps()
    ops.run()


if __name__ == "__main__":
    main()
