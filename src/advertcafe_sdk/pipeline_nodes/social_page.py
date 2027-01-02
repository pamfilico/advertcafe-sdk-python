"""Social page (external): which platform each social link is on. Placed after Clean links → Social page. Each item
goes on as it came, at its platform's output; its "link_kind" is the platform Clean links found (else the link is read
again with advert.cafe's rules, sdk.links.kinds()). Nothing is visited, merged or spent. What kind of page it is (the
page itself, a post, no page in the link) is the next node's question: Facebook breakdown, Instagram breakdown
(social_breakdown.py). Owner, 2026-12-24: "social page should break down into facebook instagram etc... THEN add
another 2 nodes maybe instagram breakdown and facebook breakdown".

    tick(sdk, node)   one run. Example: {"sorted": 32, "outputs": {"facebook": 25, "instagram": 6, "other": 1}}
    NODE              SPEC + tick, for NodeRuntime

    the link                                       at
    ---------------------------------------------  -------------------------------
    facebook.com/avaxrentacar, a post, a photo     "Facebook"
    instagram.com/split.cars, a post, a reel       "Instagram"
    tiktok.com/@splitcars                          "TikTok"
    linkedin.com/company/…                         "LinkedIn"
    youtube.com/@…                                 "YouTube"
    x.com/…, twitter.com/…                         "X (Twitter)"
    linktr.ee, wa.me, t.me, anything else          "Other social"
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
#: The platforms with an output of their own (core lib/signals/website_kind.py SOCIAL_KINDS); the rest: "other"
PLATFORMS = {"facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok", "linkedin": "LinkedIn",
             "youtube": "YouTube", "x_twitter": "X (Twitter)"}

SPEC = {
    "key": "ext:social_page",
    "title": "Social page (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "Which platform is each social link on? Facebook, Instagram, TikTok … Nothing is opened. Runs outside "
             "core.",
    "help": "Connect Clean links' \"Social page\". Then Facebook breakdown or Instagram breakdown says which links are "
            "the page itself and which are posts.",
    "icon": "social",
    # holds only what is fed into it: an item no line brings any more leaves its outputs (core, after each run)
    "inputs": [{"key": "links", "label": "Social links", "accepts": "item", "holds_only_what_comes_in": True}],
    "outputs": [
        *[{"key": key, "label": label, "carries": "item", "help": f"Links on {label}."}
          for key, label in PLATFORMS.items()],
        {"key": "other", "label": "Other social", "carries": "item",
         "help": "Linktree, WhatsApp, Telegram and any other social link, such as linktr.ee/splitcars."},
    ],
}


def output_of(platform: str) -> str:
    return platform if platform in PLATFORMS else "other"


def tick(sdk, node: dict) -> dict:
    items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    if not items:
        return {"sorted": 0}
    rules = None
    to = {}
    for item in items:
        data = item["data"] or {}
        platform = data.get("link_kind")
        if not platform:  # not from Clean links: read the link with advert.cafe's rules
            rules = rules if rules is not None else sdk.links.kinds()["rules"]
            platform = kind_of(data.get("link") or data.get("website"), rules)
        to.setdefault(output_of(platform), []).append({"key": item["key"], "data": data})
    for output, sorted_items in to.items():
        sdk.nodes.add_items(node["id"], output, sorted_items)
    counts = {output: len(sorted_items) for output, sorted_items in to.items()}
    return {"sorted": len(items), "outputs": counts, **({"again_in": SOON} if len(items) == PER_RUN else {})}


NODE = ExternalNode(SPEC, tick)
