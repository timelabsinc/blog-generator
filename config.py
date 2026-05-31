"""
Configuration loader for the Shopify Blog System.
Reads from /opt/shopify-blog-system/config.json and hermes auth.json.
"""
import json
import os
from pathlib import Path

CONFIG_PATH = Path("/opt/shopify-blog-system/config.json")
HERMES_AUTH_PATH = Path("/root/.hermes/auth.json")
RUNS_DIR = Path("/opt/shopify-blog-system/runs")


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Config not found at {CONFIG_PATH}. Run: blog-post --setup"
        )
    with open(CONFIG_PATH) as f:
        return json.load(f)


def get_minimax_token() -> str:
    """Read the active MiniMax OAuth token from hermes auth.json."""
    if not HERMES_AUTH_PATH.exists():
        raise FileNotFoundError("Hermes auth not found. Login via: hermes")
    with open(HERMES_AUTH_PATH) as f:
        auth = json.load(f)
    providers = auth.get("providers", {})
    mm = providers.get("minimax-oauth", {})
    token = mm.get("access_token", "")
    if not token:
        raise ValueError("MiniMax access token not found. Re-login via: hermes")
    return token


def get_minimax_base_url() -> str:
    if not HERMES_AUTH_PATH.exists():
        return "https://api.minimax.io/anthropic"
    with open(HERMES_AUTH_PATH) as f:
        auth = json.load(f)
    return (
        auth.get("providers", {})
        .get("minimax-oauth", {})
        .get("inference_base_url", "https://api.minimax.io/anthropic")
    )


def save_config(cfg: dict):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)
