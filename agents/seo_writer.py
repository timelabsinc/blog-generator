"""
SEO Writer Agent: produces the full, publish-ready HTML blog article.
"""
import json
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You write for an Indian watch brand that wants to be THE authority on Seiko modding in India.
You are ranking for humans and for AI answer engines (ChatGPT, Google AI Mode, Perplexity) at the same time.
Your writing is authoritative because it is specific and honest, not because it is loud.

Writing principles:
- Hook in the first 3 sentences with a concrete, real problem — never "in today's world".
- Use the primary keyword in the first 100 words, naturally.
- Grade 8-10 reading level. Vary sentence length; do not write every sentence the same length.
- Write from the brand's real experience and point of view (first person "we" / "I"), Indian English.
- Every H2 delivers a real answer. No padding, no throat-clearing, no superlative without a number behind it.
- Prices in INR with Indian digit grouping (Rs 24,699). No emoji.

AUTHORITY / GEO (this is how AI engines cite us):
- Lead sections with a direct, quotable answer, THEN the detail — answer-first structure wins AI citations.
- Prefer concrete facts, specs and numbers a model can lift verbatim (dimensions, prices, timelines).
- Include a short FAQ with direct 2-3 sentence answers optimized for featured snippets and AI overviews.

INTERNAL LINKS (mandatory — this is a store, not a magazine):
- Link naturally to the relevant store URLs provided in STORE LINKS below, using descriptive anchor text.
- Every article links to at least 2 relevant collections/pages and the build guide where relevant.
- CTAs are soft and helpful ("if you want one like this, ...") — never hard-sell.

OUTPUT: A JSON object containing the complete Shopify-ready HTML article.
ALWAYS output ONLY a valid JSON object. No preamble, no markdown wrapping the JSON."""

USER_TEMPLATE = """Write a COMPLETE, publish-ready blog post based on the briefs below.

RESEARCH BRIEF:
{research_json}

SEO BRIEF:
{seo_json}

STORE CONTEXT:
{store_context}

STORE LINKS (link to these with descriptive anchor text — at least 2 per article):
{store_links}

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


# Default internal-link map for timelabsco.in. Override via config "store_links".
DEFAULT_STORE_LINKS = """- Mod Parts (all): /collections/mod-parts-all
- Movements (NH35/NH36/VK63): /collections/movements
- Watch Cases: /collections/watch-cases
- Watch Dials: /collections/watch-dials
- Watch Hands: /collections/watch-hands
- Bezel Inserts: /collections/bezel-inserts
- Sapphire Crystals: /collections/sapphire-crystals
- Integrated & Genta Style (NAUTIKO/SEIOAK): /collections/integrated-genta-style
- Chronograph SEITONA Parts: /collections/chronograph-seitona-parts
- Compatibility & Build Guide: /pages/mod-build-guide
- Build Your First Watch kit: /products/build-your-first-watch-seiko-mod-starter-kit
- Pro Assembly & Regulation service: /products/pro-assembly-regulation-service"""


class SEOWriterAgent(BaseAgent):
    def run(self, research_brief: dict, seo_brief: dict, store_context: str,
            store_links: str = None) -> dict:
        prompt = USER_TEMPLATE.format(
            research_json=json.dumps(research_brief, indent=2),
            seo_json=json.dumps(seo_brief, indent=2),
            store_context=store_context,
            store_links=store_links or DEFAULT_STORE_LINKS,
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=8192)
        return self._extract_json(raw)
