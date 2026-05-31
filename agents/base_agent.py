"""
Base agent: wraps MiniMax (Anthropic-compatible) API calls.
All agents inherit from this.
"""
import json
import re
import time
import requests
from typing import Any


class BaseAgent:
    MODEL = "MiniMax-M2.7-highspeed"
    MAX_TOKENS = 8192
    RETRIES = 3

    def __init__(self, token: str, base_url: str):
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.endpoint = f"{self.base_url}/v1/messages"

    def _call(self, system: str, user: str, max_tokens: int = None) -> str:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        payload = {
            "model": self.MODEL,
            "max_tokens": max_tokens or self.MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        for attempt in range(self.RETRIES):
            try:
                r = requests.post(self.endpoint, headers=headers, json=payload, timeout=180)
                r.raise_for_status()
                data = r.json()
                return data["content"][0]["text"]
            except requests.HTTPError as e:
                if e.response.status_code == 429 and attempt < self.RETRIES - 1:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise
            except Exception:
                if attempt < self.RETRIES - 1:
                    time.sleep(5)
                    continue
                raise

    def _extract_json(self, text: str) -> Any:
        """Extract first valid JSON object or array from a text response."""
        # Try direct parse first
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # Try to find JSON block in markdown
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\}|\[[\s\S]*?\])\s*```", text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        # Try raw extraction of first { ... } block
        match = re.search(r"(\{[\s\S]*\})", text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        raise ValueError(f"Could not extract JSON from response:\n{text[:500]}")
