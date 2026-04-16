"""AI Analysis API Server - 为 AI 解读按钮提供后端服务"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List, Dict
import sys
import os
import subprocess
import time

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trendradar.ai.analyzer import AIAnalyzer, AIAnalysisResult
from trendradar.context import AppContext

app = FastAPI(title="TrendRadar AI Analysis API")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AIAnalysisRequest(BaseModel):
    section: Optional[str] = None  # domestic, tech, finance, crypto or None for all

class AIAnalysisResponse(BaseModel):
    success: bool
    content: str
    error: Optional[str] = None


HOME_HTML = """
<!doctype html>
<html lang=\"zh\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>TrendRadar 控制台</title>
  <style>
    body { font-family: -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,'PingFang SC','Microsoft YaHei',sans-serif; background:#f8fafc; color:#0f172a; }
    .wrap { max-width: 900px; margin: 40px auto; padding: 0 16px; }
    .card { background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:20px; box-shadow:0 4px 16px rgba(15,23,42,0.06); }
    h1 { margin: 0 0 12px; font-size: 22px; }
    p { margin: 6px 0 12px; color:#475569; }
    button { background:#2563eb; color:#fff; border:0; padding:10px 16px; border-radius:8px; cursor:pointer; font-weight:600; }
    button:disabled { background:#94a3b8; cursor:not-allowed; }
    .row { display:flex; gap:12px; flex-wrap:wrap; align-items:center; }
    .status { margin-top:12px; font-size:13px; color:#475569; }
    a { color:#2563eb; text-decoration:none; font-weight:600; }
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"card\">
      <h1>TrendRadar 控制台</h1>
      <p>在此页面可一键刷新数据并查看最新报告。</p>
      <div class=\"row\">
        <button id=\"refreshBtn\" onclick=\"refreshReport()\">刷新内容</button>
        <a href=\"/report\" target=\"_blank\">打开最新报告</a>
      </div>
      <div id=\"status\" class=\"status\">状态：等待操作</div>
    </div>
  </div>
  <script>
    async function refreshReport() {
      const btn = document.getElementById('refreshBtn');
      const status = document.getElementById('status');
      btn.disabled = true;
      status.textContent = '状态：正在刷新，请稍候...';
      try {
        const res = await fetch('/api/refresh', { method: 'POST' });
        const data = await res.json();
        if (data.success) {
          status.textContent = `状态：刷新完成（${data.duration}s） - ${data.report_path}`;
        } else {
          status.textContent = `状态：刷新失败 - ${data.error || '未知错误'}`;
        }
      } catch (e) {
        status.textContent = '状态：刷新失败 - ' + e.message;
      } finally {
        btn.disabled = false;
      }
    }
  </script>
</body>
</html>
"""

# Global context cache
_ctx = None

def get_context():
    global _ctx
    if _ctx is None:
        _ctx = AppContext()
        _ctx.initialize()
    return _ctx


def _project_root() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def _latest_report_path() -> str:
    return os.path.join(_project_root(), "output", "html", "latest", "current.html")


def _index_path() -> str:
    return os.path.join(_project_root(), "index.html")


@app.get("/", response_class=HTMLResponse)
async def home_page():
    """控制台主页"""
    return HOME_HTML


@app.get("/report")
async def get_latest_report():
    """获取最新报告"""
    report_path = _latest_report_path()
    if not os.path.exists(report_path):
        return JSONResponse({"success": False, "error": "report_not_found"}, status_code=404)
    return FileResponse(report_path, media_type="text/html")


@app.post("/api/refresh")
async def refresh_report():
    """触发抓取并更新 index.html"""
    start = time.time()
    try:
        subprocess.run([sys.executable, "-m", "trendradar"], cwd=_project_root(), check=True)
        report_path = _latest_report_path()
        if os.path.exists(report_path):
            with open(report_path, "rb") as src, open(_index_path(), "wb") as dst:
                dst.write(src.read())
        duration = round(time.time() - start, 2)
        return {"success": True, "duration": duration, "report_path": report_path}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/api/analyze", response_model=AIAnalysisResponse)
async def analyze_news(request: AIAnalysisRequest):
    """执行 AI 分析"""
    try:
        ctx = get_context()
        
        # Check if AI analysis is enabled
        ai_config = ctx.config.get("AI_ANALYSIS", {})
        if not ai_config.get("ENABLED", False):
            return AIAnalysisResponse(
                success=False,
                error="AI analysis is not enabled in config",
                content=""
            )
        
        # Get latest data from storage
        storage = ctx.create_storage_manager()
        latest_data = storage.get_backend().get_latest_crawl_data()
        
        if not latest_data:
            return AIAnalysisResponse(
                success=False,
                error="No data available for analysis",
                content=""
            )
        
        # Prepare stats data
        stats = _prepare_stats(latest_data)
        
        if not stats:
            return AIAnalysisResponse(
                success=False,
                error="No valid news data found",
                content=""
            )
        
        # Get AI model config
        model_config = ctx.config.get("AI", {})
        
        # Create analyzer and run analysis
        analyzer = AIAnalyzer(
            ai_config=model_config,
            analysis_config=ai_config,
            get_time_func=ctx.get_time,
            debug=False
        )
        
        # Get platform names
        platforms = [item.get("source_name", "") for item in latest_data]
        
        result = analyzer.analyze(
            stats=stats,
            rss_stats=None,
            report_mode="current",
            report_type="当前榜单",
            platforms=list(set(p for p in platforms if p)),
            keywords=[s.get("word", "") for s in stats if s.get("word")]
        )
        
        if result.success:
            # Format the result for display
            content = _format_analysis_result(result, request.section)
            return AIAnalysisResponse(success=True, content=content)
        else:
            return AIAnalysisResponse(
                success=False,
                error=result.error or "Analysis failed",
                content=""
            )
            
    except Exception as e:
        return AIAnalysisResponse(
            success=False,
            error=str(e),
            content=""
        )

def _prepare_stats(data: List[Dict]) -> List[Dict]:
    """将原始数据转换为 analyzer 需要的 stats 格式"""
    if not data:
        return []
    
    # Group by keyword/category
    groups = {}
    for item in data:
        word = item.get("category", "热点新闻")
        if word not in groups:
            groups[word] = {
                "word": word,
                "count": 0,
                "titles": [],
                "position": 0
            }
        groups[word]["count"] += 1
        groups[word]["titles"].append({
            "title": item.get("title", ""),
            "source_name": item.get("source_name", item.get("source", "")),
            "ranks": [item.get("rank", 99)],
            "first_time": item.get("first_time", ""),
            "last_time": item.get("last_time", ""),
            "count": item.get("count", 1),
            "url": item.get("url", "")
        })
    
    return list(groups.values())

def _format_analysis_result(result: AIAnalysisResult, section: Optional[str]) -> str:
    """格式化分析结果为 HTML"""
    parts = []
    
    if section == "domestic" or not section:
        if result.core_trends:
            parts.append(f"### 核心热点与舆情态势\\n{result.core_trends}")
    
    if section == "tech" or not section:
        if result.signals:
            parts.append(f"### 异动与弱信号\\n{result.signals}")
    
    if section == "finance" or not section:
        if result.outlook_strategy:
            parts.append(f"### 研判与策略建议\\n{result.outlook_strategy}")
    
    if section == "crypto" or not section:
        if result.sentiment_controversy:
            parts.append(f"### 舆论风向与争议\\n{result.sentiment_controversy}")
    
    # If no specific section content, use core_trends as fallback
    if not parts and result.core_trends:
        parts.append(result.core_trends)
    
    # If still nothing, use raw response
    if not parts and result.raw_response:
        parts.append(result.raw_response[:1000])
    
    return "\\n\\n".join(parts) if parts else "暂无分析结果"

@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    print("Starting AI Analysis API Server on http://localhost:3334")
    print("API endpoints:")
    print("  POST /api/analyze - Run AI analysis")
    print("  GET  /api/health - Health check")
    uvicorn.run(app, host="0.0.0.0", port=3334)
