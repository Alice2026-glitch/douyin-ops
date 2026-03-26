"""
抖音热点监控模块
抓取抖音热榜、热门话题、热门音乐
"""

import json
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
import requests
from bs4 import BeautifulSoup


class HotSpotMonitor:
    """抖音热点监控器"""
    
    # 抖音热榜URL
    HOT_LIST_URL = "https://www.douyin.com/hot"
    
    def __init__(self, cache_file: str = "hot_spot_cache.json"):
        """
        初始化监控器
        
        Args:
            cache_file: 缓存文件路径
        """
        self.cache_file = cache_file
        self._cache: Dict[str, Any] = {}
        self._load_cache()
    
    def _load_cache(self) -> None:
        """加载缓存数据"""
        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                self._cache = json.load(f)
        except FileNotFoundError:
            self._cache = {"last_update": 0, "data": []}
    
    def _save_cache(self) -> None:
        """保存缓存数据"""
        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump(self._cache, f, ensure_ascii=False, indent=2)
    
    def fetch_hot_list(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        """
        获取抖音热榜
        
        Args:
            use_cache: 是否使用缓存（30分钟内）
            
        Returns:
            热榜列表
        """
        # 检查缓存
        if use_cache:
            last_update = self._cache.get("last_update", 0)
            if time.time() - last_update < 1800:  # 30分钟
                return self._cache.get("data", [])
        
        try:
            # 请求热榜页面
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            response = requests.get(self.HOT_LIST_URL, headers=headers, timeout=10)
            response.raise_for_status()
            
            # 解析HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取热榜数据（根据实际页面结构调整）
            hot_items = []
            
            # 尝试多种可能的CSS选择器
            selectors = [
                "[data-e2e='hot-list-item']",
                ".hot-list-item",
                ".challenge-item",
                "[class*='hot']",
                "[class*='trending']"
            ]
            
            for selector in selectors:
                items = soup.select(selector)
                if items:
                    for idx, item in enumerate(items[:50], 1):  # 取前50条
                        title_elem = item.select_one("[class*='title'], [class*='word'], h3, .text")
                        hot_value_elem = item.select_one("[class*='hot'], [class*='heat'], [class*='count']")
                        
                        if title_elem:
                            hot_items.append({
                                "rank": idx,
                                "title": title_elem.get_text(strip=True),
                                "hot_value": hot_value_elem.get_text(strip=True) if hot_value_elem else "0",
                                "url": item.get("href", ""),
                                "timestamp": datetime.now().isoformat()
                            })
                    
                    if hot_items:
                        break
            
            # 如果HTML解析失败，尝试从JS数据中提取
            if not hot_items:
                hot_items = self._extract_from_js(response.text)
            
            # 更新缓存
            self._cache = {
                "last_update": time.time(),
                "data": hot_items
            }
            self._save_cache()
            
            return hot_items
            
        except Exception as e:
            print(f"获取热榜失败: {e}")
            # 失败时返回缓存数据
            return self._cache.get("data", [])
    
    def _extract_from_js(self, html: str) -> List[Dict[str, Any]]:
        """
        从页面JS数据中提取热榜
        
        Args:
            html: 页面HTML
            
        Returns:
            热榜列表
        """
        import re
        
        hot_items = []
        
        # 尝试匹配常见的数据格式
        patterns = [
            r'"word":"([^"]+)".*?"hot_value":(\d+)',
            r'"title":"([^"]+)".*?"heat":(\d+)',
            r'"challenge_name":"([^"]+)".*?"view_count":(\d+)'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, html)
            if matches:
                for idx, (title, hot_value) in enumerate(matches[:50], 1):
                    hot_items.append({
                        "rank": idx,
                        "title": title,
                        "hot_value": hot_value,
                        "url": f"https://www.douyin.com/search/{requests.utils.quote(title)}",
                        "timestamp": datetime.now().isoformat()
                    })
                break
        
        return hot_items
    
    def get_trending_topics(self, count: int = 10) -> List[str]:
        """
        获取热门话题
        
        Args:
            count: 返回数量
            
        Returns:
            话题列表
        """
        hot_list = self.fetch_hot_list()
        return [item["title"] for item in hot_list[:count]]
    
    def get_new_items(self) -> List[Dict[str, Any]]:
        """
        获取新增热榜条目（与上次对比）
        
        Returns:
            新增条目列表
        """
        current = self.fetch_hot_list(use_cache=False)
        previous = self._cache.get("data", [])
        
        previous_titles = {item["title"] for item in previous}
        new_items = [item for item in current if item["title"] not in previous_titles]
        
        return new_items
    
    def format_for_feishu(self, hot_list: List[Dict[str, Any]]) -> str:
        """
        格式化为飞书消息
        
        Args:
            hot_list: 热榜列表
            
        Returns:
            飞书消息文本
        """
        lines = ["🔥 抖音热榜 TOP10", ""]
        
        for item in hot_list[:10]:
            rank_emoji = "🥇" if item["rank"] == 1 else "🥈" if item["rank"] == 2 else "🥉" if item["rank"] == 3 else f"{item['rank']}."
            lines.append(f"{rank_emoji} {item['title']}")
            if item.get("hot_value"):
                lines.append(f"   🔥 {item['hot_value']}")
        
        lines.append("")
        lines.append(f"更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        
        return "\n".join(lines)


if __name__ == "__main__":
    # 测试代码
    monitor = HotSpotMonitor()
    
    print("正在获取抖音热榜...")
    hot_list = monitor.fetch_hot_list(use_cache=False)
    
    print(f"\n获取到 {len(hot_list)} 条热榜数据\n")
    print(monitor.format_for_feishu(hot_list))
