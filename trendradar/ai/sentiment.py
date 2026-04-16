# coding=utf-8
"""
舆情情感分析模块

对每个关键词组的新闻标题列表进行情感判断：
- positive  正面
- neutral   中性
- minor     负面-一般
- warning   负面-需关注
- critical  负面-严重
"""

import json
from typing import Dict, List, Optional, Tuple

# 情感等级定义
SENTIMENT_LEVELS = {
    "positive": {"label": "正面", "color": "#059669", "bg": "#d1fae5", "icon": "✅"},
    "neutral":  {"label": "中性", "color": "#6b7280", "bg": "#f3f4f6", "icon": "➖"},
    "minor":    {"label": "负面·一般", "color": "#d97706", "bg": "#fef3c7", "icon": "⚠️"},
    "warning":  {"label": "负面·需关注", "color": "#ea580c", "bg": "#ffedd5", "icon": "🔶"},
    "critical": {"label": "负面·严重", "color": "#dc2626", "bg": "#fee2e2", "icon": "🔴"},
}


def analyze_sentiment_batch(
    groups: List[Dict],
    ai_client,
    max_titles_per_group: int = 5,
) -> Dict[str, str]:
    """
    批量分析多个关键词组的情感倾向，一次 API 调用完成所有组。

    Args:
        groups: stats 列表，每项含 word、titles
        ai_client: AIClient 实例
        max_titles_per_group: 每组最多取几条标题参与分析

    Returns:
        {group_word: sentiment_level} 字典
    """
    if not groups or not ai_client:
        return {}

    # 构建分析输入
    input_lines = []
    for g in groups:
        word = g.get("word", "")
        titles = [t.get("title", "") for t in g.get("titles", [])[:max_titles_per_group] if t.get("title")]
        if not titles:
            continue
        titles_str = " | ".join(titles)
        input_lines.append(f'"{word}": {titles_str}')

    if not input_lines:
        return {}

    input_text = "\n".join(input_lines)

    system_prompt = (
        "你是企业舆情分析助手。对给定的每个监控对象及其相关新闻标题，判断整体情感倾向。\n"
        "情感等级只能从以下5个中选一个：\n"
        "  positive  - 正面（融资、获奖、合作、产品发布等利好）\n"
        "  neutral   - 中性（常规报道、无明显倾向）\n"
        "  minor     - 负面·一般（轻微投诉、小范围质疑、无实质影响）\n"
        "  warning   - 负面·需关注（媒体曝光、监管关注、较多投诉、召回等）\n"
        "  critical  - 负面·严重（重大事故、刑事处罚、大规模危机、倒闭跑路等）\n"
        "只返回 JSON，格式：{\"监控对象名\": \"等级\", ...}，不要任何解释。"
    )

    user_prompt = f"请分析以下监控对象的舆情情感：\n\n{input_text}"

    try:
        response = ai_client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=300,
            temperature=0.1,
        )

        # 解析 JSON
        text = response.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        text = text.strip()

        data = json.loads(text)
        # 校验值合法性
        valid = {k: v for k, v in data.items() if v in SENTIMENT_LEVELS}
        return valid

    except Exception as e:
        print(f"[情感分析] 失败: {e}")
        return {}


def get_sentiment_html(level: Optional[str]) -> str:
    """
    生成情感标签的 HTML 片段，嵌入 word-header 中。

    Args:
        level: 情感等级字符串，None 时返回空字符串

    Returns:
        HTML 字符串
    """
    if not level or level not in SENTIMENT_LEVELS:
        return ""

    info = SENTIMENT_LEVELS[level]
    return (
        f'<span class="sentiment-tag sentiment-{level}" '
        f'style="background:{info["bg"]};color:{info["color"]};">'
        f'{info["icon"]} {info["label"]}</span>'
    )


def get_sentiment_css() -> str:
    """返回情感标签所需的 CSS 样式"""
    return """
            /* 舆情情感标签 */
            .sentiment-tag {
                display: inline-flex;
                align-items: center;
                gap: 3px;
                font-size: 12px;
                font-weight: 600;
                padding: 3px 10px;
                border-radius: 20px;
                white-space: nowrap;
                border: 1px solid currentColor;
                opacity: 0.9;
            }
            .sentiment-critical {
                animation: pulse-red 2s infinite;
            }
            @keyframes pulse-red {
                0%, 100% { box-shadow: 0 0 0 0 rgba(220,38,38,0.3); }
                50%       { box-shadow: 0 0 0 4px rgba(220,38,38,0); }
            }
    """
