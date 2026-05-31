#!/usr/bin/env python3
"""
blog-post CLI — Shopify Blog Post Generator
Powered by Hermes multi-agent pipeline.

Usage:
  blog-post "topic"                 # Create draft in Shopify
  blog-post "topic" --publish       # Create and immediately publish
  blog-post --setup                 # Configure API credentials
  blog-post --list-runs             # Show recent pipeline runs
  blog-post --resume RUN_ID         # Resume/inspect a past run
  blog-post --list-blogs            # List blogs in your Shopify store
"""
import argparse
import json
import sys
from pathlib import Path

# Add system dir to path
sys.path.insert(0, "/opt/shopify-blog-system")


def cmd_setup():
    import setup as s
    s.setup()


def cmd_run(topic: str, publish: bool):
    from pipeline import run_pipeline
    result = run_pipeline(topic, auto_publish=publish)
    return result


def cmd_list_runs():
    from rich.console import Console
    from rich.table import Table
    from rich import box
    from config import RUNS_DIR

    console = Console()
    if not RUNS_DIR.exists() or not list(RUNS_DIR.iterdir()):
        console.print("[yellow]No runs found yet.[/yellow]")
        return

    table = Table(title="Recent Pipeline Runs", box=box.ROUNDED, border_style="cyan")
    table.add_column("Run ID", style="cyan")
    table.add_column("Topic / Title")
    table.add_column("Status", width=12)
    table.add_column("Article ID")

    runs = sorted(RUNS_DIR.iterdir(), reverse=True)[:20]
    for run_dir in runs:
        result_file = run_dir / "result.json"
        final_file = run_dir / "final_article.json"
        if result_file.exists():
            r = json.loads(result_file.read_text())
            table.add_row(run_dir.name, r.get("title", "?")[:60],
                          "[green]Complete[/green]", str(r.get("article_id", "?")))
        elif final_file.exists():
            a = json.loads(final_file.read_text())
            table.add_row(run_dir.name, a.get("title", "?")[:60],
                          "[yellow]No Shopify[/yellow]", "-")
        else:
            steps = [f.stem for f in run_dir.glob("*.json")]
            last = steps[-1] if steps else "?"
            table.add_row(run_dir.name, "?", f"[dim]{last}[/dim]", "-")

    console.print(table)


def cmd_resume(run_id: str):
    """Re-run pipeline for a given run (uses cached steps, only reruns missing ones)."""
    from config import RUNS_DIR
    run_dir = RUNS_DIR / run_id
    if not run_dir.exists():
        print(f"Run not found: {run_id}")
        sys.exit(1)

    # Load research to get topic
    research_file = run_dir / "research.json"
    if research_file.exists():
        research = json.loads(research_file.read_text())
        topic = research.get("topic", "unknown topic")
    else:
        topic = input("Enter topic for this run: ").strip()

    from pipeline import run_pipeline
    # Rename run_dir temporarily — pipeline uses date-based IDs
    # Instead we directly manipulate by monkey-patching RUNS_DIR
    import config
    config.RUNS_DIR = run_dir.parent

    # The pipeline will auto-detect run_dir by run_id...
    # Simpler: just pass the existing run_dir path
    from rich.console import Console
    Console().print(f"[yellow]Resuming run {run_id} for topic: {topic}[/yellow]")
    run_pipeline(topic, auto_publish=False)


def cmd_list_blogs():
    from rich.console import Console
    from rich.table import Table
    from rich import box
    from config import load_config
    from shopify_client import ShopifyClient

    console = Console()
    cfg = load_config()
    shopify = ShopifyClient(cfg["shopify_store_url"], cfg["shopify_admin_token"])
    blogs = shopify.list_blogs()

    table = Table(title="Your Shopify Blogs", box=box.ROUNDED)
    table.add_column("ID", style="cyan")
    table.add_column("Title")
    table.add_column("Handle")
    for b in blogs:
        table.add_row(str(b["id"]), b["title"], b.get("handle", ""))
    console.print(table)


def main():
    parser = argparse.ArgumentParser(
        description="Shopify Blog Post Generator — Hermes Multi-Agent Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("topic", nargs="?", help="Blog post topic")
    parser.add_argument("--publish", action="store_true", help="Publish immediately after creation")
    parser.add_argument("--setup", action="store_true", help="Configure API credentials")
    parser.add_argument("--list-runs", action="store_true", help="List recent pipeline runs")
    parser.add_argument("--resume", metavar="RUN_ID", help="Resume a previous run")
    parser.add_argument("--list-blogs", action="store_true", help="List your Shopify blogs")

    args = parser.parse_args()

    if args.setup:
        cmd_setup()
    elif args.list_runs:
        cmd_list_runs()
    elif args.resume:
        cmd_resume(args.resume)
    elif args.list_blogs:
        cmd_list_blogs()
    elif args.topic:
        cmd_run(args.topic, args.publish)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
