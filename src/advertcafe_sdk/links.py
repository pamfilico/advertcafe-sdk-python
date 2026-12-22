"""`sdk.links`: what kind of link a URL is, by advert.cafe's own rules (core: lib/signals/website_kind.py). The rules
are read from advert.cafe, never copied here, so both sort a link the same way.

    rules = sdk.links.kinds()
    # {"rules": [{"kind": "facebook", "host_regex": "…"}, …], "website": ["website"], "social": [...],
    #  "listing": ["directory", "marketplace", "article"], "forum": ["facebook.com/groups/"]}
    kind_of("https://www.facebook.com/avaxrent", rules["rules"])       # "facebook"
    kind_of("https://www.google.com/url?q=https://avax.hr", rules["rules"])  # "google_redirect"
    kind_of("avax.hr", rules["rules"])                                   # "website"
    kind_of("", rules["rules"])                                          # "none"
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from advertcafe_sdk.namespace import Namespace


class Links(Namespace):
    def kinds(self, *, client: str | None = None) -> dict:
        """The rules, in order (the first that matches wins; none: "website"), and the kinds in each group."""
        return self._t.get(f"/sdk/clients/{self._client(client)}/link-kinds")

    def social_pages(self, links: list[str], *, client: str | None = None) -> dict:
        """The social page of each link (at most 1,000), by advert.cafe's rule. Nothing is visited.
        {"https://facebook.com/Novasol/posts/1": {"page": "facebook.com/novasol", "is_page": False}, …};
        page None: the link names no page (a photo, a group post)."""
        return self._t.post(f"/sdk/clients/{self._client(client)}/link-kinds/social-pages", {"links": links})["pages"]


def host_of(url: str) -> str:
    """Lower case, without www.; "" when unreadable. As core's url_rules._host."""
    raw = url if "//" in url else f"//{url}"
    try:
        host = (urlparse(raw).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def path_of(url: str) -> str:
    raw = url if "//" in url else f"//{url}"
    try:
        return urlparse(raw).path or ""
    except ValueError:
        return ""


def kind_of(url: str | None, rules: list[dict]) -> str:
    """The kind of a link, as core's find_what_kind_of_website_a_link_is: "none" when empty, the first rule whose
    host_regex (and path_regex, when it has one) matches, else "website"."""
    if not url or not str(url).strip():
        return "none"
    url = str(url).strip()
    host = host_of(url)
    for rule in rules:
        if not re.search(rule["host_regex"], host, re.I):
            continue
        if rule.get("path_regex") and not re.search(rule["path_regex"], path_of(url), re.I):
            continue
        return rule["kind"]
    return "website"
