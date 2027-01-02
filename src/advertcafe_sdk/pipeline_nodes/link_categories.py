"""Link categories (external): sorts the leads that come in by the kind of link they have. The first sort node on the
SDK: rules as data, no SQL; advert.cafe compiles them to one statement (core's own Link categories,
nodes/own_website/work.py, is the same sort written in SQL; both must give the same counts).

    RULES       the sort, in order: the first that holds wins; OTHERWISE for the rest
    tick(sdk, node)   one run. Example: {"counts": {"website": 25714, "social": 1545, …}, "took_ms": 840, "again_in": 60}
    NODE        SPEC + tick, for NodeRuntime

    a lead                                                    at
    --------------------------------------------------------  -------------------------------------------
    its link not labelled yet (website_kind empty)            "Not checked yet" (moves on once labelled)
    labelled website, an address such as potos.gr, not in     "Pure website"
    the client's directory list
    labelled website, another address (name.wix.com) or a     "Other"
    directory the client listed (ferryscanner.com)
    a social link, or a confirmed social page kept aside      "Socials"
    anything else (no link, a directory, Google Maps)         "Other"
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.rules import all_of, any_of, fact, has_page, not_, rule
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Kinds of links that are a page of the business on a social network
SOCIAL_KINDS = ["facebook", "instagram", "tiktok", "linkedin", "x_twitter", "youtube", "linktree"]
#: "potos.gr" and "potos.com.gr", not "potos.wix.com". Without www
OWN_ADDRESS = r"^[^.]+\.([^.]+|(com|co|org|net|gov|edu|ac|or|ne)\.[a-z]{2})$"
#: Sorts again every minute: a lead's label changes in the background; nothing new in costs one small read
SOON = 60

# A person can empty the field, and the label then still says "website"
HAS_WEBSITE = all_of(fact("website_kind") == "website", not_(fact("website").blank()))
OWN = all_of(HAS_WEBSITE, fact("website_host").matches(OWN_ADDRESS), not_(fact("website_host").in_list("directory")))
SOCIAL = any_of(fact("website_kind").one_of(SOCIAL_KINDS), has_page(SOCIAL_KINDS))

RULES = [
    rule("not_checked", when=fact("website_kind").missing()),
    rule("website", when=OWN),
    rule("no_website", when=HAS_WEBSITE),
    rule("social", when=SOCIAL),
]
OTHERWISE = "no_website"

SPEC = {
    "key": "ext:link_categories",
    "title": "Link categories (SDK)",
    "scope": LEADS,
    "category": categories.RESULTS,
    "about": "What kind of link does the lead have? Runs outside core.",
    "icon": "own_website",
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [
        {"key": "website", "label": "Pure website", "carries": "lead",
         "help": "A normal address, such as name.gr, also with a page or parameters behind it: name.gr/cars?lang=en."},
        {"key": "social", "label": "Socials", "carries": "lead",
         "help": "No website, but a page on Facebook, Instagram, TikTok, LinkedIn, X, YouTube or Linktree."},
        {"key": "no_website", "label": "Other", "carries": "lead",
         "help": "An address on another site, such as name.wix.com, or a directory the client listed (ferryscanner.com),"
                 " or no website and no social page."},
        {"key": "not_checked", "label": "Not checked yet", "carries": "lead",
         "help": "The link is not labelled yet; it moves on by itself once it is."},
    ],
}


def tick(sdk, node: dict) -> dict:
    return {**sdk.nodes.sort(node["id"], RULES, otherwise=OTHERWISE), "again_in": SOON}


NODE = ExternalNode(SPEC, tick)
