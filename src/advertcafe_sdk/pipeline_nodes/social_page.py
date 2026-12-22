"""Social page (external): which page each social link belongs to. Placed after Clean links → Social page. A post's
link names its page (facebook.com/NovasolGlobal/posts/… is on facebook.com/novasolglobal); the item goes on with
"social_page" added ("page" is already Serper's results page, kept). Nothing is visited, merged or spent: two posts
of one page both come out with the same "social_page".

    tick(sdk, node)   one run. Example: {"sorted": 304, "outputs": {"page": 120, "post": 170, "no_page": 14}}
    NODE              SPEC + tick, for NodeRuntime

    the link                                                   social_page                   at
    ---------------------------------------------------------  ----------------------------  ---------------------
    facebook.com/avaxrentacar (the page itself)                facebook.com/avaxrentacar     "Page"
    facebook.com/NovasolGlobal/posts/your-2025-…/102…/          facebook.com/novasolglobal    "Post on a page"
    facebook.com/photo.php?fbid=1, a video, a share link       (none)                        "No page in the link"

The rule is advert.cafe's (sdk.links.social_pages(), core lib/signals/social_page.py): never copied here.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode

#: Items per run (advert.cafe gives at most 1,000 a call, and reads at most 1,000 links a call)
PER_RUN = 1000
#: Seconds until it looks again while items are still waiting
SOON = 60

SPEC = {
    "key": "ext:social_page",
    "title": "Social page (SDK)",
    "about": "Which page is each social link on? A post's link names its page. Nothing is opened. Runs outside core.",
    "icon": "social",
    "inputs": [{"key": "links", "label": "Social links", "accepts": "item"}],
    "outputs": [
        {"key": "page", "label": "Page", "carries": "item",
         "help": "The link is the page itself, such as facebook.com/avaxrentacar."},
        {"key": "post", "label": "Post on a page", "carries": "item",
         "help": "A post, such as facebook.com/NovasolGlobal/posts/… : it goes on with its page, "
                 "facebook.com/novasolglobal."},
        {"key": "no_page", "label": "No page in the link", "carries": "item",
         "help": "A photo, a video or a share link that does not name a page, such as facebook.com/photo.php?fbid=…"},
    ],
}


def output_of(found: dict) -> str:
    if not found.get("page"):
        return "no_page"
    return "page" if found.get("is_page") else "post"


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


NODE = ExternalNode(SPEC, tick)
