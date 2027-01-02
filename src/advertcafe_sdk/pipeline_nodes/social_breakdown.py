"""Facebook breakdown and Instagram breakdown (external): what kind of link each one is on its platform: the page
(profile) itself, something on a page (a post, a tab), or a link that names no page. Placed after Social page →
Facebook / Instagram. The item goes on with "social_page" added (the page it is on; "page" is already Serper's results
page, kept). Nothing is visited, merged or spent: two posts of one page both come out with the same "social_page".

    FACEBOOK, INSTAGRAM      the two nodes (SPEC + tick, for NodeRuntime)
    tick(sdk, node, spec)    one run. Example: {"sorted": 25, "outputs": {"page": 19, "on_page": 4, "no_page": 2}}

    the link                                                   social_page                   at
    ---------------------------------------------------------  ----------------------------  ------------------------
    facebook.com/avaxrentacar (the page itself)                facebook.com/avaxrentacar     "Page"
    facebook.com/NovasolGlobal/posts/…                         facebook.com/novasolglobal    "Post on a page"
    facebook.com/photo.php?fbid=1, a group post                (none)                        "No page in the link"
    instagram.com/split.cars                                   instagram.com/split.cars      "Profile"
    instagram.com/split.cars/reels/                            instagram.com/split.cars      "On a profile"
    instagram.com/p/C1a…, /reel/C9x…, /explore/tags/…          (none)                        "Post or reel, no profile"

The rule is advert.cafe's (sdk.links.social_pages(), core lib/signals/social_page.py): never copied here.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

#: Items per run (advert.cafe gives at most 1,000 a call, and reads at most 1,000 links a call)
PER_RUN = 1000
#: Seconds until it looks again while items are still waiting
SOON = 60


def spec_of(key: str, title: str, platform: str, labels: dict, helps: dict) -> dict:
    return {
        "key": key,
        "title": title,
        "scope": COMMON,
        "category": categories.RESULTS,
        "about": f"Which {platform} links are the page itself, and which are posts? Nothing is opened. Runs outside "
                 "core.",
        "help": f"Connect Social page's \"{platform}\".",
        "icon": "social",
        # holds only what is fed into it: an item no line brings any more leaves its outputs (core, after each run)
        "inputs": [{"key": "links", "label": f"{platform} links", "accepts": "item",
                    "holds_only_what_comes_in": True}],
        "outputs": [{"key": output, "label": label, "carries": "item", "help": helps[output]}
                    for output, label in labels.items()],
    }


FACEBOOK_SPEC = spec_of(
    "ext:facebook_breakdown", "Facebook breakdown (SDK)", "Facebook",
    {"page": "Page", "on_page": "Post on a page", "no_page": "No page in the link"},
    {"page": "The link is the page itself, such as facebook.com/avaxrentacar.",
     "on_page": "A post, such as facebook.com/NovasolGlobal/posts/… : it goes on with its page, "
                "facebook.com/novasolglobal.",
     "no_page": "A photo, a video, a share link or a group post that does not name a page, such as "
                "facebook.com/photo.php?fbid=…"})

INSTAGRAM_SPEC = spec_of(
    "ext:instagram_breakdown", "Instagram breakdown (SDK)", "Instagram",
    {"page": "Profile", "on_page": "On a profile", "no_page": "Post or reel, no profile"},
    {"page": "The link is the profile itself, such as instagram.com/split.cars.",
     "on_page": "A tab of a profile, such as instagram.com/split.cars/reels/ : it goes on with its profile.",
     "no_page": "A post or a reel, such as instagram.com/p/C1a… : its link does not name the profile."})


def output_of(found: dict) -> str:
    if not found.get("page"):
        return "no_page"
    return "page" if found.get("is_page") else "on_page"


def tick(sdk, node: dict) -> dict:
    items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    if not items:
        return {"sorted": 0}
    links = sorted({str((item["data"] or {}).get("link") or "") for item in items} - {""})
    pages = sdk.links.social_pages(links) if links else {}
    to = {}
    for item in items:
        data = item["data"] or {}
        found = pages.get(str(data.get("link") or ""), {})
        to.setdefault(output_of(found), []).append({"key": item["key"], "data": {**data, "social_page": found.get("page")}})
    for output, sorted_items in to.items():
        sdk.nodes.add_items(node["id"], output, sorted_items)
    counts = {output: len(sorted_items) for output, sorted_items in to.items()}
    return {"sorted": len(items), "outputs": counts, **({"again_in": SOON} if len(items) == PER_RUN else {})}


FACEBOOK = ExternalNode(FACEBOOK_SPEC, tick)
INSTAGRAM = ExternalNode(INSTAGRAM_SPEC, tick)
