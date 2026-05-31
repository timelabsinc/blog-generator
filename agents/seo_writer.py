"""
SEO Writer Agent: produces the full, publish-ready HTML blog article.
"""
import json
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You are an elite SEO content writer who produces articles that rank #1 on Google
AND convert readers into buyers. Your writing is engaging, authoritative, and genuinely helpful.

Writing principles:
- Hook readers in the first 3 sentences
- Use the primary keyword in the first 100 words naturally
- Write at a Grade 8-10 reading level (accessible but not dumbed down)
- Every H2 section must deliver real value — no fluff, no padding
- Use specific numbers, examples, and stories to make points memorable
- Short paragraphs (2-4 sentences max)
- Active voice, second person ("you") to speak directly to the reader
- Include transition sentences between sections for flow
- CTAs should feel helpful, not salesy
- FAQs use concise, direct answers optimized for featured snippets

OUTPUT: A JSON object containing the complete Shopify-ready HTML article.
ALWAYS output ONLY a valid JSON object. No preamble, no markdown wrapping the JSON."""

USER_TEMPLATE = """Write a COMPLETE, publish-ready blog post based on the briefs below.

RESEARCH BRIEF:
{research_json}

SEO BRIEF:
{seo_json}

STORE CONTEXT:
{store_context}

REQUIREMENTS:
1. Use the exact H1 from the SEO brief as the article title
2. Follow the article_structure exactly (all H2s and H3s in order)
3. Write EVERY section fully — no "[Content here]" placeholders
4. Include ALL faq_questions from the SEO brief in an FAQ section (use <h2>Frequently Asked Questions</h2>)
5. Format: clean Shopify-compatible HTML using only: <h2>, <h3>, <p>, <ul>, <ol>, <li>, <strong>, <em>, <blockquote>, <a>
6. Natural keyword density: primary keyword 2-3x per 500 words
7. Add Shopify image placeholders: <img src="PLACEHOLDER" alt="descriptive alt text" />
8. For CTAs, use: <p class="blog-cta"><strong>CTA text here</strong></p>
9. Total word count should match target_word_count from SEO brief
10. End with a strong conclusion + CTA paragraph

OUTPUT JSON structure:
{{
  "title": "The H1 headline",
  "meta_title": "SEO meta title (from brief)",
  "meta_description": "SEO meta description (from brief)",
  "html_content": "THE COMPLETE HTML ARTICLE — start directly with the intro paragraph, NO <html>/<body>/<head> tags",
  "excerpt": "2-3 sentence compelling excerpt for the blog listing page",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "estimated_word_count": 1800,
  "primary_keyword": "the primary keyword used"
}}"""


class SEOWriterAgent(BaseAgent):
    def run(self, research_brief: dict, seo_brief: dict, store_context: str) -> dict:
        prompt = USER_TEMPLATE.format(
            research_json=json.dumps(research_brief, indent=2),
            seo_json=json.dumps(seo_brief, indent=2),
            store_context=store_context,
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=8192)
        return self._extract_json(raw)
