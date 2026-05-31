"""
Shopify Blog System — Flask Web GUI
Beautiful UI with real-time pipeline progress via SSE.
"""
import json
import os
import queue
import secrets
import sys
import threading
import time
from pathlib import Path
from datetime import datetime

from flask import (
    Flask, render_template, request, jsonify, redirect,
    url_for, session, Response, stream_with_context
)
from flask_cors import CORS

sys.path.insert(0, "/opt/shopify-blog-system")

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
CORS(app)

# ── SSE event bus ──────────────────────────────────────────────────────
_run_queues: dict[str, queue.Queue] = {}


def push_event(run_id: str, event: dict):
    if run_id in _run_queues:
        _run_queues[run_id].put(event)


# ── Shopify OAuth ──────────────────────────────────────────────────────
import os
SHOPIFY_API_KEY    = os.getenv("SHOPIFY_API_KEY", "")
SHOPIFY_API_SECRET = os.getenv("SHOPIFY_API_SECRET", "")
SHOPIFY_STORE      = os.getenv("SHOPIFY_STORE", "")
SHOPIFY_SCOPES     = os.getenv("SHOPIFY_SCOPES", "write_content,read_content")
REDIRECT_URI       = os.getenv("REDIRECT_URI", "http://217.216.79.31:8080/auth/callback")


@app.route("/auth/shopify")
def auth_shopify():
    nonce = secrets.token_urlsafe(16)
    session["oauth_state"] = nonce
    auth_url = (
        f"https://{SHOPIFY_STORE}/admin/oauth/authorize"
        f"?client_id={SHOPIFY_API_KEY}"
        f"&scope={SHOPIFY_SCOPES}"
        f"&redirect_uri={REDIRECT_URI}"
        f"&state={nonce}"
    )
    return redirect(auth_url)


@app.route("/auth/callback")
def auth_callback():
    import hmac, hashlib, requests as req
    code  = request.args.get("code")
    state = request.args.get("state")

    if state != session.get("oauth_state"):
        return "State mismatch — possible CSRF", 400

    # Exchange code for access token
    r = req.post(
        f"https://{SHOPIFY_STORE}/admin/oauth/access_token",
        json={"client_id": SHOPIFY_API_KEY, "client_secret": SHOPIFY_API_SECRET, "code": code},
        timeout=15,
    )
    r.raise_for_status()
    token = r.json().get("access_token", "")

    if not token:
        return "Failed to get access token", 500

    # Fetch available blogs
    blogs_r = req.get(
        f"https://{SHOPIFY_STORE}/admin/api/2024-10/blogs.json",
        headers={"X-Shopify-Access-Token": token},
        timeout=10,
    )
    blogs = blogs_r.json().get("blogs", []) if blogs_r.ok else []
    blog_id = blogs[0]["id"] if blogs else ""

    # Save config
    cfg = _load_config_safe()
    cfg.update({
        "shopify_store_url":   SHOPIFY_STORE,
        "shopify_admin_token": token,
        "shopify_blog_id":     str(blog_id),
        "author_name":         cfg.get("author_name", "Hermes AI"),
        "store_context":       cfg.get("store_context", ""),
    })
    _save_config(cfg)

    return redirect(url_for("index", connected=1))


# ── Config helpers ─────────────────────────────────────────────────────
CONFIG_PATH = Path("/opt/shopify-blog-system/config.json")
RUNS_DIR    = Path("/opt/shopify-blog-system/runs")


def _load_config_safe() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text())
        except Exception:
            pass
    return {}


def _save_config(cfg: dict):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))
    CONFIG_PATH.chmod(0o600)


def _is_configured() -> bool:
    cfg = _load_config_safe()
    return bool(cfg.get("shopify_admin_token") and cfg.get("shopify_blog_id"))


# ── Main routes ────────────────────────────────────────────────────────
@app.route("/")
def index():
    cfg      = _load_config_safe()
    runs     = _list_runs()
    connected = request.args.get("connected")
    return render_template("index.html", cfg=cfg, runs=runs,
                           configured=_is_configured(), connected=connected)


@app.route("/settings", methods=["GET", "POST"])
def settings():
    import requests as req
    cfg = _load_config_safe()
    blogs = []
    error = None
    if request.method == "POST":
        data = request.form
        cfg.update({
            "shopify_store_url":   data.get("store_url", cfg.get("shopify_store_url", "")),
            "shopify_admin_token": data.get("token",     cfg.get("shopify_admin_token", "")),
            "shopify_blog_id":     data.get("blog_id",   cfg.get("shopify_blog_id", "")),
            "author_name":         data.get("author",    cfg.get("author_name", "Hermes AI")),
            "store_context":       data.get("context",   cfg.get("store_context", "")),
        })
        _save_config(cfg)
        return redirect(url_for("index", connected=1))
    # Fetch blogs for dropdown
    token = cfg.get("shopify_admin_token")
    store = cfg.get("shopify_store_url", SHOPIFY_STORE)
    if token:
        try:
            r = req.get(
                f"https://{store}/admin/api/2024-10/blogs.json",
                headers={"X-Shopify-Access-Token": token},
                timeout=8,
            )
            if r.ok:
                blogs = r.json().get("blogs", [])
        except Exception as e:
            error = str(e)
    return render_template("settings.html", cfg=cfg, blogs=blogs, error=error)


@app.route("/new")
def new_post():
    if not _is_configured():
        return redirect(url_for("settings"))
    return render_template("new_post.html")


@app.route("/history")
def history():
    runs = _list_runs(limit=50)
    return render_template("history.html", runs=runs)


# ── API: generate ──────────────────────────────────────────────────────
@app.route("/api/generate", methods=["POST"])
def api_generate():
    data  = request.json or {}
    topic = data.get("topic", "").strip()
    if not topic:
        return jsonify({"error": "Topic is required"}), 400

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    _run_queues[run_id] = queue.Queue()

    thread = threading.Thread(
        target=_run_pipeline_async,
        args=(run_id, topic),
        daemon=True,
    )
    thread.start()

    return jsonify({"run_id": run_id})


def _run_pipeline_async(run_id: str, topic: str):
    """Run the pipeline in a thread, pushing SSE events as each step completes."""
    try:
        from config import get_minimax_token, get_minimax_base_url
        from agents import (
            ResearchAgent, SEOAuditorAgent, SEOWriterAgent,
            QAAnalystAgent, LegalCheckerAgent,
        )
        from shopify_client import ShopifyClient

        cfg       = _load_config_safe()
        token     = get_minimax_token()
        base_url  = get_minimax_base_url()
        kwargs    = dict(token=token, base_url=base_url)
        run_dir   = RUNS_DIR / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        store_ctx = cfg.get("store_context", "An e-commerce store")
        store_url = cfg["shopify_store_url"]
        admin_tok = cfg["shopify_admin_token"]
        blog_id   = int(cfg["shopify_blog_id"])
        author    = cfg.get("author_name", "Hermes AI")

        def step(name, agent_fn, *args):
            push_event(run_id, {"type": "step_start", "step": name})
            t0  = time.time()
            res = agent_fn(*args)
            elapsed = round(time.time() - t0)
            (run_dir / f"{name}.json").write_text(json.dumps(res, indent=2))
            push_event(run_id, {"type": "step_done", "step": name, "elapsed": elapsed})
            return res

        research = step("research",   ResearchAgent(**kwargs).run,      topic, store_ctx)
        seo      = step("seo_brief",  SEOAuditorAgent(**kwargs).run,    research, store_ctx)
        draft    = step("draft",      SEOWriterAgent(**kwargs).run,     research, seo, store_ctx)
        qa       = step("qa",         QAAnalystAgent(**kwargs).run,     draft, seo, research)
        reviewed = qa.get("corrected_article", draft)
        legal    = step("legal",      LegalCheckerAgent(**kwargs).run,  reviewed, store_ctx)
        final    = legal.get("final_article", reviewed)

        (run_dir / "final_article.json").write_text(json.dumps(final, indent=2))

        # Push to Shopify
        push_event(run_id, {"type": "step_start", "step": "shopify"})
        shopify = ShopifyClient(store_url, admin_tok)
        article = shopify.create_draft_article(
            blog_id=blog_id,
            title=final["title"],
            body_html=final["html_content"],
            excerpt=final.get("excerpt", ""),
            tags=final.get("tags", []),
            author=author,
            seo_title=final.get("meta_title"),
            seo_description=final.get("meta_description"),
        )
        article_id  = article["id"]
        admin_url   = f"https://{store_url}/admin/blogs/{blog_id}/articles/{article_id}"
        preview_url = article.get("url", "")

        result = {
            "run_id":      run_id,
            "article_id":  article_id,
            "title":       final["title"],
            "admin_url":   admin_url,
            "preview_url": preview_url,
            "word_count":  final.get("estimated_word_count", 0),
            "tags":        final.get("tags", []),
            "primary_keyword": final.get("primary_keyword", ""),
            "seo_score":   qa.get("seo_score", "N/A"),
            "content_score": qa.get("content_score", "N/A"),
            "issues_fixed": qa.get("issues_fixed", []),
            "disclaimers":  legal.get("disclaimers_added", []),
            "html_preview": final.get("html_content", ""),
            "excerpt":      final.get("excerpt", ""),
            "meta_title":   final.get("meta_title", ""),
            "meta_description": final.get("meta_description", ""),
        }
        (run_dir / "result.json").write_text(json.dumps(result, indent=2))
        push_event(run_id, {"type": "step_done", "step": "shopify", "elapsed": 0})
        push_event(run_id, {"type": "complete", "result": result})

    except Exception as e:
        import traceback
        push_event(run_id, {"type": "error", "message": str(e), "trace": traceback.format_exc()})


# ── API: SSE stream ────────────────────────────────────────────────────
@app.route("/api/stream/<run_id>")
def api_stream(run_id: str):
    if run_id not in _run_queues:
        _run_queues[run_id] = queue.Queue()

    def generate():
        while True:
            try:
                event = _run_queues[run_id].get(timeout=30)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") in ("complete", "error"):
                    break
            except queue.Empty:
                yield "data: {\"type\":\"ping\"}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


# ── API: publish ───────────────────────────────────────────────────────
@app.route("/api/publish/<run_id>", methods=["POST"])
def api_publish(run_id: str):
    from shopify_client import ShopifyClient
    cfg        = _load_config_safe()
    result_file = RUNS_DIR / run_id / "result.json"
    if not result_file.exists():
        return jsonify({"error": "Run not found"}), 404
    result     = json.loads(result_file.read_text())
    article_id = result["article_id"]
    shopify    = ShopifyClient(cfg["shopify_store_url"], cfg["shopify_admin_token"])
    pub        = shopify.publish_article(article_id)
    return jsonify({"ok": True, "published_at": pub.get("published_at"), "url": result.get("preview_url")})


# ── API: runs list ─────────────────────────────────────────────────────
@app.route("/api/runs")
def api_runs():
    return jsonify(_list_runs())


@app.route("/api/run/<run_id>")
def api_run(run_id: str):
    result_file = RUNS_DIR / run_id / "result.json"
    if not result_file.exists():
        return jsonify({"error": "Not found"}), 404
    return jsonify(json.loads(result_file.read_text()))


# ── Helpers ────────────────────────────────────────────────────────────
def _list_runs(limit: int = 20) -> list:
    if not RUNS_DIR.exists():
        return []
    runs = []
    for run_dir in sorted(RUNS_DIR.iterdir(), reverse=True)[:limit]:
        rf = run_dir / "result.json"
        if rf.exists():
            try:
                r = json.loads(rf.read_text())
                r["run_id"] = run_dir.name
                runs.append(r)
            except Exception:
                pass
    return runs


# ── Run ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
