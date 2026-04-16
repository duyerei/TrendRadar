# coding=utf-8
"""
HTML 报告渲染模块

提供 HTML 格式的热点新闻报告生成功能
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Callable

from trendradar.report.helpers import html_escape
from trendradar.utils.time import convert_time_for_display
from trendradar.ai.formatter import render_ai_analysis_html_rich


def render_html_content(
    report_data: Dict,
    total_titles: int,
    mode: str = "daily",
    update_info: Optional[Dict] = None,
    *,
    region_order: Optional[List[str]] = None,
    get_time_func: Optional[Callable[[], datetime]] = None,
    rss_items: Optional[List[Dict]] = None,
    rss_new_items: Optional[List[Dict]] = None,
    display_mode: str = "keyword",
    standalone_data: Optional[Dict] = None,
    ai_analysis: Optional[Any] = None,
    show_new_section: bool = True,
    sentiment_map: Optional[Dict[str, str]] = None,
    page_title: str = "热点新闻分析",
    nav_links: Optional[List[Dict]] = None,
) -> str:
    """渲染HTML内容

    Args:
        report_data: 报告数据字典，包含 stats, new_titles, failed_ids, total_new_count
        total_titles: 新闻总数
        mode: 报告模式 ("daily", "current", "incremental")
        update_info: 更新信息（可选）
        region_order: 区域显示顺序列表
        get_time_func: 获取当前时间的函数（可选，默认使用 datetime.now）
        rss_items: RSS 统计条目列表（可选）
        rss_new_items: RSS 新增条目列表（可选）
        display_mode: 显示模式 ("keyword"=按关键词分组, "platform"=按平台分组)
        standalone_data: 独立展示区数据（可选），包含 platforms 和 rss_feeds
        ai_analysis: AI 分析结果对象（可选），AIAnalysisResult 实例
        show_new_section: 是否显示新增热点区域

    Returns:
        渲染后的 HTML 字符串
    """
    # 使用传入的 region_order，若未传入则使用默认顺序（不含 ai_analysis）
    if not region_order:
        region_order = ["new_items", "hotlist", "rss", "standalone"]
    # 始终从渲染中排除 ai_analysis 区域
    region_order = [r for r in region_order if r != "ai_analysis"]

    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>热点新闻分析</title>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js" integrity="sha512-BNaRQnYJYiPSqHHDb58B0yaPfCu+Wgds8Gp/gU33kqBtgNS4tSPHuGibyoeqMV/TJlSKda6FXzoEyYGjTe+vXA==" crossorigin="anonymous" referrerpolicy="no-referrer"></script>
        <style>
            * { box-sizing: border-box; }
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
                margin: 0;
                padding: 24px;
                background: #f8fafc;
                color: #1e293b;
                font-size: 16px;
                line-height: 1.6;
            }

            .container {
                max-width: 1200px;
                margin: 0 auto;
                background: white;
                border-radius: 16px;
                overflow: hidden;
                box-shadow: 0 4px 24px rgba(0,0,0,0.08);
            }

            .header {
                background: linear-gradient(135deg, #1e3a8a 0%, #3730a3 50%, #581c87 100%);
                color: white;
                padding: 48px 40px;
                text-align: center;
                position: relative;
            }

            .save-buttons {
                position: absolute;
                top: 16px;
                right: 16px;
                display: flex;
                gap: 8px;
            }

            .save-btn {
                background: rgba(255, 255, 255, 0.2);
                border: 1px solid rgba(255, 255, 255, 0.3);
                color: white;
                padding: 8px 16px;
                border-radius: 6px;
                cursor: pointer;
                font-size: 13px;
                font-weight: 500;
                transition: all 0.2s ease;
                backdrop-filter: blur(10px);
                white-space: nowrap;
            }

            .save-btn:hover {
                background: rgba(255, 255, 255, 0.3);
                border-color: rgba(255, 255, 255, 0.5);
                transform: translateY(-1px);
            }

            .save-btn:active {
                transform: translateY(0);
            }

            .save-btn:disabled {
                opacity: 0.6;
                cursor: not-allowed;
            }

            /* 页面导航栏 */
            .page-nav {
                display: flex;
                justify-content: center;
                gap: 12px;
                margin: 12px 0 0;
            }
            .page-nav-link {
                color: rgba(255,255,255,0.85);
                background: rgba(255,255,255,0.15);
                border: 1px solid rgba(255,255,255,0.3);
                padding: 6px 18px;
                border-radius: 20px;
                font-size: 13px;
                font-weight: 500;
                text-decoration: none;
                transition: all 0.2s;
            }
            .page-nav-link:hover {
                background: rgba(255,255,255,0.28);
                color: white;
            }

            .header-title {
                font-size: 32px;
                font-weight: 800;
                margin: 0 0 24px 0;
                letter-spacing: -0.5px;
            }

            .header-info {
                display: grid;
                grid-template-columns: repeat(4, 1fr);
                gap: 24px;
                font-size: 15px;
                opacity: 0.95;
                max-width: 800px;
                margin: 0 auto;
            }

            .info-item {
                text-align: center;
            }

            .info-label {
                display: block;
                font-size: 12px;
                opacity: 0.8;
                margin-bottom: 4px;
            }

            .info-value {
                font-weight: 600;
                font-size: 16px;
            }

            .content {
                padding: 40px;
            }

            /* 热榜两栏布局 */
            .hotlist-grid {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 20px;
                align-items: start;
            }

            @media (max-width: 768px) {
                .hotlist-grid { grid-template-columns: 1fr; }
            }

            .word-group {
                margin-bottom: 0;
                background: #fafafa;
                border-radius: 12px;
                padding: 20px;
                break-inside: avoid;
            }

            .word-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 16px;
                padding-bottom: 8px;
                border-bottom: 1px solid #f0f0f0;
                flex-wrap: wrap;
                gap: 8px;
            }

            .word-info {
                display: flex;
                align-items: center;
                gap: 10px;
                flex-wrap: wrap;
            }

            .word-name {
                font-size: 18px;
                font-weight: 700;
                color: #1a1a1a;
            }

            .word-count {
                color: #666;
                font-size: 13px;
                font-weight: 500;
            }

            .word-count.hot { color: #dc2626; font-weight: 600; }
            .word-count.warm { color: #ea580c; font-weight: 600; }

            .word-index {
                color: #999;
                font-size: 12px;
                margin-left: auto;
            }

            /* 舆情情感标签 */
            .sentiment-tag {
                display: inline-flex;
                align-items: center;
                gap: 3px;
                font-size: 11px;
                font-weight: 600;
                padding: 3px 9px;
                border-radius: 20px;
                white-space: nowrap;
                border: 1px solid currentColor;
            }
            .sentiment-critical {
                animation: pulse-red 2s infinite;
            }
            @keyframes pulse-red {
                0%, 100% { box-shadow: 0 0 0 0 rgba(220,38,38,0.3); }
                50%       { box-shadow: 0 0 0 4px rgba(220,38,38,0); }
            }

            .news-item {
                margin-bottom: 12px;
                padding: 16px;
                background: white;
                border-radius: 8px;
                border: 1px solid #e5e7eb;
                display: flex;
                gap: 12px;
                align-items: center;
                transition: all 0.2s ease;
            }
            
            .news-item:hover {
                border-color: #c7d2fe;
                box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            }

            .news-item:last-child {
                border-bottom: none;
            }

            .news-item.new::after {
                content: "NEW";
                position: absolute;
                top: 12px;
                right: 0;
                background: #fbbf24;
                color: #92400e;
                font-size: 9px;
                font-weight: 700;
                padding: 3px 6px;
                border-radius: 4px;
                letter-spacing: 0.5px;
            }

            .news-number {
                color: #999;
                font-size: 13px;
                font-weight: 600;
                min-width: 20px;
                text-align: center;
                flex-shrink: 0;
                background: #f8f9fa;
                border-radius: 50%;
                width: 24px;
                height: 24px;
                display: flex;
                align-items: center;
                justify-content: center;
                align-self: flex-start;
                margin-top: 8px;
            }

            .news-content {
                flex: 1;
                min-width: 0;
                padding-right: 40px;
            }

            .news-item.new .news-content {
                padding-right: 50px;
            }

            .news-header {
                display: flex;
                align-items: center;
                gap: 8px;
                margin-bottom: 8px;
                flex-wrap: wrap;
            }

            .source-name {
                color: #666;
                font-size: 12px;
                font-weight: 500;
            }

            .keyword-tag {
                color: #2563eb;
                font-size: 12px;
                font-weight: 500;
                background: #eff6ff;
                padding: 2px 6px;
                border-radius: 4px;
            }

            .rank-num {
                color: #fff;
                background: #6b7280;
                font-size: 10px;
                font-weight: 700;
                padding: 2px 6px;
                border-radius: 10px;
                min-width: 18px;
                text-align: center;
            }

            .rank-num.top { background: #dc2626; }
            .rank-num.high { background: #ea580c; }

            .time-info {
                color: #999;
                font-size: 11px;
            }

            .count-info {
                color: #059669;
                font-size: 11px;
                font-weight: 500;
            }

            .news-title {
                font-size: 16px;
                line-height: 1.5;
                color: #1a1a1a;
                margin: 0;
            }

            .news-link {
                color: #2563eb;
                text-decoration: none;
            }

            .news-link:hover {
                text-decoration: underline;
            }

            .news-link:visited {
                color: #7c3aed;
            }

            /* 通用区域分割线样式 */
            .section-divider {
                margin-top: 32px;
                padding-top: 24px;
                border-top: 2px solid #e5e7eb;
            }

            /* 热榜统计区样式 */
            .hotlist-section {
                /* 默认无边框，由 section-divider 动态添加 */
            }

            .new-section {
                margin-top: 40px;
                padding-top: 24px;
            }

            .new-section-title {
                color: #1a1a1a;
                font-size: 16px;
                font-weight: 600;
                margin: 0 0 20px 0;
            }

            .new-source-group {
                margin-bottom: 24px;
            }

            .new-source-title {
                color: #666;
                font-size: 13px;
                font-weight: 500;
                margin: 0 0 12px 0;
                padding-bottom: 6px;
                border-bottom: 1px solid #f5f5f5;
            }

            .new-item {
                display: flex;
                align-items: center;
                gap: 12px;
                padding: 8px 0;
                border-bottom: 1px solid #f9f9f9;
            }

            .new-item:last-child {
                border-bottom: none;
            }

            .new-item-number {
                color: #999;
                font-size: 12px;
                font-weight: 600;
                min-width: 18px;
                text-align: center;
                flex-shrink: 0;
                background: #f8f9fa;
                border-radius: 50%;
                width: 20px;
                height: 20px;
                display: flex;
                align-items: center;
                justify-content: center;
            }

            .new-item-rank {
                color: #fff;
                background: #6b7280;
                font-size: 10px;
                font-weight: 700;
                padding: 3px 6px;
                border-radius: 8px;
                min-width: 20px;
                text-align: center;
                flex-shrink: 0;
            }

            .new-item-rank.top { background: #dc2626; }
            .new-item-rank.high { background: #ea580c; }

            .new-item-content {
                flex: 1;
                min-width: 0;
            }

            .new-item-title {
                font-size: 14px;
                line-height: 1.4;
                color: #1a1a1a;
                margin: 0;
            }

            .error-section {
                background: #fef2f2;
                border: 1px solid #fecaca;
                border-radius: 8px;
                padding: 16px;
                margin-bottom: 24px;
            }

            .error-title {
                color: #dc2626;
                font-size: 14px;
                font-weight: 600;
                margin: 0 0 8px 0;
            }

            .error-list {
                list-style: none;
                padding: 0;
                margin: 0;
            }

            .error-item {
                color: #991b1b;
                font-size: 13px;
                padding: 2px 0;
                font-family: 'SF Mono', Consolas, monospace;
            }

            .footer {
                margin-top: 32px;
                padding: 20px 24px;
                background: #f8f9fa;
                border-top: 1px solid #e5e7eb;
                text-align: center;
            }

            .footer-content {
                font-size: 13px;
                color: #6b7280;
                line-height: 1.6;
            }

            .footer-link {
                color: #4f46e5;
                text-decoration: none;
                font-weight: 500;
                transition: color 0.2s ease;
            }

            .footer-link:hover {
                color: #7c3aed;
                text-decoration: underline;
            }

            .project-name {
                font-weight: 600;
                color: #374151;
            }

            @media (max-width: 480px) {
                body { padding: 12px; }
                .header { padding: 24px 20px; }
                .content { padding: 20px; }
                .footer { padding: 16px 20px; }
                .header-info { grid-template-columns: 1fr; gap: 12px; }
                .news-header { gap: 6px; }
                .news-content { padding-right: 45px; }
                .news-item { gap: 8px; }
                .new-item { gap: 8px; }
                .news-number { width: 20px; height: 20px; font-size: 12px; }
                .save-buttons {
                    position: static;
                    margin-bottom: 16px;
                    display: flex;
                    gap: 8px;
                    justify-content: center;
                    flex-direction: column;
                    width: 100%;
                }
                .save-btn {
                    width: 100%;
                }
            }

            /* RSS 订阅内容样式 */
            .rss-section {
                margin-top: 32px;
                padding-top: 24px;
            }

            .rss-section-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 20px;
            }

            .rss-section-title {
                font-size: 18px;
                font-weight: 600;
                color: #059669;
            }

            .rss-section-count {
                color: #6b7280;
                font-size: 14px;
            }

            .feed-group {
                margin-bottom: 24px;
            }

            .feed-group:last-child {
                margin-bottom: 0;
            }

            .feed-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 12px;
                padding-bottom: 8px;
                border-bottom: 2px solid #10b981;
            }

            .feed-name {
                font-size: 15px;
                font-weight: 600;
                color: #059669;
            }

            .feed-count {
                color: #666;
                font-size: 13px;
                font-weight: 500;
            }

            .rss-item {
                margin-bottom: 12px;
                padding: 14px;
                background: #f0fdf4;
                border-radius: 8px;
                border-left: 3px solid #10b981;
            }

            .rss-item:last-child {
                margin-bottom: 0;
            }

            .rss-meta {
                display: flex;
                align-items: center;
                gap: 12px;
                margin-bottom: 6px;
                flex-wrap: wrap;
            }

            .rss-time {
                color: #6b7280;
                font-size: 12px;
            }

            .rss-author {
                color: #059669;
                font-size: 12px;
                font-weight: 500;
            }

            .rss-title {
                font-size: 14px;
                line-height: 1.5;
                margin-bottom: 6px;
            }

            .rss-link {
                color: #1f2937;
                text-decoration: none;
                font-weight: 500;
            }

            .rss-link:hover {
                color: #059669;
                text-decoration: underline;
            }

            .rss-summary {
                font-size: 13px;
                color: #6b7280;
                line-height: 1.5;
                margin: 0;
                display: -webkit-box;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
                overflow: hidden;
            }

            /* ===== 四大板块样式 ===== */
            .section-card {
                margin-bottom: 32px;
                background: white;
                border-radius: 16px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.06);
                overflow: hidden;
                border: 1px solid #e2e8f0;
            }

            .section-header {
                display: flex;
                align-items: center;
                gap: 16px;
                padding: 20px 24px;
                background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
                border-bottom: 1px solid #e2e8f0;
            }

            .section-icon {
                width: 48px;
                height: 48px;
                border-radius: 12px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 24px;
                flex-shrink: 0;
            }

            .section-icon.domestic {
                background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%);
                color: white;
            }

            .section-icon.finance {
                background: linear-gradient(135deg, #059669 0%, #047857 100%);
                color: white;
            }

            .section-icon.tech {
                background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
                color: white;
            }

            .section-icon.crypto {
                background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
                color: white;
            }

            .section-title-group {
                flex: 1;
            }

            .section-title {
                font-size: 22px;
                font-weight: 700;
                color: #1e293b;
                margin-bottom: 4px;
            }

            .section-subtitle {
                font-size: 14px;
                color: #64748b;
            }

            .section-count {
                font-size: 15px;
                color: #64748b;
                background: white;
                padding: 6px 14px;
                border-radius: 20px;
                border: 1px solid #e2e8f0;
            }

            .section-body {
                padding: 20px 24px;
            }

            /* 板块AI分析样式 */
            .section-ai-analysis {
                margin: 16px 24px 20px;
                padding: 16px 20px;
                background: linear-gradient(135deg, #eff6ff 0%, #f0f9ff 100%);
                border-radius: 12px;
                border-left: 4px solid #3b82f6;
            }

            .section-ai-details {
                margin: 0;
            }

            .section-ai-details summary {
                list-style: none;
                cursor: pointer;
                user-select: none;
            }

            .section-ai-details summary::-webkit-details-marker {
                display: none;
            }

            .section-ai-title {
                font-size: 14px;
                font-weight: 600;
                color: #2563eb;
                margin-bottom: 8px;
                display: flex;
                align-items: center;
                gap: 6px;
            }

            .section-ai-chevron {
                margin-left: auto;
                font-size: 12px;
                color: #64748b;
            }

            .section-ai-content {
                font-size: 15px;
                line-height: 1.75;
                color: #334155;
            }

            .ai-paragraph {
                margin: 10px 0;
            }

            .ai-heading {
                margin: 14px 0 8px;
                font-size: 14px;
                font-weight: 700;
                color: #1e40af;
            }

            .ai-list {
                margin: 8px 0 12px;
                padding-left: 18px;
            }

            .ai-list li {
                margin: 6px 0;
            }

            /* 板块来源切换 */
            .source-tabs {
                display: flex;
                gap: 8px;
                flex-wrap: wrap;
                margin-bottom: 12px;
                padding: 4px;
                background: #f1f5f9;
                border-radius: 10px;
            }

            .source-tab {
                border: 1px solid transparent;
                background: transparent;
                color: #64748b;
                font-size: 12px;
                font-weight: 600;
                padding: 8px 12px;
                border-radius: 8px;
                cursor: pointer;
                transition: all 0.15s ease;
                white-space: nowrap;
            }

            .source-tab:hover {
                background: rgba(255,255,255,0.8);
                color: #334155;
            }

            .source-tab.active {
                background: white;
                color: #1e40af;
                border-color: #c7d2fe;
                box-shadow: 0 1px 2px rgba(0,0,0,0.05);
            }

            .source-panel {
                display: none;
            }

            .source-panel.active {
                display: block;
            }

            /* 板块内新闻列表 */
            .section-news-list {
                display: flex;
                flex-direction: column;
                gap: 12px;
            }

            .section-news-item {
                display: flex;
                align-items: flex-start;
                gap: 12px;
                padding: 12px 16px;
                background: #f8fafc;
                border-radius: 10px;
                transition: all 0.2s ease;
            }

            .section-news-item:hover {
                background: #f1f5f9;
                transform: translateX(4px);
            }

            .news-rank {
                width: 28px;
                height: 28px;
                border-radius: 6px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 12px;
                font-weight: 700;
                flex-shrink: 0;
                color: white;
            }

            .news-rank.top3 { background: linear-gradient(135deg, #dc2626, #b91c1c); }
            .news-rank.top10 { background: linear-gradient(135deg, #ea580c, #c2410c); }
            .news-rank.normal { background: linear-gradient(135deg, #64748b, #475569); }

            .news-info {
                flex: 1;
                min-width: 0;
            }

            .news-title-line {
                font-size: 16px;
                line-height: 1.65;
                color: #1e293b;
                margin-bottom: 4px;
                font-weight: 500;
            }

            .news-title-line a {
                color: inherit;
                text-decoration: none;
            }

            .news-title-line a:hover {
                color: #2563eb;
                text-decoration: underline;
            }

            .news-meta-line {
                display: flex;
                gap: 12px;
                font-size: 13px;
                color: #94a3b8;
            }

            .news-tag {
                padding: 2px 8px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 500;
            }

            .news-tag.domestic { background: #fee2e2; color: #dc2626; }
            .news-tag.finance { background: #d1fae5; color: #059669; }
            .news-tag.tech { background: #dbeafe; color: #2563eb; }
            .news-tag.crypto { background: #fef3c7; color: #d97706; }

            /* 资讯来源标签 */
            .source-tag {
                font-size: 13px;
                color: #64748b;
            }
            .standalone-section {
                margin-top: 32px;
                padding-top: 24px;
            }

            .standalone-section-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 20px;
            }

            .standalone-section-title {
                font-size: 18px;
                font-weight: 600;
                color: #059669;
            }

            .standalone-section-count {
                color: #6b7280;
                font-size: 14px;
            }

            .standalone-group {
                margin-bottom: 40px;
            }

            .standalone-group:last-child {
                margin-bottom: 0;
            }

            .standalone-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 20px;
                padding-bottom: 8px;
                border-bottom: 1px solid #f0f0f0;
            }

            .standalone-name {
                font-size: 17px;
                font-weight: 600;
                color: #1a1a1a;
            }

            .standalone-count {
                color: #666;
                font-size: 13px;
                font-weight: 500;
            }

            /* AI 分析区块样式（保留以兼容旧数据，但不再渲染） */
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div class="save-buttons">
                    <button class="save-btn" onclick="saveAsImage()">保存为图片</button>
                    <button class="save-btn" onclick="saveAsMultipleImages()">分段保存</button>
                </div>
                <div class="header-title">""" + html_escape(page_title) + """</div>"""

    # 导航栏（页面切换）
    if nav_links:
        html += """
                <div class="page-nav">"""
        for link in nav_links:
            html += f'<a href="{html_escape(link["href"])}" class="page-nav-link">{html_escape(link["label"])}</a>'
        html += """
                </div>"""

    html += """
                <div class="header-info">
                    <div class="info-item">
                        <span class="info-label">报告类型</span>
                        <span class="info-value">"""

    # 处理报告类型显示（根据 mode 直接显示）
    if mode == "current":
        html += "当前榜单"
    elif mode == "incremental":
        html += "增量分析"
    else:
        html += "全天汇总"

    html += """</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">新闻总数</span>
                        <span class="info-value">"""

    html += f"{total_titles} 条"

    # 计算筛选后的热点新闻数量
    hot_news_count = sum(len(stat["titles"]) for stat in report_data["stats"])

    html += """</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">热点新闻</span>
                        <span class="info-value">"""

    html += f"{hot_news_count} 条"

    html += """</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">生成时间</span>
                        <span class="info-value">"""

    # 使用提供的时间函数或默认 datetime.now
    if get_time_func:
        now = get_time_func()
    else:
        now = datetime.now()
    html += now.strftime("%m-%d %H:%M")

    html += """</span>
                    </div>
                </div>
            </div>

            <div class="content">"""

    # 处理失败ID错误信息
    if report_data["failed_ids"]:
        html += """
                <div class="error-section">
                    <div class="error-title">⚠️ 请求失败的平台</div>
                    <ul class="error-list">"""
        for id_value in report_data["failed_ids"]:
            html += f'<li class="error-item">{html_escape(id_value)}</li>'
        html += """
                    </ul>
                </div>"""

    # 生成热点词汇统计部分的HTML
    stats_html = ""
    if report_data["stats"]:
        total_count = len(report_data["stats"])
        # 两栏 grid 容器开始
        stats_html += '<div class="hotlist-grid">'

        for i, stat in enumerate(report_data["stats"], 1):
            count = stat["count"]

            # 确定热度等级
            if count >= 10:
                count_class = "hot"
            elif count >= 5:
                count_class = "warm"
            else:
                count_class = ""

            escaped_word = html_escape(stat["word"])

            # 情感标签
            sentiment_html = ""
            if sentiment_map:
                level = sentiment_map.get(stat["word"], "")
                if level:
                    from trendradar.ai.sentiment import SENTIMENT_LEVELS
                    info = SENTIMENT_LEVELS.get(level, {})
                    if info:
                        sentiment_html = (
                            f'<span class="sentiment-tag sentiment-{level}" '
                            f'style="background:{info["bg"]};color:{info["color"]};">'
                            f'{info["icon"]} {info["label"]}</span>'
                        )

            stats_html += f"""
                <div class="word-group">
                    <div class="word-header">
                        <div class="word-info">
                            <div class="word-name">{escaped_word}</div>
                            <div class="word-count {count_class}">{count} 条</div>
                            {sentiment_html}
                        </div>
                        <div class="word-index">{i}/{total_count}</div>
                    </div>"""

            # 处理每个词组下的新闻标题，给每条新闻标上序号
            for j, title_data in enumerate(stat["titles"], 1):
                is_new = title_data.get("is_new", False)
                new_class = "new" if is_new else ""

                stats_html += f"""
                    <div class="news-item {new_class}">
                        <div class="news-number">{j}</div>
                        <div class="news-content">
                            <div class="news-header">"""

                # 根据 display_mode 决定显示来源还是关键词
                if display_mode == "keyword":
                    # keyword 模式：显示来源
                    stats_html += f'<span class="source-name">{html_escape(title_data["source_name"])}</span>'
                else:
                    # platform 模式：显示关键词
                    matched_keyword = title_data.get("matched_keyword", "")
                    if matched_keyword:
                        stats_html += f'<span class="keyword-tag">[{html_escape(matched_keyword)}]</span>'

                # 处理排名显示
                ranks = title_data.get("ranks", [])
                if ranks:
                    min_rank = min(ranks)
                    max_rank = max(ranks)
                    rank_threshold = title_data.get("rank_threshold", 10)

                    # 确定排名等级
                    if min_rank <= 3:
                        rank_class = "top"
                    elif min_rank <= rank_threshold:
                        rank_class = "high"
                    else:
                        rank_class = ""

                    if min_rank == max_rank:
                        rank_text = str(min_rank)
                    else:
                        rank_text = f"{min_rank}-{max_rank}"

                    stats_html += f'<span class="rank-num {rank_class}">{rank_text}</span>'

                # 处理时间显示
                time_display = title_data.get("time_display", "")
                if time_display:
                    # 简化时间显示格式，将波浪线替换为~
                    simplified_time = (
                        time_display.replace(" ~ ", "~")
                        .replace("[", "")
                        .replace("]", "")
                    )
                    stats_html += (
                        f'<span class="time-info">{html_escape(simplified_time)}</span>'
                    )

                # 处理出现次数
                count_info = title_data.get("count", 1)
                if count_info > 1:
                    stats_html += f'<span class="count-info">{count_info}次</span>'

                stats_html += """
                            </div>
                            <div class="news-title">"""

                # 处理标题和链接
                escaped_title = html_escape(title_data["title"])
                link_url = title_data.get("mobile_url") or title_data.get("url", "")

                if link_url:
                    escaped_url = html_escape(link_url)
                    stats_html += f'<a href="{escaped_url}" target="_blank" class="news-link">{escaped_title}</a>'
                else:
                    stats_html += escaped_title

                stats_html += """
                            </div>
                        </div>
                    </div>"""

            stats_html += """
                </div>"""

        # 关闭两栏 grid 容器
        stats_html += '</div>'

    # 给热榜统计添加外层包装
    if stats_html:
        stats_html = f"""
                <div class="hotlist-section">{stats_html}
                </div>"""

    # 生成新增新闻区域的HTML
    new_titles_html = ""
    if show_new_section and report_data["new_titles"]:
        new_titles_html += f"""
                <div class="new-section">
                    <div class="new-section-title">本次新增热点 (共 {report_data['total_new_count']} 条)</div>"""

        for source_data in report_data["new_titles"]:
            escaped_source = html_escape(source_data["source_name"])
            titles_count = len(source_data["titles"])

            new_titles_html += f"""
                    <div class="new-source-group">
                        <div class="new-source-title">{escaped_source} · {titles_count}条</div>"""

            # 为新增新闻也添加序号
            for idx, title_data in enumerate(source_data["titles"], 1):
                ranks = title_data.get("ranks", [])

                # 处理新增新闻的排名显示
                rank_class = ""
                if ranks:
                    min_rank = min(ranks)
                    if min_rank <= 3:
                        rank_class = "top"
                    elif min_rank <= title_data.get("rank_threshold", 10):
                        rank_class = "high"

                    if len(ranks) == 1:
                        rank_text = str(ranks[0])
                    else:
                        rank_text = f"{min(ranks)}-{max(ranks)}"
                else:
                    rank_text = "?"

                new_titles_html += f"""
                        <div class="new-item">
                            <div class="new-item-number">{idx}</div>
                            <div class="new-item-rank {rank_class}">{rank_text}</div>
                            <div class="new-item-content">
                                <div class="new-item-title">"""

                # 处理新增新闻的链接
                escaped_title = html_escape(title_data["title"])
                link_url = title_data.get("mobile_url") or title_data.get("url", "")

                if link_url:
                    escaped_url = html_escape(link_url)
                    new_titles_html += f'<a href="{escaped_url}" target="_blank" class="news-link">{escaped_title}</a>'
                else:
                    new_titles_html += escaped_title

                new_titles_html += """
                                </div>
                            </div>
                        </div>"""

            new_titles_html += """
                    </div>"""

        new_titles_html += """
                </div>"""

    # 生成 RSS 统计内容
    def render_rss_stats_html(stats: List[Dict], title: str = "RSS 订阅更新") -> str:
        """渲染 RSS 统计区块 HTML

        Args:
            stats: RSS 分组统计列表，格式与热榜一致：
                [
                    {
                        "word": "关键词",
                        "count": 5,
                        "titles": [
                            {
                                "title": "标题",
                                "source_name": "Feed 名称",
                                "time_display": "12-29 08:20",
                                "url": "...",
                                "is_new": True/False
                            }
                        ]
                    }
                ]
            title: 区块标题

        Returns:
            渲染后的 HTML 字符串
        """
        if not stats:
            return ""

        # 计算总条目数
        total_count = sum(stat.get("count", 0) for stat in stats)
        if total_count == 0:
            return ""

        rss_html = f"""
                <div class="rss-section">
                    <div class="rss-section-header">
                        <div class="rss-section-title">{title}</div>
                        <div class="rss-section-count">{total_count} 条</div>
                    </div>"""

        # 按关键词分组渲染（与热榜格式一致）
        for stat in stats:
            keyword = stat.get("word", "")
            titles = stat.get("titles", [])
            if not titles:
                continue

            keyword_count = len(titles)

            rss_html += f"""
                    <div class="feed-group">
                        <div class="feed-header">
                            <div class="feed-name">{html_escape(keyword)}</div>
                            <div class="feed-count">{keyword_count} 条</div>
                        </div>"""

            for title_data in titles:
                item_title = title_data.get("title", "")
                url = title_data.get("url", "")
                time_display = title_data.get("time_display", "")
                source_name = title_data.get("source_name", "")
                is_new = title_data.get("is_new", False)

                rss_html += """
                        <div class="rss-item">
                            <div class="rss-meta">"""

                if time_display:
                    rss_html += f'<span class="rss-time">{html_escape(time_display)}</span>'

                if source_name:
                    rss_html += f'<span class="rss-author">{html_escape(source_name)}</span>'

                if is_new:
                    rss_html += '<span class="rss-author" style="color: #dc2626;">NEW</span>'

                rss_html += """
                            </div>
                            <div class="rss-title">"""

                escaped_title = html_escape(item_title)
                if url:
                    escaped_url = html_escape(url)
                    rss_html += f'<a href="{escaped_url}" target="_blank" class="rss-link">{escaped_title}</a>'
                else:
                    rss_html += escaped_title

                rss_html += """
                            </div>
                        </div>"""

            rss_html += """
                    </div>"""

        rss_html += """
                </div>"""
        return rss_html

    # 生成独立展示区内容 - 四大板块（四个框）
    def render_standalone_html(data: Optional[Dict]) -> str:
        """渲染独立展示区 HTML（四大板块：国内头条/全球AI科技头条/全球财经头条/币圈头条）

        Args:
            data: 独立展示数据，格式：
                {
                    "platforms": [...],
                    "rss_feeds": [...],
                    "section_analyses": {  # 各板块AI分析
                        "domestic": "分析文本",
                        "finance": "分析文本",
                        "tech": "分析文本",
                        "crypto": "分析文本"
                    }
                }

        Returns:
            渲染后的 HTML 字符串
        """
        if not data:
            return ""

        platforms = data.get("platforms", [])
        rss_feeds = data.get("rss_feeds", [])
        section_analyses = data.get("section_analyses", {})

        if not platforms and not rss_feeds:
            return ""

        # ===== 定义四大板块分类（仅展示四块，未归类的 RSS 不展示，保持简洁） =====
        # 国内头条 - 国内平台热榜
        DOMESTIC_PLATFORM_IDS = {
            "toutiao",
            "baidu",
            "weibo",
            "zhihu",
            "douyin",
            "tieba",
            "bilibili-hot-search",
            "thepaper",
            "ifeng",
        }

        # 全球财经头条 - 财经平台热榜 + 财经资讯 RSS
        FINANCE_PLATFORM_IDS = {"cls-hot", "wallstreetcn-hot"}

        # 全球财经头条 - 财经资讯 RSS
        GLOBAL_FINANCE_RSS_IDS = {"yahoo-finance", "reuters"}

        # 全球 AI 科技头条 - 科技/AI RSS + X 热榜
        GLOBAL_AI_TECH_RSS_IDS = {
            "hacker-news",
            "techcrunch",
            "the-verge",
            "wired",
            "ars-technica",
            "bbc-tech",
            "ai-arxiv",
            "x-trending",  # X(Twitter) 热榜
        }

        # 币圈头条 - 加密货币 RSS
        CRYPTO_RSS_IDS = {"coindesk", "cointelegraph"}

        # ===== 过滤垃圾标题关键词 =====
        SPAM_KEYWORDS = [
            "优惠", "促销", "打折", "满减", "优惠券", "限时", "秒杀",
            "点击领取", "立即抢购", "免费领", "0元", "特价", "清仓",
            "甩卖", "买一送一", "第二件半价", "充值", "返现", "红包",
            "广告", "推广", "赞助", "推广链接", " Affiliate", "ad ",
            "click here", "limited time", "sale", "discount", "coupon"
        ]

        def is_valid_title(title: str) -> bool:
            """检查标题是否有效（非广告/推广）"""
            if not title:
                return False
            title_lower = title.lower()
            for keyword in SPAM_KEYWORDS:
                if keyword in title_lower or keyword in title:
                    return False
            return True

        # ===== 分类并过滤数据 =====
        def filter_source_items(source: Dict) -> Optional[Dict]:
            filtered_items = []
            for news in source.get("items", []):
                if is_valid_title(news.get("title", "")):
                    filtered_items.append(news)
            if not filtered_items:
                return None
            return {**source, "items": filtered_items}

        # 国内头条：仅平台
        domestic_items: List[Dict] = []
        for platform in platforms:
            platform_id = platform.get("id", "")
            if platform_id and platform_id not in DOMESTIC_PLATFORM_IDS:
                continue
            filtered = filter_source_items(platform)
            if filtered:
                domestic_items.append(filtered)

        # 财经头条：平台热榜（保证有内容）
        global_finance_items: List[Dict] = []
        for platform in platforms:
            platform_id = platform.get("id", "")
            if platform_id and platform_id not in FINANCE_PLATFORM_IDS:
                continue
            filtered = filter_source_items(platform)
            if filtered:
                global_finance_items.append(filtered)

        # RSS 分类到三个全球板块
        global_ai_tech_items: List[Dict] = []
        crypto_items: List[Dict] = []

        for feed in rss_feeds:
            feed_id = feed.get("id", "")
            filtered = filter_source_items(feed)
            if not filtered:
                continue

            if feed_id in GLOBAL_AI_TECH_RSS_IDS:
                global_ai_tech_items.append(filtered)
            elif feed_id in GLOBAL_FINANCE_RSS_IDS:
                global_finance_items.append(filtered)
            elif feed_id in CRYPTO_RSS_IDS:
                crypto_items.append(filtered)

        # 计算各板块数量
        def count_news(items):
            return sum(len(item.get("items", [])) for item in items)

        counts = {
            "domestic": count_news(domestic_items),
            "finance": count_news(global_finance_items),
            "tech": count_news(global_ai_tech_items),
            "crypto": count_news(crypto_items)
        }

        total_count = sum(counts.values())
        if total_count == 0:
            return ""

        # ===== 渲染板块 =====
        display_limit = 15

        def format_ai_text(text: str) -> str:
            if not text:
                return ""
            lines = [l.rstrip() for l in str(text).splitlines()]
            html_parts: List[str] = []
            in_list = False

            def close_list() -> None:
                nonlocal in_list
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False

            for raw in lines:
                line = raw.strip()
                if not line:
                    close_list()
                    continue

                if line.startswith("###") or line.startswith("##"):
                    close_list()
                    title = line.lstrip("#").strip()
                    html_parts.append(f'<div class="ai-heading">{html_escape(title)}</div>')
                    continue

                is_bullet = line.startswith("-") or line.startswith("•")
                is_numbered = False
                if len(line) >= 2 and line[0].isdigit() and (line[1] in [".", "、", ")"]):
                    is_numbered = True

                if is_bullet or is_numbered:
                    if not in_list:
                        html_parts.append('<ul class="ai-list">')
                        in_list = True
                    content = line.lstrip("-•").strip()
                    html_parts.append(f"<li>{html_escape(content)}</li>")
                    continue

                close_list()
                html_parts.append(f'<div class="ai-paragraph">{html_escape(line)}</div>')

            close_list()
            return "\n".join(html_parts)

        def resolve_section_analysis(section_id: str) -> str:
            # 优先使用外部提供的板块解读
            analysis = section_analyses.get(section_id, "") if isinstance(section_analyses, dict) else ""
            if analysis:
                return analysis

            # 兜底：从全局 ai_analysis 中抽取，确保每块都有内容
            if not ai_analysis:
                return ""

            # AIAnalysisResult: core_trends / sentiment_controversy / signals / rss_insights / outlook_strategy
            if section_id == "domestic":
                return getattr(ai_analysis, "core_trends", "") or getattr(ai_analysis, "sentiment_controversy", "")
            if section_id == "tech":
                return getattr(ai_analysis, "signals", "") or getattr(ai_analysis, "rss_insights", "")
            if section_id == "finance":
                return getattr(ai_analysis, "outlook_strategy", "") or getattr(ai_analysis, "core_trends", "")
            if section_id == "crypto":
                return getattr(ai_analysis, "sentiment_controversy", "") or getattr(ai_analysis, "signals", "")
            return ""

        def render_section(section_id, section_name, icon_class, items, count):
            # 四个框固定展示：即使无数据也渲染，保持页面结构稳定

            # 获取AI分析
            section_ai = resolve_section_analysis(section_id)

            subtitle_sources = " · ".join([item.get("name", "") for item in (items or [])[:3] if item.get("name")])
            if not subtitle_sources:
                subtitle_sources = "暂无数据源"

            shown_count = min(count, display_limit)
            count_text = f"{shown_count} 条" if count <= display_limit else f"{shown_count}/{count} 条"

            section_html = f"""
                <div class="section-card">
                    <div class="section-header">
                        <div class="section-icon {icon_class}">{section_name[0]}</div>
                        <div class="section-title-group">
                            <div class="section-title">{section_name}</div>
                            <div class="section-subtitle">{html_escape(subtitle_sources)}</div>
                        </div>
                        <div class="section-count">{count_text}</div>
                    </div>"""

            # AI分析区块
            if section_ai:
                section_html += f"""
                    <div class="section-ai-analysis">
                        <details class="section-ai-details" open>
                            <summary class="section-ai-title">🤖 AI 智能解读<span class="section-ai-chevron">点击收起/展开</span></summary>
                            <div class="section-ai-content">{format_ai_text(section_ai)}</div>
                        </details>
                    </div>"""

            section_html += """
                    <div class="section-body">
                        <div class="section-news-list">"""

            if not items or count == 0:
                section_html += """
                            <div class="section-news-item">
                                <div class="news-rank normal">—</div>
                                <div class="news-info">
                                    <div class="news-title-line">暂无数据</div>
                                    <div class="news-meta-line">可在 config/config.yaml 的 RSS 源中启用对应订阅源</div>
                                </div>
                            </div>"""
            else:
                # 来源 Tab
                section_html += '<div class="source-tabs" role="tablist">'
                for idx, src in enumerate(items):
                    src_name = src.get("name", src.get("id", ""))
                    active = "active" if idx == 0 else ""
                    section_html += (
                        f'<button class="source-tab {active}" '
                        f'data-section="{html_escape(section_id)}" data-index="{idx}" '
                        f'onclick="switchSource(\'{html_escape(section_id)}\', {idx})" '
                        f'type="button">{html_escape(src_name)}</button>'
                    )
                section_html += "</div>"

                # 来源 Panel
                for idx, source in enumerate(items):
                    src_name = source.get("name", source.get("id", ""))
                    panel_active = "active" if idx == 0 else ""
                    section_html += f'<div class="source-panel {panel_active}" data-section="{html_escape(section_id)}" data-index="{idx}">' \
                                    f'<div class="news-meta-line" style="margin: 6px 0 12px;">当前来源：{html_escape(src_name)}（最多显示 {display_limit} 条）</div>'

                    rank_counter = 1
                    shown = 0
                    for news in source.get("items", []):
                        if shown >= display_limit:
                            break

                        title = news.get("title", "")
                        url = news.get("url", "") or news.get("mobileUrl", "")
                        rank = news.get("rank", 0)
                        time_info = news.get("time_display", "") or news.get("published_at", "")

                        # 格式化时间
                        if time_info and "T" in time_info:
                            try:
                                from datetime import datetime as dt
                                dt_obj = dt.fromisoformat(time_info.replace("Z", "+00:00"))
                                time_info = dt_obj.strftime("%m-%d %H:%M")
                            except:
                                pass

                        # 排名样式
                        if rank <= 3 and rank > 0:
                            rank_class = "top3"
                        elif rank <= 10 and rank > 0:
                            rank_class = "top10"
                        else:
                            rank_class = "normal"

                        rank_display = rank if rank > 0 else rank_counter

                        title_html = html_escape(title)
                        if url:
                            title_html = f'<a href="{html_escape(url)}" target="_blank">{title_html}</a>'

                        meta_parts = []
                        if src_name:
                            meta_parts.append(f'<span class="source-tag">{html_escape(src_name)}</span>')
                        if time_info:
                            meta_parts.append(time_info)

                        meta_html = " · ".join(meta_parts)

                        section_html += f"""
                            <div class="section-news-item">
                                <div class="news-rank {rank_class}">{rank_display}</div>
                                <div class="news-info">
                                    <div class="news-title-line">{title_html}</div>
                                    <div class="news-meta-line">{meta_html}</div>
                                </div>
                            </div>"""
                        rank_counter += 1
                        shown += 1

                    section_html += "</div>"

            section_html += """
                        </div>
                    </div>
                </div>"""
            return section_html

        # 渲染四大板块
        html_parts = []
        html_parts.append(render_section("domestic", "国内头条", "domestic", domestic_items, counts["domestic"]))
        html_parts.append(render_section("tech", "全球AI科技头条", "tech", global_ai_tech_items, counts["tech"]))
        html_parts.append(render_section("finance", "全球财经头条", "finance", global_finance_items, counts["finance"]))
        html_parts.append(render_section("crypto", "币圈头条", "crypto", crypto_items, counts["crypto"]))

        return "\n".join(filter(None, html_parts))

    # 生成 RSS 统计和新增 HTML
    rss_stats_html = render_rss_stats_html(rss_items, "RSS 订阅更新") if rss_items else ""
    rss_new_html = render_rss_stats_html(rss_new_items, "RSS 新增更新") if rss_new_items else ""

    # 生成独立展示区 HTML
    standalone_html = render_standalone_html(standalone_data)

    # 生成 AI 分析 HTML
    ai_html = render_ai_analysis_html_rich(ai_analysis) if ai_analysis else ""

    # 准备各区域内容映射
    region_contents = {
        "hotlist": stats_html,
        "rss": rss_stats_html,
        "new_items": (new_titles_html, rss_new_html),  # 元组，分别处理
        "standalone": standalone_html,
        "ai_analysis": ai_html,
    }

    def add_section_divider(content: str) -> str:
        """为内容的外层 div 添加 section-divider 类"""
        if not content or 'class="' not in content:
            return content
        first_class_pos = content.find('class="')
        if first_class_pos != -1:
            insert_pos = first_class_pos + len('class="')
            return content[:insert_pos] + "section-divider " + content[insert_pos:]
        return content

    # 按 region_order 顺序组装内容，动态添加分割线
    has_previous_content = False
    for region in region_order:
        content = region_contents.get(region, "")
        if region == "new_items":
            # 特殊处理 new_items 区域（包含热榜新增和 RSS 新增两部分）
            new_html, rss_new = content
            if new_html:
                if has_previous_content:
                    new_html = add_section_divider(new_html)
                html += new_html
                has_previous_content = True
            if rss_new:
                if has_previous_content:
                    rss_new = add_section_divider(rss_new)
                html += rss_new
                has_previous_content = True
        elif content:
            if has_previous_content:
                content = add_section_divider(content)
            html += content
            has_previous_content = True

    html += """
            </div>

            <div class="footer">
                <div class="footer-content">
                    由 <span class="project-name">TrendRadar</span> 生成 ·
                    <a href="https://github.com/sansan0/TrendRadar" target="_blank" class="footer-link">
                        GitHub 开源项目
                    </a>"""

    if update_info:
        html += f"""
                    <br>
                    <span style="color: #ea580c; font-weight: 500;">
                        发现新版本 {update_info['remote_version']}，当前版本 {update_info['current_version']}
                    </span>"""

    html += """
                </div>
            </div>
        </div>

        <script>
            function switchSource(sectionId, index) {
                // 切换 tab
                const tabs = document.querySelectorAll(`.source-tab[data-section="${sectionId}"]`);
                tabs.forEach((t) => {
                    const idx = Number(t.getAttribute('data-index'));
                    if (idx === index) {
                        t.classList.add('active');
                    } else {
                        t.classList.remove('active');
                    }
                });

                // 切换 panel
                const panels = document.querySelectorAll(`.source-panel[data-section="${sectionId}"]`);
                panels.forEach((p) => {
                    const idx = Number(p.getAttribute('data-index'));
                    if (idx === index) {
                        p.classList.add('active');
                    } else {
                        p.classList.remove('active');
                    }
                });
            }

            async function saveAsImage() {
                const button = event.target;
                const originalText = button.textContent;

                try {
                    button.textContent = '生成中...';
                    button.disabled = true;
                    window.scrollTo(0, 0);

                    // 等待页面稳定
                    await new Promise(resolve => setTimeout(resolve, 200));

                    // 截图前隐藏按钮
                    const buttons = document.querySelector('.save-buttons');
                    buttons.style.visibility = 'hidden';

                    // 再次等待确保按钮完全隐藏
                    await new Promise(resolve => setTimeout(resolve, 100));

                    const container = document.querySelector('.container');

                    const canvas = await html2canvas(container, {
                        backgroundColor: '#ffffff',
                        scale: 1.5,
                        useCORS: true,
                        allowTaint: false,
                        imageTimeout: 10000,
                        removeContainer: false,
                        foreignObjectRendering: false,
                        logging: false,
                        width: container.offsetWidth,
                        height: container.offsetHeight,
                        x: 0,
                        y: 0,
                        scrollX: 0,
                        scrollY: 0,
                        windowWidth: window.innerWidth,
                        windowHeight: window.innerHeight
                    });

                    buttons.style.visibility = 'visible';

                    const link = document.createElement('a');
                    const now = new Date();
                    const filename = `TrendRadar_热点新闻分析_${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}_${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}.png`;

                    link.download = filename;
                    link.href = canvas.toDataURL('image/png', 1.0);

                    // 触发下载
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);

                    button.textContent = '保存成功!';
                    setTimeout(() => {
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);

                } catch (error) {
                    const buttons = document.querySelector('.save-buttons');
                    buttons.style.visibility = 'visible';
                    button.textContent = '保存失败';
                    setTimeout(() => {
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);
                }
            }

            async function saveAsMultipleImages() {
                const button = event.target;
                const originalText = button.textContent;
                const container = document.querySelector('.container');
                const scale = 1.5;
                const maxHeight = 5000 / scale;

                try {
                    button.textContent = '分析中...';
                    button.disabled = true;

                    // 获取所有可能的分割元素
                    const newsItems = Array.from(container.querySelectorAll('.news-item'));
                    const wordGroups = Array.from(container.querySelectorAll('.word-group'));
                    const newSection = container.querySelector('.new-section');
                    const errorSection = container.querySelector('.error-section');
                    const header = container.querySelector('.header');
                    const footer = container.querySelector('.footer');

                    // 计算元素位置和高度
                    const containerRect = container.getBoundingClientRect();
                    const elements = [];

                    // 添加header作为必须包含的元素
                    elements.push({
                        type: 'header',
                        element: header,
                        top: 0,
                        bottom: header.offsetHeight,
                        height: header.offsetHeight
                    });

                    // 添加错误信息（如果存在）
                    if (errorSection) {
                        const rect = errorSection.getBoundingClientRect();
                        elements.push({
                            type: 'error',
                            element: errorSection,
                            top: rect.top - containerRect.top,
                            bottom: rect.bottom - containerRect.top,
                            height: rect.height
                        });
                    }

                    // 按word-group分组处理news-item
                    wordGroups.forEach(group => {
                        const groupRect = group.getBoundingClientRect();
                        const groupNewsItems = group.querySelectorAll('.news-item');

                        // 添加word-group的header部分
                        const wordHeader = group.querySelector('.word-header');
                        if (wordHeader) {
                            const headerRect = wordHeader.getBoundingClientRect();
                            elements.push({
                                type: 'word-header',
                                element: wordHeader,
                                parent: group,
                                top: groupRect.top - containerRect.top,
                                bottom: headerRect.bottom - containerRect.top,
                                height: headerRect.height
                            });
                        }

                        // 添加每个news-item
                        groupNewsItems.forEach(item => {
                            const rect = item.getBoundingClientRect();
                            elements.push({
                                type: 'news-item',
                                element: item,
                                parent: group,
                                top: rect.top - containerRect.top,
                                bottom: rect.bottom - containerRect.top,
                                height: rect.height
                            });
                        });
                    });

                    // 添加新增新闻部分
                    if (newSection) {
                        const rect = newSection.getBoundingClientRect();
                        elements.push({
                            type: 'new-section',
                            element: newSection,
                            top: rect.top - containerRect.top,
                            bottom: rect.bottom - containerRect.top,
                            height: rect.height
                        });
                    }

                    // 添加footer
                    const footerRect = footer.getBoundingClientRect();
                    elements.push({
                        type: 'footer',
                        element: footer,
                        top: footerRect.top - containerRect.top,
                        bottom: footerRect.bottom - containerRect.top,
                        height: footer.offsetHeight
                    });

                    // 计算分割点
                    const segments = [];
                    let currentSegment = { start: 0, end: 0, height: 0, includeHeader: true };
                    let headerHeight = header.offsetHeight;
                    currentSegment.height = headerHeight;

                    for (let i = 1; i < elements.length; i++) {
                        const element = elements[i];
                        const potentialHeight = element.bottom - currentSegment.start;

                        // 检查是否需要创建新分段
                        if (potentialHeight > maxHeight && currentSegment.height > headerHeight) {
                            // 在前一个元素结束处分割
                            currentSegment.end = elements[i - 1].bottom;
                            segments.push(currentSegment);

                            // 开始新分段
                            currentSegment = {
                                start: currentSegment.end,
                                end: 0,
                                height: element.bottom - currentSegment.end,
                                includeHeader: false
                            };
                        } else {
                            currentSegment.height = potentialHeight;
                            currentSegment.end = element.bottom;
                        }
                    }

                    // 添加最后一个分段
                    if (currentSegment.height > 0) {
                        currentSegment.end = container.offsetHeight;
                        segments.push(currentSegment);
                    }

                    button.textContent = `生成中 (0/${segments.length})...`;

                    // 隐藏保存按钮
                    const buttons = document.querySelector('.save-buttons');
                    buttons.style.visibility = 'hidden';

                    // 为每个分段生成图片
                    const images = [];
                    for (let i = 0; i < segments.length; i++) {
                        const segment = segments[i];
                        button.textContent = `生成中 (${i + 1}/${segments.length})...`;

                        // 创建临时容器用于截图
                        const tempContainer = document.createElement('div');
                        tempContainer.style.cssText = `
                            position: absolute;
                            left: -9999px;
                            top: 0;
                            width: ${container.offsetWidth}px;
                            background: white;
                        `;
                        tempContainer.className = 'container';

                        // 克隆容器内容
                        const clonedContainer = container.cloneNode(true);

                        // 移除克隆内容中的保存按钮
                        const clonedButtons = clonedContainer.querySelector('.save-buttons');
                        if (clonedButtons) {
                            clonedButtons.style.display = 'none';
                        }

                        tempContainer.appendChild(clonedContainer);
                        document.body.appendChild(tempContainer);

                        // 等待DOM更新
                        await new Promise(resolve => setTimeout(resolve, 100));

                        // 使用html2canvas截取特定区域
                        const canvas = await html2canvas(clonedContainer, {
                            backgroundColor: '#ffffff',
                            scale: scale,
                            useCORS: true,
                            allowTaint: false,
                            imageTimeout: 10000,
                            logging: false,
                            width: container.offsetWidth,
                            height: segment.end - segment.start,
                            x: 0,
                            y: segment.start,
                            windowWidth: window.innerWidth,
                            windowHeight: window.innerHeight
                        });

                        images.push(canvas.toDataURL('image/png', 1.0));

                        // 清理临时容器
                        document.body.removeChild(tempContainer);
                    }

                    // 恢复按钮显示
                    buttons.style.visibility = 'visible';

                    // 下载所有图片
                    const now = new Date();
                    const baseFilename = `TrendRadar_热点新闻分析_${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}_${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}`;

                    for (let i = 0; i < images.length; i++) {
                        const link = document.createElement('a');
                        link.download = `${baseFilename}_part${i + 1}.png`;
                        link.href = images[i];
                        document.body.appendChild(link);
                        link.click();
                        document.body.removeChild(link);

                        // 延迟一下避免浏览器阻止多个下载
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }

                    button.textContent = `已保存 ${segments.length} 张图片!`;
                    setTimeout(() => {
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);

                } catch (error) {
                    console.error('分段保存失败:', error);
                    const buttons = document.querySelector('.save-buttons');
                    buttons.style.visibility = 'visible';
                    button.textContent = '保存失败';
                    setTimeout(() => {
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);
                }
            }

            document.addEventListener('DOMContentLoaded', function() {
                window.scrollTo(0, 0);
            });
        </script>
    </body>
    </html>
    """

    return html


# ─────────────────────────────────────────────────────────────────────────────
# 独立页面：热榜新闻
# ─────────────────────────────────────────────────────────────────────────────

def render_hotlist_page(
    report_data: Dict,
    total_titles: int,
    mode: str = "daily",
    *,
    get_time_func: Optional[Callable[[], datetime]] = None,
    display_mode: str = "keyword",
    sentiment_map: Optional[Dict[str, str]] = None,
) -> str:
    """渲染独立热榜新闻页面（只含热榜 hotlist + new_items 区域）"""
    return render_html_content(
        report_data=report_data,
        total_titles=total_titles,
        mode=mode,
        region_order=["new_items", "hotlist"],
        get_time_func=get_time_func,
        display_mode=display_mode,
        show_new_section=True,
        sentiment_map=None,          # 热榜页不显示情感标签
        page_title="热榜新闻",
        nav_links=[
            {"href": "sentiment.html", "label": "舆情监控"},
            {"href": "/admin/", "label": "⚙ 管理配置"},
        ],
    )


# ─────────────────────────────────────────────────────────────────────────────
# 独立页面：舆情监控
# ─────────────────────────────────────────────────────────────────────────────

def render_sentiment_page(
    report_data: Dict,
    total_titles: int,
    mode: str = "incremental",
    *,
    get_time_func: Optional[Callable[[], datetime]] = None,
    rss_items: Optional[List[Dict]] = None,
    rss_new_items: Optional[List[Dict]] = None,
    sentiment_map: Optional[Dict[str, str]] = None,
) -> str:
    """渲染独立舆情监控页面（含 hotlist + rss + 情感标签）"""
    html = render_html_content(
        report_data=report_data,
        total_titles=total_titles,
        mode=mode,
        region_order=["new_items", "hotlist", "rss"],
        get_time_func=get_time_func,
        rss_items=rss_items,
        rss_new_items=rss_new_items,
        display_mode="keyword",
        show_new_section=True,
        sentiment_map=sentiment_map,
        page_title="舆情监控",
        nav_links=[
            {"href": "hotlist.html", "label": "热榜新闻"},
            {"href": "/admin/", "label": "⚙ 管理配置"},
        ],
    )

    # 检查内容是否为空（没有热榜词组也没有 RSS 分组）
    has_content = bool(
        (report_data.get("stats")) or rss_items
    )

    # 在 </div>\n\n            <div class="footer"> 之前注入更新按钮和空状态提示
    update_block = """
            <div id="sentiment-update-bar" style="padding:20px 40px 0;text-align:center">"""

    if not has_content:
        update_block += """
                <div style="padding:48px 24px;background:#f8fafc;border-radius:12px;border:1px dashed #cbd5e1;margin-bottom:20px">
                    <div style="font-size:40px;margin-bottom:12px">📭</div>
                    <div style="font-size:16px;font-weight:600;color:#475569;margin-bottom:6px">暂无舆情数据</div>
                    <div style="font-size:13px;color:#94a3b8;margin-bottom:20px">请先在管理配置中设置监控关键词，然后点击下方按钮更新数据</div>
                </div>"""

    update_block += """
                <button id="btn-update-sentiment"
                    onclick="updateSentiment()"
                    style="background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;border:none;padding:10px 28px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;transition:opacity .2s">
                    🔄 立即更新舆情数据
                </button>
                <span id="update-status" style="margin-left:12px;font-size:13px;color:#64748b"></span>
            </div>
            <script>
            function updateSentiment() {
                var btn = document.getElementById('btn-update-sentiment');
                var st  = document.getElementById('update-status');
                btn.disabled = true;
                btn.style.opacity = '0.6';
                btn.textContent  = '更新中，请稍候...';
                st.textContent   = '';
                fetch('/admin/api/crawl/sentiment', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: '{}'
                })
                .then(function(r){ return r.json(); })
                .then(function(d){
                    if (d.ok) {
                        st.style.color = '#059669';
                        st.textContent = '✅ 更新成功，正在刷新...';
                        setTimeout(function(){ location.reload(); }, 1200);
                    } else {
                        btn.disabled = false;
                        btn.style.opacity = '1';
                        btn.textContent = '🔄 立即更新舆情数据';
                        st.style.color = '#dc2626';
                        st.textContent = '❌ 更新失败：' + (d.error || '未知错误');
                    }
                })
                .catch(function(e){
                    btn.disabled = false;
                    btn.style.opacity = '1';
                    btn.textContent = '🔄 立即更新舆情数据';
                    st.style.color = '#dc2626';
                    st.textContent = '❌ 请求失败，请确认管理服务已启动';
                });
            }
            </script>"""

    # 注入到 footer 之前
    footer_marker = '\n            <div class="footer">'
    insert_pos = html.rfind(footer_marker)
    if insert_pos != -1:
        html = html[:insert_pos] + update_block + html[insert_pos:]

    return html
