"""
Shopify Admin REST API client.
Handles blog creation, article drafting and publishing.
"""
import requests
from typing import Optional


class ShopifyClient:
    def __init__(self, store_url: str, admin_token: str, api_version: str = "2024-10"):
        self.base = f"https://{store_url}/admin/api/{api_version}"
        self.headers = {
            "X-Shopify-Access-Token": admin_token,
            "Content-Type": "application/json",
        }

    def _get(self, path: str, params: dict = None) -> dict:
        r = requests.get(f"{self.base}{path}", headers=self.headers, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, payload: dict) -> dict:
        r = requests.post(f"{self.base}{path}", headers=self.headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

    def _put(self, path: str, payload: dict) -> dict:
        r = requests.put(f"{self.base}{path}", headers=self.headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

    def list_blogs(self) -> list:
        return self._get("/blogs.json").get("blogs", [])

    def get_blog(self, blog_id: int) -> dict:
        return self._get(f"/blogs/{blog_id}.json").get("blog", {})

    def create_draft_article(
        self,
        blog_id: int,
        title: str,
        body_html: str,
        excerpt: str,
        tags: list,
        author: str = "Hermes AI",
        seo_title: Optional[str] = None,
        seo_description: Optional[str] = None,
    ) -> dict:
        payload = {
            "article": {
                "title": title,
                "author": author,
                "body_html": body_html,
                "summary_html": f"<p>{excerpt}</p>",
                "tags": ", ".join(tags),
                "published": False,
                "blog_id": blog_id,
                "metafields": [],
            }
        }
        if seo_title:
            payload["article"]["metafields"].append(
                {"namespace": "global", "key": "title_tag", "value": seo_title, "type": "single_line_text_field"}
            )
        if seo_description:
            payload["article"]["metafields"].append(
                {"namespace": "global", "key": "description_tag", "value": seo_description, "type": "single_line_text_field"}
            )
        return self._post(f"/articles.json", payload).get("article", {})

    def publish_article(self, article_id: int) -> dict:
        payload = {"article": {"id": article_id, "published": True}}
        return self._put(f"/articles/{article_id}.json", payload).get("article", {})

    def get_article(self, article_id: int) -> dict:
        return self._get(f"/articles/{article_id}.json").get("article", {})

    def delete_article(self, article_id: int):
        requests.delete(
            f"{self.base}/articles/{article_id}.json",
            headers=self.headers,
            timeout=30,
        )

    def update_article(self, article_id: int, **fields) -> dict:
        payload = {"article": {"id": article_id, **fields}}
        return self._put(f"/articles/{article_id}.json", payload).get("article", {})

    def admin_article_url(self, store_url: str, article_id: int, blog_id: int) -> str:
        return f"https://{store_url}/admin/articles/{article_id}"
