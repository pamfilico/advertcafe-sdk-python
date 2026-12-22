"""`sdk.content`: the pages advert.cafe writes and publishes for a client's site, and the JSON the site renders.
Routes: /api/v1/content/client/<client_id>/... (signed in) and /api/v1/public/content/<public_key>/... (public).

    sdk.content.pages.list()                  # every page with each language's status and date
    sdk.content.pages.get(page_id)            # one page with all its languages
    sdk.content.delivery()                    # how the site gets its content: {public_key, site_url, …}
    sdk.content.results(page_id, days=30)     # visits, sources, scroll, call-to-action clicks, leads, Google numbers

    # What the site itself reads (public: the key only says which site, everything in it is published anyway)
    sdk.content.public_pages(public_key)                  # [{slug, kind, languages, updated_at}] for the sitemap
    sdk.content.public_page(public_key, "a-slug", "en")   # one published page in one language
    sdk.content.export(public_key)            # {site, generated_at, pages: [...]}: what `advertcafe content pull` writes

Only published versions are public; a page that is not there is `AdvertcafeNotFound` (a 404, never a 5xx), so a site
can tell "gone" from "advert.cafe is down".
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class ContentPages(Namespace):
    def _pages(self, client: str | None) -> str:
        return f"/content/client/{self._client(client)}/pages"

    def list(self, *, client: str | None = None):
        """`GET /content/client/<id>/pages`: [{id, kind, slug, versions: [{locale, status, publish_at,
        published_at, …}], …}]."""
        return self._t.get(self._pages(client))

    def get(self, page_id: str, *, client: str | None = None) -> dict:
        """`GET /content/client/<id>/pages/<page_id>`: one page with all its languages."""
        return self._t.get(f"{self._pages(client)}/{seg(page_id)}")


class Content(Namespace):
    def __init__(self, transport, default_client: str | None = None):
        super().__init__(transport, default_client)
        self.pages = ContentPages(transport, default_client)

    def delivery(self, *, client: str | None = None) -> dict:
        """`GET /content/client/<id>/delivery`: the public key and address, the site's refresh address, last refresh."""
        return self._t.get(f"/content/client/{self._client(client)}/delivery")

    def results(self, page_id: str, days: int = 30, *, client: str | None = None) -> dict:
        """`GET /content/client/<id>/pages/<page_id>/results?days=`: {days, visits, visitors, sources,
        scroll_median, ctas, contact_forms, demo_plays, leads, google}."""
        return self._t.get(f"/content/client/{self._client(client)}/pages/{seg(page_id)}/results",
                           params={"days": days})

    def public_pages(self, public_key: str) -> list[dict]:
        """`GET /public/content/<public_key>/pages`: the published pages, for a sitemap and an index."""
        return self._t.get(f"/public/content/{seg(public_key)}/pages")

    def public_page(self, public_key: str, slug: str, locale: str | None = None) -> dict:
        """`GET /public/content/<public_key>/pages/<slug>?locale=`: one published page, the JSON a site renders
        (title, meta_description, h1, share_image, blocks, faq, tracking)."""
        params = {"locale": locale} if locale else None
        return self._t.get(f"/public/content/{seg(public_key)}/pages/{seg(slug)}", params=params)

    def export(self, public_key: str) -> dict:
        """`GET /public/content/<public_key>/content.json`: everything published, in one file:
        {site, generated_at, pages: [ …one public_page answer per page and language… ]}."""
        return self._t.get(f"/public/content/{seg(public_key)}/content.json")
