"""
Research Agent: searches the web for content, statistics, and competitor angles.
Uses DuckDuckGo for free web search + BeautifulSoup for content extraction.
"""
import re
import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You are an elite content research analyst. Your job is to synthesize
web research into a structured brief that will power a world-class SEO blog article.

Be thorough, factual, and always cite sources. Extract specific statistics, dates, and
expert quotes where available. Identify what makes the target audience tick — their fears,
goals, and questions.

ALWAYS output ONLY a valid JSON object. No preamble, no explanation."""

USER_TEMPLATE = """I have searched the web for "{topic}" and gathered the following raw content:

=== SEARCH RESULTS & EXTRACTED CONTENT ===
{web_content}
===========================================

Store/Brand Context:
{store_context}

Based on this research, produce a comprehensive research brief as a JSON object with exactly this structure:

{{
  "topic": "the exact topic",
  "target_audience": "detailed description of who this is for and what they care about",
  "pain_points": ["pain point 1", "pain point 2", "pain point 3"],
  "key_insights": ["insight 1", "insight 2", "insight 3", "insight 4", "insight 5"],
  "statistics": [
    {{"stat": "specific statistic or data point", "source": "source name"}}
  ],
  "competitor_angles": ["how competitor 1 covers this", "how competitor 2 covers this"],
  "content_gaps": ["gap 1 — what competitors miss", "gap 2"],
  "recommended_angle": "the unique angle our article should take to stand out",
  "expert_quotes": ["quote or paraphrase with attribution if found"],
  "trending_subtopics": ["related subtopic 1", "related subtopic 2"],
  "sources": [
    {{"title": "page title", "url": "url", "key_insight": "what we learned from this page"}}
  ]
}}"""


def _fetch_url(url: str, timeout: int = 8) -> str:
    """Fetch and extract text content from a URL."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; ResearchBot/1.0)"}
        r = requests.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 40]
        return "\n".join(lines[:80])  # limit per page
    except Exception:
        return ""


def _web_search(topic: str, max_results: int = 8) -> list[dict]:
    """Search DuckDuckGo and return results."""
    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(topic, max_results=max_results, region="wt-wt"):
            results.append(r)
    return results


class ResearchAgent(BaseAgent):
    def run(self, topic: str, store_context: str) -> dict:
        # Web search — two queries for broader coverage
        queries = [topic, f"{topic} statistics tips best practices 2024 2025"]
        all_results = []
        seen_urls = set()
        for q in queries:
            for r in _web_search(q, max_results=6):
                if r.get("href") not in seen_urls:
                    seen_urls.add(r.get("href", ""))
                    all_results.append(r)

        # Extract content from top results
        web_content_parts = []
        for i, result in enumerate(all_results[:8]):
            url = result.get("href", "")
            title = result.get("title", "")
            snippet = result.get("body", "")
            page_text = _fetch_url(url) if url else ""
            section = f"--- Source {i+1}: {title} ---\nURL: {url}\nSnippet: {snippet}"
            if page_text:
                section += f"\nContent: {page_text[:1500]}"
            web_content_parts.append(section)

        web_content = "\n\n".join(web_content_parts)

        prompt = USER_TEMPLATE.format(
            topic=topic,
            web_content=web_content[:12000],
            store_context=store_context,
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=4096)
        return self._extract_json(raw)
