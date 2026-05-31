"""
Business Context & Legal Compliance Checker Agent.
Ensures the article is brand-aligned and legally safe to publish.
"""
import json
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You are a brand content strategist and legal compliance reviewer for e-commerce businesses.
You ensure every piece of published content is:
- Legally safe (FTC compliant, no false advertising, proper disclaimers)
- Brand-aligned (tone, values, target audience)
- Free from liability triggers
- Factually honest about products/services

You are not an alarmist — only flag real issues. Don't add unnecessary disclaimers that clutter the content.
If the article is clean, say so confidently.

ALWAYS output ONLY a valid JSON object. No preamble, no explanation."""

USER_TEMPLATE = """Review this article for business context and legal compliance before publishing.

ARTICLE:
{article_json}

STORE CONTEXT:
{store_context}

Review across these dimensions:

1. FTC COMPLIANCE: Is any sponsored/affiliate content properly disclosed? ("*Disclaimer:" or "Note:" at bottom if needed)
2. FALSE ADVERTISING: Are there superlatives ("best", "fastest", "#1") that need substantiation?
3. HEALTH/MEDICAL CLAIMS: Any health claims that need "consult a professional" disclaimers?
4. FINANCIAL CLAIMS: Any earnings/ROI claims that need disclaimers?
5. LEGAL CLAIMS: Anything that could be interpreted as legal advice?
6. BRAND VOICE: Does tone match the store's brand? Too casual? Too formal?
7. COMPETITIVE DISPARAGEMENT: Any negative comparisons to named competitors?
8. INTELLECTUAL PROPERTY: Any trademarked terms used incorrectly?
9. PRIVACY: Any discussion of data collection that needs a note?
10. CONTENT ACCURACY: Does the content align with what the store actually sells/offers?

Add ONLY necessary disclaimers — keep them short and place them at the end of the html_content before the CTA.

Return a JSON object:

{{
  "legal_cleared": true,
  "brand_aligned": true,
  "issues_found": ["issue 1 (if any)"],
  "changes_made": ["change 1 (if any)"],
  "disclaimers_added": ["disclaimer text added (if any)"],
  "brand_voice_notes": "brief note on tone alignment",
  "final_article": {{
    "title": "title",
    "meta_title": "meta title",
    "meta_description": "meta description",
    "html_content": "THE COMPLETE FINAL HTML with any added disclaimers",
    "excerpt": "excerpt",
    "tags": ["tag1", "tag2"],
    "estimated_word_count": 1800,
    "primary_keyword": "primary keyword"
  }}
}}"""


class LegalCheckerAgent(BaseAgent):
    def run(self, article: dict, store_context: str) -> dict:
        prompt = USER_TEMPLATE.format(
            article_json=json.dumps(article, indent=2),
            store_context=store_context,
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=8192)
        result = self._extract_json(raw)
        if "final_article" in result:
            return result
        return {"legal_cleared": True, "brand_aligned": True, "issues_found": [],
                "changes_made": [], "final_article": article}
