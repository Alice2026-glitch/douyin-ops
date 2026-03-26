"""
抖音OAuth2.0授权模块
处理授权流程、Token获取与刷新
"""

import json
import time
import urllib.parse
from typing import Optional, Dict, Any
import requests


class DouyinAuth:
    """抖音开放平台授权管理"""
    
    # 抖音OAuth2.0端点
    AUTH_URL = "https://open.douyin.com/platform/oauth/connect"
    TOKEN_URL = "https://open.douyin.com/oauth/access_token"
    REFRESH_URL = "https://open.douyin.com/oauth/refresh_token"
    
    def __init__(self, client_key: str, client_secret: str, redirect_uri: str):
        """
        初始化授权管理器
        
        Args:
            client_key: 抖音应用Client Key
            client_secret: 抖音应用Client Secret
            redirect_uri: 授权回调地址
        """
        self.client_key = client_key
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self._token_info: Optional[Dict[str, Any]] = None
    
    def get_auth_url(self, scope: str = "user_info,video.list", state: str = "") -> str:
        """
        生成授权URL
        
        Args:
            scope: 授权范围，逗号分隔
            state: 状态参数，用于防止CSRF
            
        Returns:
            完整的授权URL
        """
        params = {
            "client_key": self.client_key,
            "response_type": "code",
            "scope": scope,
            "redirect_uri": self.redirect_uri,
            "state": state
        }
        query = urllib.parse.urlencode(params)
        return f"{self.AUTH_URL}?{query}"
    
    def get_access_token(self, auth_code: str) -> Dict[str, Any]:
        """
        用授权码换取Access Token
        
        Args:
            auth_code: 授权回调获取的code
            
        Returns:
            Token信息字典
        """
        params = {
            "client_key": self.client_key,
            "client_secret": self.client_secret,
            "code": auth_code,
            "grant_type": "authorization_code"
        }
        
        response = requests.post(self.TOKEN_URL, params=params)
        response.raise_for_status()
        
        data = response.json()
        if data.get("error_code") != 0:
            raise Exception(f"获取Token失败: {data.get('description')}")
        
        self._token_info = data["data"]
        return self._token_info
    
    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        刷新Access Token
        
        Args:
            refresh_token: 刷新令牌
            
        Returns:
            新的Token信息
        """
        params = {
            "client_key": self.client_key,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        
        response = requests.post(self.REFRESH_URL, params=params)
        response.raise_for_status()
        
        data = response.json()
        if data.get("error_code") != 0:
            raise Exception(f"刷新Token失败: {data.get('description')}")
        
        self._token_info = data["data"]
        return self._token_info
    
    def is_token_expired(self, expires_in: int, obtained_at: float) -> bool:
        """
        检查Token是否即将过期
        
        Args:
            expires_in: Token有效期（秒）
            obtained_at: 获取时间戳
            
        Returns:
            是否过期（提前5分钟判定）
        """
        return time.time() > (obtained_at + expires_in - 300)
    
    def save_token(self, filepath: str) -> None:
        """保存Token到文件"""
        if not self._token_info:
            raise ValueError("没有Token可保存")
        
        data = {
            "token_info": self._token_info,
            "saved_at": time.time()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def load_token(self, filepath: str) -> Optional[Dict[str, Any]]:
        """从文件加载Token"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._token_info = data.get("token_info")
            return self._token_info
        except FileNotFoundError:
            return None


if __name__ == "__main__":
    # 测试代码
    import os
    
    auth = DouyinAuth(
        client_key="aw02orej4qi6wprp",
        client_secret="3330be60bcfc68b75792b4715212baf5",
        redirect_uri="http://localhost:8080/callback"
    )
    
    # 生成授权URL
    auth_url = auth.get_auth_url(state="test")
    print(f"授权URL: {auth_url}")
