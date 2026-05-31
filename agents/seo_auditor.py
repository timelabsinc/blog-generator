"""
SEO Auditor Agent: keyword strategy, article structure, and meta data.
"""
import json
from .base_agent import BaseAgent

SYSTEM_PROMPT = """You are a world-class SEO strategist with deep expertise in content marketing,
keyword research, and search intent analysis. You know exactly how to structure articles to rank
on Google and convert readers into customers.

ALWAYS output ONLY a valid JSON object. No preamble, no explanation."""

USER_TEMPLATE = """Based on the research brief below, create a complete SEO strategy for a blog article.

RESEARCH BRIEF:
{research_json}

STORE CONTEXT:
{store_context}

Design the full SEO plan as a JSON object:

{{
  "primary_keyword": "the single best keyword to target",
  "secondary_keywords": ["kw1", "kw2", "kw3", "kw4", "kw5"],
  "lsi_keywords": ["lsi1", "lsi2", "lsi3"],
  "search_intent": "informational | commercial | transactional | navigational",
  "target_word_count": 1800,
  "meta_title": "Compelling title under 60 characters with primary keyword",
  "meta_description": "Persuasive description 140-155 characters with primary keyword and CTA",
  "h1": "Main article headline (different from meta title, more engaging)",
  "article_structure": [
    {{
      "level": "H2",
      "text": "Section heading",
      "keyword_focus": "keyword to naturally include here",
      "content_notes": "What to cover in this section",
      "sub_sections": [
        {{
          "level": "H3",
          "text": "Sub-section heading",
          "content_notes": "Brief note on what to cover"
        }}
      ]
    }}
  ],
  "intro_hook": "Describe the opening hook strategy (question/stat/story/bold claim)",
  "cta_placement": "where and what CTAs to place (e.g., after intro, after section 3, in conclusion)",
  "faq_questions": ["FAQ question 1?", "FAQ question 2?", "FAQ question 3?"],
  "internal_link_suggestions": ["suggest pages on the site to link to"],
  "image_suggestions": ["image 1 description and alt text", "image 2 description and alt text"],
  "schema_type": "Article | HowTo | FAQ | BlogPosting",
  "estimated_read_time_minutes": 7
}}"""


class SEOAuditorAgent(BaseAgent):
    def run(self, research_brief: dict, store_context: str) -> dict:
        prompt = USER_TEMPLATE.format(
            research_json=json.dumps(research_brief, indent=2),
            store_context=store_context,
        )
        raw = self._call(SYSTEM_PROMPT, prompt, max_tokens=4096)
        return self._extract_json(raw)
