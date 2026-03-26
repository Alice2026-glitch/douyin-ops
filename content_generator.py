"""
AI内容生成模块
基于热点生成选题建议和视频脚本
"""

import json
import os
from typing import List, Dict, Any, Optional
import requests


class ContentGenerator:
    """AI内容生成器"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://coding.dashscope.aliyuncs.com/v1",
        model: str = "qwen3.5-plus"
    ):
        """
        初始化内容生成器
        
        Args:
            api_key: 阿里云百炼API Key（默认从环境变量获取）
            base_url: API基础URL
            model: 模型名称
        """
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
        self.base_url = base_url
        self.model = model
    
    def _call_api(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """
        调用阿里云百炼API
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            
        Returns:
            AI回复内容
        """
        if not self.api_key:
            raise ValueError("API Key未设置")
        
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature
        }
        
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
    
    def generate_topics(
        self,
        hot_topics: List[str],
        content_type: str = "知识分享",
        count: int = 3
    ) -> List[Dict[str, Any]]:
        """
        基于热点生成选题建议
        
        Args:
            hot_topics: 热门话题列表
            content_type: 内容类型（知识分享/娱乐/生活等）
            count: 生成数量
            
        Returns:
            选题建议列表
        """
        topics_text = "\n".join([f"- {t}" for t in hot_topics])
        
        prompt = f"""你是抖音内容策划专家。请基于以下热门话题，为"{content_type}"类型的账号生成{count}个选题建议。

热门话题：
{topics_text}

要求：
1. 结合热点但要有独特角度
2. 适合短视频形式（15-60秒）
3. 有明确的受众群体
4. 预估完播率和互动率

请以JSON格式返回，格式如下：
{{
  "topics": [
    {{
      "title": "选题标题",
      "angle": "切入角度",
      "target_audience": "目标受众",
      "content_points": ["要点1", "要点2", "要点3"],
      "estimated_completion_rate": "高/中/低",
      "estimated_interaction": "高/中/低",
      "why_hot": "为什么这个选题能火"
    }}
  ]
}}

只返回JSON，不要其他内容。"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = self._call_api(messages, temperature=0.8)
            # 提取JSON部分
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]
            
            result = json.loads(json_str.strip())
            return result.get("topics", [])
        except Exception as e:
            print(f"生成选题失败: {e}")
            return []
    
    def generate_script(
        self,
        topic: str,
        content_points: List[str],
        style: str = "轻松幽默",
        duration: int = 30
    ) -> Dict[str, Any]:
        """
        生成视频脚本
        
        Args:
            topic: 选题标题
            content_points: 内容要点
            style: 风格（轻松幽默/专业严谨/情感共鸣等）
            duration: 视频时长（秒）
            
        Returns:
            脚本字典
        """
        points_text = "\n".join([f"- {p}" for p in content_points])
        
        prompt = f"""你是抖音短视频脚本撰写专家。请为以下选题生成一个{duration}秒的脚本。

选题：{topic}
风格：{style}
内容要点：
{points_text}

要求：
1. 开头3秒必须有钩子（吸引注意）
2. 内容紧凑，信息密度高
3. 结尾有互动引导（点赞/关注/评论）
4. 标注每个部分的时间
5. 提供画面描述和台词

请以JSON格式返回：
{{
  "script": {{
    "title": "视频标题",
    "duration": {duration},
    "hook": {{
      "time": "0-3秒",
      "visual": "画面描述",
      "dialogue": "台词"
    }},
    "body": [
      {{
        "time": "时间段",
        "visual": "画面描述",
        "dialogue": "台词"
      }}
    ],
    "ending": {{
      "time": "最后5秒",
      "visual": "画面描述",
      "dialogue": "台词",
      "cta": "行动号召"
    }},
    "music_suggestion": "建议配乐风格",
    "caption_suggestions": ["字幕建议1", "字幕建议2"],
    "hashtags": ["#话题1", "#话题2"]
  }}
}}

只返回JSON，不要其他内容。"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = self._call_api(messages, temperature=0.7)
            # 提取JSON
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]
            
            result = json.loads(json_str.strip())
            return result.get("script", {})
        except Exception as e:
            print(f"生成脚本失败: {e}")
            return {}
    
    def generate_title_variations(self, topic: str, count: int = 5) -> List[str]:
        """
        生成标题变体
        
        Args:
            topic: 主题
            count: 生成数量
            
        Returns:
            标题列表
        """
        prompt = f"""为以下主题生成{count}个抖音视频标题：

主题：{topic}

要求：
1. 有吸引力，能引发好奇
2. 适合抖音风格
3. 长度适中（10-20字）
4. 包含数字或强烈对比效果更好

请直接返回标题列表，每行一个，不要编号。"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = self._call_api(messages, temperature=0.9)
            titles = [line.strip() for line in response.strip().split('\n') if line.strip()]
            return titles[:count]
        except Exception as e:
            print(f"生成标题失败: {e}")
            return []
    
    def analyze_content_performance(
        self,
        video_data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分析内容表现并给出建议
        
        Args:
            video_data: 视频数据列表
            
        Returns:
            分析报告
        """
        # 简化数据
        simplified = []
        for v in video_data[:10]:
            simplified.append({
                "title": v.get("title", "")[:50],
                "play_count": v.get("play_count", 0),
                "like_count": v.get("like_count", 0),
                "comment_count": v.get("comment_count", 0),
                "share_count": v.get("share_count", 0)
            })
        
        data_text = json.dumps(simplified, ensure_ascii=False, indent=2)
        
        prompt = f"""你是抖音数据分析专家。请分析以下视频数据，给出内容优化建议。

视频数据：
{data_text}

请分析：
1. 哪些内容表现最好？为什么？
2. 哪些内容表现不佳？可能原因？
3. 整体账号健康度评估
4. 下一步内容策略建议

以JSON格式返回：
{{
  "analysis": {{
    "top_performing": ["表现好的视频及原因"],
    "underperforming": ["表现差的视频及原因"],
    "account_health": "健康度评估",
    "recommendations": ["建议1", "建议2", "建议3"]
  }}
}}"""

        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = self._call_api(messages, temperature=0.6)
            json_str = response
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0]
            
            result = json.loads(json_str.strip())
            return result.get("analysis", {})
        except Exception as e:
            print(f"分析失败: {e}")
            return {}


if __name__ == "__main__":
    # 测试代码
    print("内容生成模块已加载")
    print("使用方法:")
    print("  generator = ContentGenerator()")
    print("  topics = generator.generate_topics(['热点1', '热点2'])")
    print("  script = generator.generate_script('选题', ['要点1', '要点2'])")
