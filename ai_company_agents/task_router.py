"""Lightweight task routing helpers for the executive hub."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RouteDecision:
    domain: str
    executor: str
    delegate_chain: list[str]
    approval_policy: str
    reason: str


LEAD_KEYWORDS = ("报价", "客户", "线索", "跟进", "成交", "交付", "合同", "付款")
GROWTH_KEYWORDS = ("内容", "选题", "脚本", "抖音", "小红书", "日报", "复盘", "增长", "发布")
CODEX_KEYWORDS = ("代码", "脚本", "修复", "调试", "本地文件", "浏览器", "桌面操作", "codex", "配置")
RESEARCH_KEYWORDS = ("研究", "分析市场", "交易", "研报", "行情")
TESTING_KEYWORDS = ("测试", "验收", "验证", "qa", "回归")


def classify_request(text: str) -> RouteDecision:
    lowered = text.casefold()

    if _contains_any(lowered, LEAD_KEYWORDS):
        return RouteDecision(
            domain="lead_pipeline",
            executor="main",
            delegate_chain=["main", "lead_intake_agent", "sales_conversion_agent", "delivery_ops_agent", "main"],
            approval_policy="review_before_send" if "报价" in text or "合同" in text or "付款" in text else "auto",
            reason="matched lead, sales, or delivery keywords",
        )

    if _contains_any(lowered, GROWTH_KEYWORDS):
        return RouteDecision(
            domain="growth_center",
            executor="main",
            delegate_chain=["main", "growth_reporting_agent", "douyin_growth_agent", "xiaohongshu_growth_agent", "main"],
            approval_policy="review_before_send" if "发布" in text else "auto",
            reason="matched content or growth keywords",
        )

    if _contains_any(lowered, CODEX_KEYWORDS):
        return RouteDecision(
            domain="codex_execution",
            executor="codex",
            delegate_chain=["main", "cloud", "codex", "main"],
            approval_policy="review_before_live_cutover",
            reason="matched code, local execution, or Codex keywords",
        )

    if _contains_any(lowered, RESEARCH_KEYWORDS):
        return RouteDecision(
            domain="research_only",
            executor="trading",
            delegate_chain=["main", "trading", "main"],
            approval_policy="auto",
            reason="matched research keywords",
        )

    if _contains_any(lowered, TESTING_KEYWORDS):
        return RouteDecision(
            domain="testing_only",
            executor="testing",
            delegate_chain=["main", "testing", "main"],
            approval_policy="auto",
            reason="matched testing keywords",
        )

    return RouteDecision(
        domain="general",
        executor="main",
        delegate_chain=["main"],
        approval_policy="auto",
        reason="fell back to default executive hub routing",
    )


def preview_route(text: str) -> dict[str, object]:
    return asdict(classify_request(text))


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword.casefold() in text for keyword in keywords)
