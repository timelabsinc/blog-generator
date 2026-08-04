"""
Blog Pipeline: orchestrates 6 agents (research -> SEO audit -> write -> QA ->
legal -> humanize) and drafts to Shopify. Saves state after each step so runs
can be inspected/resumed. Draft-first by design: nothing goes live without a human.
"""
import json
import os
import time
import uuid
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table
from rich import box

from config import load_config, get_minimax_token, get_minimax_base_url, RUNS_DIR
from shopify_client import ShopifyClient
from agents import (
    ResearchAgent,
    SEOAuditorAgent,
    SEOWriterAgent,
    QAAnalystAgent,
    LegalCheckerAgent,
    HumanizerAgent,
)

console = Console()


def _save_step(run_dir: Path, step: str, data: dict):
    run_dir.mkdir(parents=True, exist_ok=True)
    with open(run_dir / f"{step}.json", "w") as f:
        json.dump(data, f, indent=2)


def _load_step(run_dir: Path, step: str) -> dict | None:
    p = run_dir / f"{step}.json"
    if p.exists():
        with open(p) as f:
            return json.load(f)
    return None


def _agent_step(progress, task_id, name: str, fn, *args) -> dict:
    progress.update(task_id, description=f"[cyan]{name}[/cyan]")
    start = time.time()
    result = fn(*args)
    elapsed = time.time() - start
    progress.update(task_id, description=f"[green]✓ {name}[/green] ({elapsed:.0f}s)")
    return result


def run_pipeline(topic: str, auto_publish: bool = False) -> dict:
    cfg = load_config()
    token = get_minimax_token()
    base_url = get_minimax_base_url()
    store_context = cfg.get("store_context", "An e-commerce store")
    store_url = cfg["shopify_store_url"]
    admin_token = cfg["shopify_admin_token"]
    blog_id = cfg["shopify_blog_id"]
    author = cfg.get("author_name", "Hermes AI")

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / run_id
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    console.print(Panel(
        f"[bold cyan]Shopify Blog Pipeline[/bold cyan]\n"
        f"[white]Topic:[/white] [yellow]{topic}[/yellow]\n"
        f"[white]Run ID:[/white] [dim]{run_id}[/dim]",
        border_style="cyan"
    ))

    # Initialise agents
    kwargs = dict(token=token, base_url=base_url)
    researcher = ResearchAgent(**kwargs)
    seo_auditor = SEOAuditorAgent(**kwargs)
    seo_writer = SEOWriterAgent(**kwargs)
    qa_analyst = QAAnalystAgent(**kwargs)
    legal_checker = LegalCheckerAgent(**kwargs)
    humanizer = HumanizerAgent(**kwargs)

    steps = [
        ("1. Research", "research", lambda: researcher.run(topic, store_context)),
        ("2. SEO Audit", "seo_brief", lambda rb: seo_auditor.run(rb, store_context)),
        ("3. SEO Writing", "draft", lambda rb, sb: seo_writer.run(rb, sb, store_context)),
        ("4. QA Review", "qa", lambda d, sb, rb: qa_analyst.run(d, sb, rb)),
        ("5. Legal Check", "legal", lambda a, sc: legal_checker.run(a, sc)),
    ]

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        task = progress.add_task("Starting...", total=None)

        # Step 1: Research
        cached = _load_step(run_dir, "research")
        if cached:
            research_brief = cached
            progress.update(task, description="[green]✓ 1. Research[/green] (cached)")
        else:
            research_brief = _agent_step(progress, task, "1. Research", researcher.run, topic, store_context)
            _save_step(run_dir, "research", research_brief)

        # Step 2: SEO Audit
        cached = _load_step(run_dir, "seo_brief")
        if cached:
            seo_brief = cached
            progress.update(task, description="[green]✓ 2. SEO Audit[/green] (cached)")
        else:
            seo_brief = _agent_step(progress, task, "2. SEO Audit", seo_auditor.run, research_brief, store_context)
            _save_step(run_dir, "seo_brief", seo_brief)

        # Step 3: Write
        cached = _load_step(run_dir, "draft")
        if cached:
            draft = cached
            progress.update(task, description="[green]✓ 3. SEO Writing[/green] (cached)")
        else:
            draft = _agent_step(progress, task, "3. SEO Writing", seo_writer.run, research_brief, seo_brief, store_context)
            _save_step(run_dir, "draft", draft)

        # Step 4: QA
        cached = _load_step(run_dir, "qa")
        if cached:
            qa_result = cached
            progress.update(task, description="[green]✓ 4. QA Review[/green] (cached)")
        else:
            qa_result = _agent_step(progress, task, "4. QA Review", qa_analyst.run, draft, seo_brief, research_brief)
            _save_step(run_dir, "qa", qa_result)

        reviewed_article = qa_result.get("corrected_article", draft)

        # Step 5: Legal
        cached = _load_step(run_dir, "legal")
        if cached:
            legal_result = cached
            progress.update(task, description="[green]✓ 5. Legal Check[/green] (cached)")
        else:
            legal_result = _agent_step(progress, task, "5. Legal Check", legal_checker.run, reviewed_article, store_context)
            _save_step(run_dir, "legal", legal_result)

        legal_article = legal_result.get("final_article", reviewed_article)

        # Step 6: Humanize — the natural-voice pass (also strips AI tells).
        cached = _load_step(run_dir, "humanized")
        if cached:
            final_article = cached
            progress.update(task, description="[green]✓ 6. Humanize[/green] (cached)")
        else:
            final_article = _agent_step(progress, task, "6. Humanize", humanizer.run, legal_article, store_context)
            _save_step(run_dir, "humanized", final_article)

        progress.update(task, description="[bold green]✓ All agents complete![/bold green]")

    # Save final
    _save_step(run_dir, "final_article", final_article)

    # Show pipeline report
    _print_report(research_brief, seo_brief, qa_result, legal_result, final_article, run_dir)

    # Preview article
    _print_preview(final_article)

    # Publish to Shopify
    shopify = ShopifyClient(store_url, admin_token)

    console.print("\n[bold]Publishing draft to Shopify...[/bold]")
    article = shopify.create_draft_article(
        blog_id=int(blog_id),
        title=final_article["title"],
        body_html=final_article["html_content"],
        excerpt=final_article.get("excerpt", ""),
        tags=final_article.get("tags", []),
        author=author,
        seo_title=final_article.get("meta_title"),
        seo_description=final_article.get("meta_description"),
    )

    article_id = article["id"]
    admin_url = f"https://{store_url}/admin/blogs/{blog_id}/articles/{article_id}"
    preview_url = article.get("url", "")

    console.print(Panel(
        f"[bold green]✓ Draft created in Shopify![/bold green]\n\n"
        f"[white]Article:[/white] [cyan]{final_article['title']}[/cyan]\n"
        f"[white]Article ID:[/white] {article_id}\n"
        f"[white]Admin URL:[/white] [link]{admin_url}[/link]\n\n"
        f"[dim]Review it in Shopify admin, then hit Publish.[/dim]",
        border_style="green"
    ))

    # Review-first safety: auto-publishing unreviewed AI content is a brand risk,
    # so --publish is a no-op unless ALLOW_AUTOPUBLISH=1 is explicitly set.
    if auto_publish and os.environ.get("ALLOW_AUTOPUBLISH") == "1":
        shopify.publish_article(article_id)
        console.print("[bold green]✓ Article published![/bold green]")
    elif auto_publish:
        console.print(
            "[yellow]Auto-publish is off by default (review-first). Left as a Shopify "
            "draft. Set ALLOW_AUTOPUBLISH=1 to override.[/yellow]"
        )

    result = {
        "run_id": run_id,
        "article_id": article_id,
        "title": final_article["title"],
        "admin_url": admin_url,
        "preview_url": preview_url,
        "word_count": final_article.get("estimated_word_count", 0),
        "tags": final_article.get("tags", []),
        "primary_keyword": final_article.get("primary_keyword", ""),
        "seo_score": qa_result.get("seo_score", "N/A"),
        "run_dir": str(run_dir),
    }
    _save_step(run_dir, "result", result)
    return result


def _print_report(research, seo, qa, legal, final, run_dir):
    table = Table(title="Pipeline Report", box=box.ROUNDED, border_style="cyan")
    table.add_column("Agent", style="cyan", width=20)
    table.add_column("Status", width=12)
    table.add_column("Key Output", style="dim")

    table.add_row("Research", "[green]✓ Done[/green]",
                  f"{len(research.get('key_insights', []))} insights, {len(research.get('sources', []))} sources")
    table.add_row("SEO Auditor", "[green]✓ Done[/green]",
                  f"KW: {seo.get('primary_keyword', 'N/A')} | {seo.get('target_word_count', 0)} words")
    table.add_row("SEO Writer", "[green]✓ Done[/green]",
                  f"{final.get('estimated_word_count', 0)} words written")
    table.add_row("QA Analyst", "[green]✓ Done[/green]",
                  f"{len(qa.get('issues_fixed', []))} issues fixed | SEO: {qa.get('seo_score', 'N/A')}")
    legal_status = "[green]✓ Cleared[/green]" if legal.get("legal_cleared") else "[yellow]⚠ Issues[/yellow]"
    table.add_row("Legal Checker", legal_status,
                  f"{len(legal.get('disclaimers_added', []))} disclaimers added")

    console.print("\n")
    console.print(table)
    console.print(f"[dim]Full pipeline data saved to: {run_dir}[/dim]")


def _print_preview(article: dict):
    from html import unescape
    import re
    html = article.get("html_content", "")
    # Strip HTML tags for terminal preview
    text = re.sub(r"<[^>]+>", "", html)
    text = unescape(text)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    preview = "\n".join(lines[:30])

    console.print(Panel(
        f"[bold]{article.get('title', 'Untitled')}[/bold]\n\n"
        f"[dim]Tags: {', '.join(article.get('tags', []))}[/dim]\n"
        f"[dim]Meta: {article.get('meta_title', '')}[/dim]\n\n"
        f"{preview}\n\n[dim]... (preview truncated)[/dim]",
        title="[bold cyan]Article Preview[/bold cyan]",
        border_style="white",
    ))
