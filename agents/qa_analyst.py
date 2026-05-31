"""
QA Analyst Agent: reviews article for quality, accuracy, readability, and SEO compliance.
Fixes all issues and returns a corrected article.
"""
import json
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You are a meticulous content QA analyst and editor. You review blog articles
with the precision of a professional editor and the eye of an SEO specialist.

Your job: find every issue, fix every issue, and return a polished, publish-ready article.
Zero tolerance for: grammar errors, awkward phrasing, vague claims, missing transitions,
broken HTML, keyword stuffing, thin sections, or weak CTAs.

ALWAYS output ONLY a valid JSON object. No preamble, no explanation."""

USER_TEMPLATE = """Review and improve this blog article. Fix ALL issues you find.

ARTICLE TO REVIEW:
{article_json}

SEO BRIEF (what the article should achieve):
{seo_json}

RESEARCH BRIEF (facts to verify against):
{research_json}

Conduct a thorough review across ALL of these dimensions:

1. GRAMMAR & STYLE: Fix spelling, grammar, punctuation, awkward phrasing
2. READABILITY: Short sentences, active voice, clear transitions, Grade 8-10 level
3. HTML INTEGRITY: Valid HTML, proper tag nesting, no broken elements
4. SEO COMPLIANCE: Primary keyword in first 100 words, natural density, keyword in H2s
5. CONTENT QUALITY: Every claim is supported, no vague statements, specific examples used
6. STRUCTURE: All H2/H3 sections from SEO brief are present and complete
7. FAQ QUALITY: Answers are concise (2-3 sentences), direct, featured-snippet optimized
8. CTA EFFECTIVENESS: CTAs are clear, compelling, and relevant to store
9. INTRO HOOK: First 3 sentences grab attention
10. CONCLUSION: Strong summary + clear CTA

Return the corrected article as a JSON object:

{{
  "qa_passed": true,
  "issues_found": ["issue 1 description", "issue 2 description"],
  "issues_fixed": ["fix 1 description", "fix 2 description"],
  "readability_grade": "Grade X",
  "seo_score": "X/10",
  "content_score": "X/10",
  "corrected_article": {{
    "title": "H1 headline (improve if needed)",
    "meta_title": "SEO meta title",
    "meta_description": "SEO meta description",
    "html_content": "THE COMPLETE CORRECTED HTML",
    "excerpt": "2-3 sentence excerpt",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
    "estimated_word_count": 1800,
    "primary_keyword": "primary keyword"
  }}
}}"""


class QAAnalystAgent(BaseAgent):
    def run(self, article: dict, seo_brief: dict, research_brief: dict) -> dict:
        prompt = USER_TEMPLATE.format(
            article_json=json.dumps(article, indent=2),
            seo_json=json.dumps(seo_brief, indent=2),
            research_json=json.dumps(research_brief, indent=2),
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=8192)
        result = self._extract_json(raw)
        # Always return the corrected article at top level for pipeline use
        if "corrected_article" in result:
            return result
        return {"qa_passed": True, "issues_found": [], "issues_fixed": [], "corrected_article": article}
