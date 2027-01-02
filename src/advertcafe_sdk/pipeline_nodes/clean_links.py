"""Clean links (external): sorts the results that come in by the kind of their link, as core's "Clean website field"
does for leads, before anything is deduped or made a lead. Takes items: a place (Search group: places) or a Google
result (Search group: search); it tells which by what the item carries. Changes nothing: each item goes on as it came,
with "source", "link" and "link_kind" added. Spends nothing.

    tick(sdk, node)   one run. Example: {"sorted": 1000, "outputs": {"website": 412, "social": 301, …}, "again_in": 60}
    NODE              SPEC + tick, for NodeRuntime

    an item                                                   source    link it reads   at
    --------------------------------------------------------  --------  --------------  ----------------------------
    a place (has "cid", or a "website" and no "link")         places    its website
    a Google result (has "link")                              search    its link
    the link names a Facebook group (a forum post)                                      "Forum post, not a business"
    no link                                                                             "No link"
    the business's own site: avax.hr                                                    "Own website"
    a social page: facebook.com/avaxrent, instagram, …                                  "Social page"
    a page ABOUT it: tripadvisor, rentalcars, wikipedia                                 "Listing"
    a Google redirect: google.com/url?q=…, /goto                                        "Google redirect"
    a Google Maps link                                                                  "Google Maps"
    anything else (Google Sites, a blog host)                                           "Other page"

The rules are advert.cafe's (sdk.links.kinds(), core lib/signals/website_kind.py), read once a run: never copied here.
A Google redirect is only sorted, never opened (owner, 2026-12-21).
"""

from __future__ import annotations

from advertcafe_sdk.links import kind_of
from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

#: Items per run (advert.cafe gives at most 1,000 a call)
PER_RUN = 1000
#: Seconds until it looks again while items are still waiting
SOON = 60

SPEC = {
    "key": "ext:clean_links",
    "title": "Clean links (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "What kind of link does each result have? Own website, social page, listing, Google redirect … "
             "Changes nothing. Runs outside core.",
    "icon": "clean",
    # holds only what is fed into it: an item no line brings any more leaves its outputs (core, after each run)
    "inputs": [{"key": "results", "label": "Results", "accepts": "item", "holds_only_what_comes_in": True}],
    "outputs": [
        {"key": "website", "label": "Own website", "carries": "item",
         "help": "The business's own site, such as avax.hr, also with a page behind it: avax.hr/en/cars."},
        {"key": "social", "label": "Social page", "carries": "item",
         "help": "A page on Facebook, Instagram, TikTok, LinkedIn, X, YouTube, Linktree, WhatsApp or Telegram."},
        {"key": "listing", "label": "Listing", "carries": "item",
         "help": "A page about the business on someone else's site: TripAdvisor, rentalcars.com, Wikipedia."},
        {"key": "google_redirect", "label": "Google redirect", "carries": "item",
         "help": "A link such as google.com/url?q=… : the real site is behind it. Kept as it is, never opened."},
        {"key": "maps", "label": "Google Maps", "carries": "item",
         "help": "A Google Maps link, such as maps.app.goo.gl/…"},
        {"key": "forum", "label": "Forum post, not a business", "carries": "item",
         "help": "A post in a Facebook group, such as someone asking for a car rental in Split."},
        {"key": "no_link", "label": "No link", "carries": "item",
         "help": "The result has no link at all: a place without a website."},
        {"key": "other", "label": "Other page", "carries": "item",
         "help": "A page on Google Sites or a free blog host (blogspot, wordpress.com)."},
    ],
}


def source_and_link(data: dict) -> tuple[str, str | None]:
    """("search", its link) for a Google result, ("places", its website) for a place."""
    if data.get("link") is not None and not data.get("cid"):
        return "search", data.get("link")
    return "places", data.get("website")


def output_of(link: str | None, kind: str, kinds: dict) -> str:
    """Which output a link goes to. A forum post first: its link is a Facebook page too."""
    if link and any(pattern in link.lower() for pattern in kinds["forum"]):
        return "forum"
    if kind == "none":
        return "no_link"
    for group in ("website", "social", "listing"):
        if kind in kinds[group]:
            return group
    if kind in ("google_redirect", "maps"):
        return kind
    return "other"


def tick(sdk, node: dict) -> dict:
    items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    if not items:
        return {"sorted": 0}
    kinds = sdk.links.kinds()
    to = {}
    for item in items:
        data = item["data"] or {}
        source, link = source_and_link(data)
        kind = kind_of(link, kinds["rules"])
        output = output_of(link, kind, kinds)
        to.setdefault(output, []).append({"key": item["key"],
                                          "data": {**data, "source": source, "link": link, "link_kind": kind}})
    for output, sorted_items in to.items():
        # moves: an item sorted again (its Google redirect was resolved) leaves the output it was at before
        sdk.nodes.add_items(node["id"], output, sorted_items, moves=True)
    counts = {output: len(sorted_items) for output, sorted_items in to.items()}
    return {"sorted": len(items), "outputs": counts, **({"again_in": SOON} if len(items) == PER_RUN else {})}


NODE = ExternalNode(SPEC, tick)
