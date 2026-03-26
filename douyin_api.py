"""
抖音API数据获取模块
获取用户信息、视频列表、视频数据等
"""

import json
from typing import Optional, Dict, Any, List
import requests


class DouyinAPI:
    """抖音开放平台API封装"""
    
    BASE_URL = "https://open.douyin.com"
    
    def __init__(self, access_token: str, open_id: str):
        """
        初始化API客户端
        
        Args:
            access_token: 访问令牌
            open_id: 用户OpenID
        """
        self.access_token = access_token
        self.open_id = open_id
    
    def _get(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """
        发送GET请求
        
        Args:
            endpoint: API端点
            params: 请求参数
            
        Returns:
            响应数据
        """
        url = f"{self.BASE_URL}{endpoint}"
        headers = {
            "access-token": self.access_token
        }
        
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        
        data = response.json()
        if data.get("error_code") != 0:
            raise Exception(f"API错误: {data.get('description')}")
        
        return data
    
    def get_user_info(self) -> Dict[str, Any]:
        """
        获取用户基本信息
        
        Returns:
            用户信息字典
        """
        endpoint = "/oauth/userinfo/"
        params = {"open_id": self.open_id}
        
        return self._get(endpoint, params)
    
    def get_video_list(
        self,
        cursor: int = 0,
        count: int = 20
    ) -> Dict[str, Any]:
        """
        获取用户视频列表
        
        Args:
            cursor: 分页游标
            count: 每页数量（最大20）
            
        Returns:
            视频列表数据
        """
        endpoint = "/video/list/"
        params = {
            "open_id": self.open_id,
            "cursor": cursor,
            "count": min(count, 20)
        }
        
        return self._get(endpoint, params)
    
    def get_video_data(self, item_ids: List[str]) -> Dict[str, Any]:
        """
        获取视频数据（播放量、点赞数等）
        
        Args:
            item_ids: 视频ID列表（最多20个）
            
        Returns:
            视频数据字典
        """
        endpoint = "/video/data/"
        params = {
            "open_id": self.open_id,
            "item_ids": ",".join(item_ids[:20])
        }
        
        return self._get(endpoint, params)
    
    def get_all_videos(self) -> List[Dict[str, Any]]:
        """
        获取用户所有视频
        
        Returns:
            视频列表
        """
        all_videos = []
        cursor = 0
        has_more = True
        
        while has_more:
            result = self.get_video_list(cursor=cursor, count=20)
            data = result.get("data", {})
            
            videos = data.get("list", [])
            all_videos.extend(videos)
            
            has_more = data.get("has_more", False)
            cursor = data.get("cursor", 0)
            
            if not has_more or not videos:
                break
        
        return all_videos
    
    def get_video_stats(self) -> List[Dict[str, Any]]:
        """
        获取所有视频的统计数据
        
        Returns:
            视频统计列表
        """
        videos = self.get_all_videos()
        
        # 分批获取视频数据（每批20个）
        all_stats = []
        for i in range(0, len(videos), 20):
            batch = videos[i:i+20]
            item_ids = [v["item_id"] for v in batch]
            
            result = self.get_video_data(item_ids)
            stats = result.get("data", {}).get("list", [])
            all_stats.extend(stats)
        
        return all_stats


if __name__ == "__main__":
    # 测试代码
    print("抖音API模块已加载")
    print("使用方法:")
    print("  api = DouyinAPI(access_token='xxx', open_id='xxx')")
    print("  user_info = api.get_user_info()")
    print("  videos = api.get_all_videos()")
