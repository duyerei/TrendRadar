# coding=utf-8
"""TrendRadar 管理后台 - 启动: python admin_server.py - 访问: http://localhost:8899/admin/"""
import hashlib, json, os, re, smtplib, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import yaml

CONFIG_FILE = Path("config/config.yaml")
KEYWORDS_FILE = Path("config/frequency_words.txt")
PORT = int(os.environ.get("ADMIN_PORT", "8899"))

ALL_PLATFORMS = [
    {"id": "toutiao",             "name": "今日头条"},
    {"id": "baidu",               "name": "百度热搜"},
    {"id": "weibo",               "name": "微博"},
    {"id": "zhihu",               "name": "知乎"},
    {"id": "douyin",              "name": "抖音"},
    {"id": "tieba",               "name": "贴吧"},
    {"id": "bilibili-hot-search", "name": "bilibili 热搜"},
    {"id": "thepaper",            "name": "澎湃新闻"},
    {"id": "ifeng",               "name": "凤凰网"},
    {"id": "wallstreetcn-hot",    "name": "华尔街见闻"},
    {"id": "cls-hot",             "name": "财联社热门"},
]


# ── 配置读写 ──────────────────────────────────────────────────────────────────

def load_yaml():
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def save_yaml(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

def load_keywords():
    return KEYWORDS_FILE.read_text(encoding="utf-8") if KEYWORDS_FILE.exists() else ""

def save_keywords(content):
    KEYWORDS_FILE.write_text(content, encoding="utf-8")

def parse_keyword_groups(raw):
    groups, name, kws, filters, in_global = [], None, [], [], False
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if inner.upper() == "GLOBAL_FILTER":
                if name is not None:
                    groups.append({"name": name, "keywords": kws, "filters": filters})
                name, kws, filters, in_global = None, [], [], True
            else:
                if in_global:
                    in_global = False
                if name is not None:
                    groups.append({"name": name, "keywords": kws, "filters": filters})
                name, kws, filters = inner, [], []
            continue
        if in_global:
            continue
        if s.startswith("!"):
            filters.append(s[1:].strip())
        elif not s.startswith(("+", "@", "/")):
            if name is not None:
                kws.append(s)
    if name is not None and not in_global:
        groups.append({"name": name, "keywords": kws, "filters": filters})
    return groups

def build_keywords_txt(groups, global_filters=None):
    lines = ["# 舆情监控关键词配置（由管理后台生成）", ""]
    for g in groups:
        n = g.get("name", "").strip()
        kws = [k.strip() for k in g.get("keywords", []) if k.strip()]
        fts = [f.strip() for f in g.get("filters", []) if f.strip()]
        if not n:
            continue
        # 没有填关键词时，用词组名称本身作为关键词
        if not kws:
            kws = [n]
        lines += ["[" + n + "]"] + kws + ["!" + f for f in fts] + [""]
    lines += ["[GLOBAL_FILTER]"] + (global_filters or []) + [""]
    return "\n".join(lines)

def get_global_filters(raw):
    filters, in_global = [], False
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s == "[GLOBAL_FILTER]":
            in_global = True
            continue
        if s.startswith("[") and s.endswith("]"):
            in_global = False
            continue
        if in_global:
            filters.append(s)
    return filters

def get_enabled_platform_ids(cfg):
    return [s["id"] for s in cfg.get("platforms", {}).get("sources", [])
            if isinstance(s, dict) and s.get("id")]

def get_email_config(cfg):
    return cfg.get("notification", {}).get("channels", {}).get("email", {})

def test_smtp(from_email, password, smtp_server="", smtp_port=""):
    try:
        domain = from_email.split("@")[-1].lower()
        PRESETS = {
            "gmail.com":   ("smtp.gmail.com",        587, True),
            "qq.com":      ("smtp.qq.com",           465, False),
            "163.com":     ("smtp.163.com",          465, False),
            "126.com":     ("smtp.126.com",          465, False),
            "outlook.com": ("smtp-mail.outlook.com", 587, True),
            "hotmail.com": ("smtp-mail.outlook.com", 587, True),
        }
        if smtp_server and smtp_port:
            host, port, tls = smtp_server, int(smtp_port), int(smtp_port) == 587
        elif domain in PRESETS:
            host, port, tls = PRESETS[domain]
        else:
            host, port, tls = "smtp." + domain, 587, True
        if tls:
            s = smtplib.SMTP(host, port, timeout=10)
            s.starttls()
        else:
            s = smtplib.SMTP_SSL(host, port, timeout=10)
        s.login(from_email, password)
        s.quit()
        return True, "连接成功：" + host + ":" + str(port)
    except smtplib.SMTPAuthenticationError:
        return False, "认证失败，请检查邮箱和密码/授权码"
    except Exception as e:
        return False, str(e)


# ── HTTP 处理器 ───────────────────────────────────────────────────────────────

class AdminHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path.rstrip("/") or "/admin"
        if p in ("/admin", ""):
            self._html(self._page())
        elif p == "/admin/api/config":
            cfg = load_yaml()
            self._json({"email": get_email_config(cfg),
                        "platforms_enabled": get_enabled_platform_ids(cfg)})
        elif p == "/admin/api/keywords":
            raw = load_keywords()
            self._json({"groups": parse_keyword_groups(raw),
                        "global_filters": get_global_filters(raw)})
        elif p == "/admin/api/platforms":
            self._json({"all": ALL_PLATFORMS,
                        "enabled": get_enabled_platform_ids(load_yaml())})
        elif p.startswith("/output/"):
            self._serve_static(p)
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        try:
            data = json.loads(body)
        except Exception:
            self._json({"ok": False, "error": "invalid JSON"}, 400)
            return
        p = urllib.parse.urlparse(self.path).path.rstrip("/")
        if p == "/admin/api/keywords/save":
            self._json(self._save_keywords(data))
        elif p == "/admin/api/platforms/save":
            self._json(self._save_platforms(data))
        elif p == "/admin/api/email/save":
            self._json(self._save_email(data))
        elif p == "/admin/api/email/test":
            ok, msg = test_smtp(data.get("from", ""), data.get("password", ""),
                                data.get("smtp_server", ""), data.get("smtp_port", ""))
            self._json({"ok": ok, "message": msg})
        elif p == "/admin/api/crawl/sentiment":
            self._json(self._crawl_sentiment())
        else:
            self._json({"error": "not found"}, 404)

    def _save_keywords(self, data):
        try:
            save_keywords(build_keywords_txt(data.get("groups", []), data.get("global_filters", [])))
            self._sync_rss(data.get("groups", []))
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _sync_rss(self, groups):
        try:
            cfg = load_yaml()
            rss = cfg.get("rss", {})
            feeds = [f for f in rss.get("feeds", [])
                     if not str(f.get("id", "")).startswith("gnews-kw-")]
            for g in groups:
                name = g.get("name", "").strip()
                kws = [k.strip() for k in g.get("keywords", []) if k.strip()]
                if not name:
                    continue
                # 没有填关键词时，用词组名称本身作为搜索词
                kw = kws[0] if kws else name
                enc = urllib.parse.quote(kw)
                fid = "gnews-kw-" + hashlib.md5(name.encode()).hexdigest()[:8]
                base = "https://news.google.com/rss/search?hl=zh-CN&gl=CN&ceid=CN:zh-Hans&q="
                feeds.append({"id": fid, "name": "Google新闻-" + name,
                               "url": base + enc, "max_age_days": 1, "enabled": True})
                neg = urllib.parse.quote(kw + " 投诉 召回 处罚")
                feeds.append({"id": fid + "-risk", "name": "Google新闻-" + name + "负面",
                               "url": base + neg, "max_age_days": 1, "enabled": True})
            rss["feeds"] = feeds
            cfg["rss"] = rss
            save_yaml(cfg)
        except Exception as e:
            print("[Admin] 同步RSS失败:", e)

    def _save_platforms(self, data):
        try:
            ids = set(data.get("enabled_ids", []))
            cfg = load_yaml()
            cfg.setdefault("platforms", {})["sources"] = [
                {"id": p["id"], "name": p["name"]} for p in ALL_PLATFORMS if p["id"] in ids]
            cfg["platforms"]["enabled"] = True
            save_yaml(cfg)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _save_email(self, data):
        try:
            cfg = load_yaml()
            cfg.setdefault("notification", {}).setdefault("channels", {})["email"] = {
                "from": data.get("from", ""), "password": data.get("password", ""),
                "to": data.get("to", ""), "smtp_server": data.get("smtp_server", ""),
                "smtp_port": data.get("smtp_port", "")}
            cfg["notification"]["enabled"] = True
            save_yaml(cfg)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _crawl_sentiment(self):
        """只爬取 RSS 数据并重新生成 sentiment.html，不爬热榜"""
        import subprocess, sys, os
        try:
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            result = subprocess.run(
                [sys.executable, "-m", "trendradar", "--sentiment-only"],
                capture_output=True, text=True, timeout=300,
                cwd=str(Path(".").resolve()),
                env=env,
                encoding="utf-8", errors="replace",
            )
            if result.returncode == 0:
                return {"ok": True, "message": "舆情数据已更新"}
            else:
                # 尝试从输出里提取有用信息
                err = (result.stderr or result.stdout or "")[-500:]
                return {"ok": False, "error": err}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "超时（300s）"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _serve_static(self, url_path):
        # 安全检查：防止路径穿越
        rel = url_path.lstrip("/")
        file_path = Path(rel).resolve()
        base = Path(".").resolve()
        if not str(file_path).startswith(str(base)):
            self._json({"error": "forbidden"}, 403)
            return
        if not file_path.exists() or not file_path.is_file():
            self._json({"error": "not found"}, 404)
            return
        ext = file_path.suffix.lower()
        mime_map = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".svg": "image/svg+xml",
            ".ico": "image/x-icon",
        }
        content_type = mime_map.get(ext, "application/octet-stream")
        data = file_path.read_bytes()
        self.send_response(200)
        self._cors_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _html(self, content):
        body = content.encode("utf-8")
        self.send_response(200)
        self._cors_headers()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _page(self):
        return _PAGE_TEMPLATE

_PAGE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TrendRadar 管理配置</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f1f5f9;color:#1e293b;min-height:100vh}
.topbar{background:linear-gradient(135deg,#1e3a8a,#3730a3);color:#fff;padding:16px 32px;display:flex;align-items:center;justify-content:space-between}
.topbar h1{font-size:20px;font-weight:700}
.topbar-links a{color:rgba(255,255,255,.8);text-decoration:none;margin-left:12px;font-size:13px;padding:5px 14px;border:1px solid rgba(255,255,255,.3);border-radius:20px;transition:.2s}
.topbar-links a:hover{background:rgba(255,255,255,.15);color:#fff}
.layout{display:grid;grid-template-columns:200px 1fr;min-height:calc(100vh - 56px)}
.sidebar{background:#fff;border-right:1px solid #e2e8f0;padding:20px 0}
.nav-item{display:block;padding:10px 24px;color:#64748b;text-decoration:none;font-size:14px;font-weight:500;cursor:pointer;border:none;background:none;width:100%;text-align:left;transition:.15s}
.nav-item:hover{background:#f8fafc;color:#1e293b}
.nav-item.active{background:#eff6ff;color:#2563eb;border-right:3px solid #2563eb}
.main{padding:28px;max-width:860px}
.section{display:none}.section.active{display:block}
.card{background:#fff;border-radius:12px;border:1px solid #e2e8f0;padding:24px;margin-bottom:20px}
.card-title{font-size:16px;font-weight:700;color:#1e293b;margin-bottom:16px;padding-bottom:10px;border-bottom:1px solid #f1f5f9}
.form-row{margin-bottom:14px}
label{display:block;font-size:13px;font-weight:600;color:#374151;margin-bottom:5px}
input[type=text],input[type=email],input[type=password],input[type=number]{width:100%;padding:8px 12px;border:1px solid #d1d5db;border-radius:8px;font-size:14px;outline:none;transition:.2s}
input:focus{border-color:#3b82f6;box-shadow:0 0 0 3px rgba(59,130,246,.1)}
.btn{padding:8px 18px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;border:none;transition:.2s}
.btn-primary{background:#2563eb;color:#fff}.btn-primary:hover{background:#1d4ed8}
.btn-secondary{background:#f1f5f9;color:#374151;border:1px solid #d1d5db}.btn-secondary:hover{background:#e2e8f0}
.btn-danger{background:#fee2e2;color:#dc2626;border:1px solid #fca5a5}.btn-danger:hover{background:#fecaca}
.btn-sm{padding:4px 10px;font-size:12px}
.toast{position:fixed;top:20px;right:20px;padding:12px 20px;border-radius:8px;font-size:14px;font-weight:500;z-index:9999;opacity:0;transition:opacity .3s;pointer-events:none}
.toast.show{opacity:1}
.toast.ok{background:#d1fae5;color:#065f46;border:1px solid #6ee7b7}
.toast.err{background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}
.kw-group{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:16px;margin-bottom:12px}
.kw-group-header{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.kw-group-name{flex:1;font-weight:600;font-size:15px;padding:6px 10px;border:1px solid #d1d5db;border-radius:6px;outline:none}
.kw-group-name:focus{border-color:#3b82f6}
.kw-tags{display:flex;flex-wrap:wrap;gap:6px;min-height:28px;margin-bottom:6px}
.kw-tag{display:inline-flex;align-items:center;gap:3px;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:3px 10px;border-radius:20px;font-size:13px}
.kw-tag.filter{background:#fff7ed;color:#c2410c;border-color:#fed7aa}
.kw-tag button{background:none;border:none;cursor:pointer;color:inherit;font-size:14px;line-height:1;padding:0 2px;opacity:.7}
.kw-tag button:hover{opacity:1}
.kw-add-row{display:flex;gap:8px;margin-top:6px}
.kw-add-row input{flex:1;padding:5px 10px;border:1px solid #d1d5db;border-radius:6px;font-size:13px;outline:none}
.kw-add-row input:focus{border-color:#3b82f6}
.platform-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.platform-item{display:flex;align-items:center;gap:8px;padding:10px 14px;border:1px solid #e2e8f0;border-radius:8px;cursor:pointer;transition:.15s;user-select:none;font-size:14px}
.platform-item:hover{border-color:#93c5fd;background:#eff6ff}
.platform-item.selected{border-color:#3b82f6;background:#eff6ff;font-weight:500}
.platform-item input{accent-color:#2563eb;cursor:pointer}
.status-row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.status-text{font-size:13px;color:#64748b}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:5px;vertical-align:middle}
.dot-ok{background:#10b981}.dot-err{background:#ef4444}.dot-idle{background:#94a3b8}
.hint{font-size:12px;color:#94a3b8;margin-top:4px}
.divider{height:1px;background:#f1f5f9;margin:18px 0}
.grid2{display:grid;grid-template-columns:1fr 120px;gap:12px}
</style>
</head>
<body>
<div class="topbar">
  <h1>&#9881; TrendRadar 管理配置</h1>
  <div class="topbar-links">
    <a href="../output/html/latest/hotlist.html" target="_blank">热榜新闻</a>
    <a href="../output/html/latest/sentiment.html" target="_blank">舆情监控</a>
  </div>
</div>
<div class="layout">
  <nav class="sidebar">
    <a class="nav-item active" onclick="switchTab('keywords',this)">&#128269; 监控关键词</a>
    <a class="nav-item" onclick="switchTab('platforms',this)">&#128225; 监控平台</a>
    <a class="nav-item" onclick="switchTab('email',this)">&#128231; 邮件推送</a>
  </nav>
  <div class="main">

    <div id="tab-keywords" class="section active">
      <div class="card">
        <div class="card-title">监控关键词（公司名称）</div>
        <p style="font-size:13px;color:#64748b;margin-bottom:16px">每个词组对应一个监控对象。保存后自动生成对应的 Google News RSS 搜索源。</p>
        <div id="kw-list"></div>
        <button class="btn btn-secondary" style="margin-top:4px" onclick="addGroup()">+ 添加监控对象</button>
        <div class="divider"></div>
        <button class="btn btn-primary" onclick="saveKeywords()">保存关键词配置</button>
        <button class="btn btn-secondary" id="btn-crawl-sentiment" style="margin-left:10px" onclick="crawlSentiment()">&#128260; 立即更新舆情</button>
        <span id="crawl-status" class="status-text" style="margin-left:10px"></span>
      </div>
    </div>

    <div id="tab-platforms" class="section">
      <div class="card">
        <div class="card-title">监控平台来源</div>
        <p style="font-size:13px;color:#64748b;margin-bottom:16px">选择要抓取热搜榜的平台，用于检测关键词是否已上热搜。</p>
        <div id="platform-list" class="platform-grid"></div>
        <div class="divider"></div>
        <button class="btn btn-primary" onclick="savePlatforms()">保存平台配置</button>
      </div>
    </div>

    <div id="tab-email" class="section">
      <div class="card">
        <div class="card-title">邮件推送配置</div>
        <div class="form-row"><label>发件人邮箱</label><input type="email" id="e-from" placeholder="your@email.com"></div>
        <div class="form-row">
          <label>邮箱密码 / 授权码</label>
          <input type="password" id="e-pwd" placeholder="授权码（非登录密码）">
          <div class="hint">QQ/163 邮箱请使用授权码；Gmail 请使用应用专用密码</div>
        </div>
        <div class="form-row"><label>收件人邮箱</label><input type="text" id="e-to" placeholder="多个收件人用逗号分隔"></div>
        <div class="divider"></div>
        <div class="card-title" style="font-size:14px;border:none;padding:0;margin-bottom:10px">自定义 SMTP（可选，留空自动识别）</div>
        <div class="grid2">
          <div class="form-row" style="margin:0"><label>SMTP 服务器</label><input type="text" id="e-host" placeholder="smtp.example.com"></div>
          <div class="form-row" style="margin:0"><label>端口</label><input type="number" id="e-port" placeholder="465"></div>
        </div>
        <div class="divider"></div>
        <div class="status-row">
          <button class="btn btn-primary" onclick="saveEmail()">保存邮件配置</button>
          <button class="btn btn-secondary" onclick="testEmail()">测试连接</button>
          <span id="e-status" class="status-text"><span class="dot dot-idle"></span>未测试</span>
        </div>
      </div>
    </div>

  </div>
</div>
<div id="toast" class="toast"></div>
<script>
function toast(msg, ok) {
  if (ok === undefined) ok = true;
  var t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast show ' + (ok ? 'ok' : 'err');
  clearTimeout(t._tid);
  t._tid = setTimeout(function(){ t.className = 'toast'; }, 2800);
}
function switchTab(name, el) {
  document.querySelectorAll('.section').forEach(function(s){ s.classList.remove('active'); });
  document.querySelectorAll('.nav-item').forEach(function(n){ n.classList.remove('active'); });
  document.getElementById('tab-' + name).classList.add('active');
  el.classList.add('active');
}
function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
var kwGroups = [];
var globalFilters = [];
function makeEl(tag, props, text) {
  var el = document.createElement(tag);
  Object.keys(props||{}).forEach(function(k){ el[k] = props[k]; });
  if (text !== undefined) el.textContent = text;
  return el;
}
function renderGroups() {
  var list = document.getElementById('kw-list');
  list.innerHTML = '';
  kwGroups.forEach(function(g, gi) {
    var div = makeEl('div', {className:'kw-group'});

    // header row
    var hdr = makeEl('div', {className:'kw-group-header'});
    var nameInp = makeEl('input', {className:'kw-group-name', placeholder:'监控对象名称', value:g.name});
    nameInp.addEventListener('input', (function(i){ return function(){ kwGroups[i].name = this.value; }; })(gi));
    var delBtn = makeEl('button', {className:'btn btn-danger btn-sm'}, '删除');
    delBtn.addEventListener('click', (function(i){ return function(){ removeGroup(i); }; })(gi));
    hdr.appendChild(nameInp); hdr.appendChild(delBtn);
    div.appendChild(hdr);

    // keywords section
    div.appendChild(makeEl('div', {style:'font-size:12px;color:#64748b;margin-bottom:4px'}, '关键词（蓝色）'));
    div.appendChild(makeEl('div', {className:'kw-tags', id:'kw-tags-'+gi}));
    var kwRow = makeEl('div', {className:'kw-add-row'});
    var kwInp = makeEl('input', {id:'kw-inp-'+gi, placeholder:'输入关键词，回车添加'});
    kwInp.addEventListener('keydown', (function(i){ return function(e){ if(e.key==='Enter'){e.preventDefault();kwAdd(i,'kw');} }; })(gi));
    var kwBtn = makeEl('button', {className:'btn btn-secondary btn-sm'}, '添加');
    kwBtn.addEventListener('click', (function(i){ return function(){ kwAdd(i,'kw'); }; })(gi));
    kwRow.appendChild(kwInp); kwRow.appendChild(kwBtn);
    div.appendChild(kwRow);

    // filters section
    div.appendChild(makeEl('div', {style:'font-size:12px;color:#64748b;margin:10px 0 4px'}, '排除词（橙色）'));
    div.appendChild(makeEl('div', {className:'kw-tags', id:'kw-filters-'+gi}));
    var ftRow = makeEl('div', {className:'kw-add-row'});
    var ftInp = makeEl('input', {id:'kw-finp-'+gi, placeholder:'输入排除词，回车添加'});
    ftInp.addEventListener('keydown', (function(i){ return function(e){ if(e.key==='Enter'){e.preventDefault();kwAdd(i,'filter');} }; })(gi));
    var ftBtn = makeEl('button', {className:'btn btn-secondary btn-sm'}, '添加');
    ftBtn.addEventListener('click', (function(i){ return function(){ kwAdd(i,'filter'); }; })(gi));
    ftRow.appendChild(ftInp); ftRow.appendChild(ftBtn);
    div.appendChild(ftRow);

    list.appendChild(div);
    renderTags(gi);
  });
}
function renderTags(gi) {
  var g = kwGroups[gi];
  var tagsEl = document.getElementById('kw-tags-'+gi);
  var filtsEl = document.getElementById('kw-filters-'+gi);
  tagsEl.innerHTML = '';
  filtsEl.innerHTML = '';
  g.keywords.forEach(function(k,ki){
    var sp = makeEl('span',{className:'kw-tag'}, k);
    var btn = makeEl('button',{},'x');
    btn.addEventListener('click',(function(i,j){return function(){kwRemove(i,'kw',j);};})(gi,ki));
    sp.appendChild(btn); tagsEl.appendChild(sp);
  });
  g.filters.forEach(function(f,fi){
    var sp = makeEl('span',{className:'kw-tag filter'}, f);
    var btn = makeEl('button',{},'x');
    btn.addEventListener('click',(function(i,j){return function(){kwRemove(i,'filter',j);};})(gi,fi));
    sp.appendChild(btn); filtsEl.appendChild(sp);
  });
}
function kwAdd(gi,type) {
  var inp = document.getElementById(type==='kw' ? 'kw-inp-'+gi : 'kw-finp-'+gi);
  var val = inp.value.trim();
  if(!val) return;
  if(type==='kw') kwGroups[gi].keywords.push(val); else kwGroups[gi].filters.push(val);
  inp.value=''; renderTags(gi);
}
function kwRemove(gi,type,idx) {
  if(type==='kw') kwGroups[gi].keywords.splice(idx,1); else kwGroups[gi].filters.splice(idx,1);
  renderTags(gi);
}
function addGroup() {
  kwGroups.push({name:'',keywords:[],filters:[]});
  renderGroups();
  var items=document.querySelectorAll('.kw-group');
  items[items.length-1].scrollIntoView({behavior:'smooth',block:'center'});
}
function removeGroup(gi){ kwGroups.splice(gi,1); renderGroups(); }
function saveKeywords() {
  fetch('/admin/api/keywords/save',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({groups:kwGroups,global_filters:globalFilters})})
  .then(function(r){return r.json();}).then(function(d){
    d.ok ? toast('关键词已保存，RSS 源已同步') : toast('保存失败：'+d.error,false);
  });
}
function crawlSentiment() {
  var btn = document.getElementById('btn-crawl-sentiment');
  var st = document.getElementById('crawl-status');
  btn.disabled = true;
  btn.textContent = '更新中...';
  st.innerHTML = '<span class="dot dot-idle"></span>正在爬取 RSS 并生成舆情页...';
  fetch('/admin/api/crawl/sentiment',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})
  .then(function(r){return r.json();}).then(function(d){
    btn.disabled = false;
    btn.textContent = '🔄 立即更新舆情';
    if(d.ok){
      st.innerHTML = '<span class="dot dot-ok"></span>更新成功';
      toast('舆情数据已更新');
    } else {
      st.innerHTML = '<span class="dot dot-err"></span>更新失败';
      toast('更新失败：' + (d.error||''), false);
    }
  }).catch(function(e){
    btn.disabled = false;
    btn.textContent = '🔄 立即更新舆情';
    st.innerHTML = '<span class="dot dot-err"></span>请求失败';
    toast('请求失败：' + e, false);
  });
}
var allPlatforms=[], enabledIds={};
function renderPlatforms() {
  document.getElementById('platform-list').innerHTML = allPlatforms.map(function(p){
    var sel=!!enabledIds[p.id];
    return '<label class="platform-item'+(sel?' selected':'')+'" id="pi-'+p.id+'">' +
           '<input type="checkbox"'+(sel?' checked':'')+' onchange="togglePlatform(this.dataset.pid,this)" data-pid="'+p.id+'">'+esc(p.name)+'</label>';
  }).join('');
}
function togglePlatform(id,cb) {
  enabledIds[id]=cb.checked;
  var lbl=document.getElementById('pi-'+id);
  if(lbl) lbl.className='platform-item'+(cb.checked?' selected':'');
}
function savePlatforms() {
  var ids=Object.keys(enabledIds).filter(function(k){return enabledIds[k];});
  fetch('/admin/api/platforms/save',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({enabled_ids:ids})})
  .then(function(r){return r.json();}).then(function(d){
    d.ok ? toast('平台配置已保存') : toast('保存失败：'+d.error,false);
  });
}
function saveEmail() {
  var p={from:document.getElementById('e-from').value.trim(),
         password:document.getElementById('e-pwd').value,
         to:document.getElementById('e-to').value.trim(),
         smtp_server:document.getElementById('e-host').value.trim(),
         smtp_port:document.getElementById('e-port').value.trim()};
  fetch('/admin/api/email/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)})
  .then(function(r){return r.json();}).then(function(d){
    d.ok ? toast('邮件配置已保存') : toast('保存失败：'+d.error,false);
  });
}
function testEmail() {
  var st=document.getElementById('e-status');
  st.innerHTML='<span class="dot dot-idle"></span>测试中...';
  var p={from:document.getElementById('e-from').value.trim(),
         password:document.getElementById('e-pwd').value,
         smtp_server:document.getElementById('e-host').value.trim(),
         smtp_port:document.getElementById('e-port').value.trim()};
  fetch('/admin/api/email/test',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)})
  .then(function(r){return r.json();}).then(function(d){
    st.innerHTML='<span class="dot '+(d.ok?'dot-ok':'dot-err')+'"></span>'+esc(d.message);
    toast(d.message,d.ok);
  });
}
function init() {
  fetch('/admin/api/keywords').then(function(r){return r.json();}).then(function(kw){
    kwGroups=kw.groups||[]; globalFilters=kw.global_filters||[]; renderGroups();
  });
  fetch('/admin/api/platforms').then(function(r){return r.json();}).then(function(pf){
    allPlatforms=pf.all||[]; enabledIds={};
    (pf.enabled||[]).forEach(function(id){enabledIds[id]=true;}); renderPlatforms();
  });
  fetch('/admin/api/config').then(function(r){return r.json();}).then(function(cfg){
    var em=cfg.email||{};
    document.getElementById('e-from').value=em.from||'';
    document.getElementById('e-pwd').value=em.password||'';
    document.getElementById('e-to').value=em.to||'';
    document.getElementById('e-host').value=em.smtp_server||'';
    document.getElementById('e-port').value=em.smtp_port||'';
  });
}
init();
</script>
</body>
</html>
"""


# ── 启动 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), AdminHandler)
    sys.stdout.write("Admin server: http://localhost:{}/admin/\n".format(PORT))
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.stdout.write("Stopped.\n")
