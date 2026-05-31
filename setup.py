"""
Interactive setup wizard for the Shopify Blog System.
Run: python3 /opt/shopify-blog-system/setup.py
"""
import json
import sys
from pathlib import Path

CONFIG_PATH = Path("/opt/shopify-blog-system/config.json")

try:
    from rich.console import Console
    from rich.panel import Panel
    console = Console()
except ImportError:
    class Console:
        def print(self, *a, **kw): print(*a)
    console = Console()
    Panel = None


def setup():
    console.print(Panel(
        "[bold cyan]Shopify Blog System — Setup Wizard[/bold cyan]\n"
        "This will configure your Shopify API credentials and store context.",
        border_style="cyan"
    ) if Panel else "=== Shopify Blog System Setup ===")

    print()

    # Load existing config
    existing = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            existing = json.load(f)
        console.print("[yellow]Existing config found. Press Enter to keep current values.[/yellow]\n")

    def ask(prompt, key, default=""):
        current = existing.get(key, default)
        display = f" [{current}]" if current else ""
        val = input(f"{prompt}{display}: ").strip()
        return val if val else current

    store_url = ask("Shopify store URL (e.g. mystore.myshopify.com)", "shopify_store_url")
    admin_token = ask("Shopify Admin API Token (shpat_...)", "shopify_admin_token")

    # Fetch blogs list to let user pick
    if store_url and admin_token:
        try:
            import requests
            r = requests.get(
                f"https://{store_url}/admin/api/2024-10/blogs.json",
                headers={"X-Shopify-Access-Token": admin_token},
                timeout=10
            )
            r.raise_for_status()
            blogs = r.json().get("blogs", [])
            if blogs:
                console.print("\n[green]Found blogs in your store:[/green]")
                for b in blogs:
                    console.print(f"  [{b['id']}] {b['title']}")
                blog_id = ask("Blog ID to post to", "shopify_blog_id",
                              default=str(blogs[0]["id"]) if blogs else "")
            else:
                blog_id = ask("Blog ID to post to (create one in Shopify admin first)", "shopify_blog_id")
        except Exception as e:
            console.print(f"[yellow]Could not fetch blogs: {e}[/yellow]")
            blog_id = ask("Blog ID to post to", "shopify_blog_id")
    else:
        blog_id = ask("Blog ID to post to", "shopify_blog_id")

    author_name = ask("Default author name", "author_name", "Hermes AI")

    print()
    console.print("[bold]Store Context[/bold] (helps agents write on-brand content)")
    console.print("[dim]Describe your store: niche, products, target audience, brand voice, and any topics to avoid.[/dim]")
    current_ctx = existing.get("store_context", "")
    if current_ctx:
        console.print(f"[dim]Current: {current_ctx[:100]}...[/dim]")
    store_context = input("Store context: ").strip() or current_ctx

    cfg = {
        "shopify_store_url": store_url,
        "shopify_admin_token": admin_token,
        "shopify_blog_id": blog_id,
        "author_name": author_name,
        "store_context": store_context,
    }

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)
    # Restrict permissions — token is sensitive
    CONFIG_PATH.chmod(0o600)

    console.print(Panel(
        "[bold green]✓ Config saved![/bold green]\n\n"
        f"Config file: {CONFIG_PATH}\n\n"
        "You can now run:\n"
        "  [cyan]blog-post \"your topic here\"[/cyan]\n"
        "  [cyan]blog-post \"your topic here\" --publish[/cyan]",
        border_style="green"
    ) if Panel else f"\n✓ Config saved to {CONFIG_PATH}\nRun: blog-post 'your topic'")


if __name__ == "__main__":
    setup()
