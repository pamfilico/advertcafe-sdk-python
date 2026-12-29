"""One node per step a competitor goes through (external). They differ only in their step and words.

    HOMEPAGE, HOMEPAGE_CONTACTS, HOMEPAGE_METADATA, HOMEPAGE_SCORE, SITE, SITE_CONTACTS, SITE_METADATA, SOCIALS, FEATURES, PRICING, CONTENT

    a competitor that comes in                       recorded     the card, and where it goes
    -----------------------------------------------  -----------  ----------------------------------------
    not asked for yet                                "sent"       on the way
    done before (any pipeline, or a person's button) "done"       "done" at once, nothing paid twice
    the answer is saved                              "done"       "done"
    looked, nothing there (no price on the website)  "done"       "none"
    failed, and why                                  "failed"     "failed"

An item's key is the competitor's id. advert.cafe keeps each step's state; a run asks for the new ones and reads the
others. "Try again" on the card brings the failed ones in again, and they are started once more. Costs AI or crawls:
off until a person switches it on. No node knows another.
Mass balance: came in = waiting + on the way + done + none + failed; what no line brings any more leaves.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode

NEW_PER_RUN = 100
PER_CALL = 200
WHILE_WAITING = 30
EVERY_MINUTE = 60

DONE, NONE, FAILED = "done", "none", "failed"


def chunks(values: list, size: int) -> list[list]:
    return [values[start:start + size] for start in range(0, len(values), size)]


def spec_of(name: str, title: str, about: str, help: str, icon: str, done: str, none: str | None) -> dict:
    outputs = [{"key": DONE, "label": done, "carries": "item"}]
    if none:
        outputs.append({"key": NONE, "label": none, "carries": "item"})
    outputs.append({"key": FAILED, "label": "Failed", "carries": "item"})
    return {
        "key": f"ext:{name}", "title": f"{title} (SDK)", "scope": ["competitors"], "about": about, "help": help,
        "icon": icon, "asks_first": True,
        "inputs": [{"key": "competitors", "label": "Competitors", "accepts": "item", "counts_what_it_recorded": True,
                    "holds_only_what_comes_in": True}],
        "outputs": outputs, "settings": []}


def tick_of(step: str, has_none: bool):
    def tick(sdk, node: dict) -> dict:
        if not node["enabled"]:
            return {"not_run": "switched off", "again_in": EVERY_MINUTE}
        new = [item["key"] for item in sdk.nodes.coming_in(node["id"], limit=NEW_PER_RUN)]
        sent = [item["key"] for item in sdk.nodes.recorded_items(node["id"], "sent")["items"]]
        counts = {"started": 0, DONE: 0, NONE: 0, FAILED: 0, "on_the_way": 0}
        for keys, is_new in [(part, True) for part in chunks(new, PER_CALL)] + [(part, False) for part in chunks(sent, PER_CALL)]:
            answer = sdk.competitors.run_step(step, keys, retry_failed=is_new)
            counts["started"] += answer["started"]
            settle(sdk, node["id"], keys if is_new else [], answer, has_none, counts)
        more = counts["on_the_way"] or len(new) >= NEW_PER_RUN
        return {**counts, "again_in": WHILE_WAITING if more else EVERY_MINUTE}
    return tick


def settle(sdk, node_id: str, new: list[str], answer: dict, has_none: bool, counts: dict) -> None:
    by_output, failed_why, asked = {}, {}, []
    for key, now in answer["states"].items():
        state = DONE if now["state"] == NONE and not has_none else now["state"]
        if state in (DONE, NONE, FAILED):
            by_output.setdefault(state, []).append(key)
            counts[state] += 1
            if state == FAILED:
                failed_why.setdefault((now.get("reason") or "It failed")[:200], []).append(key)
        else:
            asked.append(key)
            counts["on_the_way"] += 1
    for output, keys in by_output.items():
        items = [{"key": key, "data": answer["items"].get(key) or {"competitor_id": key}} for key in keys]
        sdk.nodes.add_items(node_id, output, items, moves=True)
        if output != FAILED:
            sdk.nodes.record_items(node_id, keys, "done")
    for reason, keys in failed_why.items():
        sdk.nodes.record_items(node_id, keys, "failed", reason)
    newly_asked = [key for key in asked if key in new]
    if newly_asked:
        sdk.nodes.record_items(node_id, newly_asked, "sent")


def node_of(step: str, **words) -> ExternalNode:
    return ExternalNode(spec_of(**words), tick_of(step, has_none=words["none"] is not None))


HOMEPAGE = node_of(
    "homepage", name="competitor_scrape_homepage", title="Scrape homepage", icon="crawl", done="Homepage saved", none=None,
    about="Saves the text of each competitor's home page.",
    help="Connect Create competitor and Saved competitors. A website that was scraped before is read from the saved "
         "pages, not visited again.")
HOMEPAGE_CONTACTS = node_of(
    "homepage_contacts", name="competitor_homepage_contacts", title="Contacts on the homepage", icon="phone",
    done="Has contacts", none="None found",
    about="Emails, phones, logos and what the website is built on, from the home page. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\".")
HOMEPAGE_METADATA = node_of(
    "homepage_metadata", name="competitor_homepage_metadata", title="Metadata of the homepage", icon="search",
    done="Has metadata", none="None found",
    about="What the home page tells search engines: title, description, headings, languages, structured data. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\". For SEO and research.")
SOCIALS = node_of(
    "socials", name="competitor_socials", title="Social profiles on the homepage", icon="link",
    done="Has profiles", none="None found",
    about="The Facebook, Instagram, LinkedIn, YouTube, TikTok and X accounts each website links to. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\". Share buttons and single posts are left out.")
SITE_SOCIALS = node_of(
    "site_socials", name="competitor_website_socials", title="Social profiles on the whole website", icon="link",
    done="Has profiles", none="None found",
    about="Every account the whole website links to: its own, and those of its people, writers and customers. No AI.",
    help="Connect Scrape whole website → \"Website saved\".")
HOMEPAGE_SCORE = node_of(
    "homepage_score", name="competitor_homepage_score", title="Competitor homepage score", icon="score", done="Scored",
    none=None, about="Is it a competitor? Judged from its own home page. Costs AI.",
    help="Uses the client's competitor homepage schema. Example: a car rental software 0.90, a rental company 0.05. "
         "Mark competitors decides what the score means.")
SITE = node_of(
    "site", name="competitor_scrape_website", title="Scrape whole website", icon="crawl", done="Website saved", none=None,
    about="Saves every page of each competitor's website, in one language.",
    help="Connect Mark competitors → \"Qualified\". At most 100 pages a website. A website that was scraped before is read "
         "from the saved pages.")
SITE_CONTACTS = node_of(
    "site_contacts", name="competitor_website_contacts", title="Contacts on the whole website", icon="phone",
    done="Has contacts", none="None found",
    about="Emails, phones, logos and what the website is built on, from every saved page. No AI.",
    help="Connect Scrape whole website → \"Website saved\". Replaces what the home page alone gave.")
SITE_METADATA = node_of(
    "site_metadata", name="competitor_website_metadata", title="Metadata of the whole website", icon="search",
    done="Has metadata", none="None found",
    about="What every page tells search engines: titles, descriptions, headings, languages, structured data. No AI.",
    help="Connect Scrape whole website → \"Website saved\". Shows which searches each page is written for, and the questions "
         "its FAQ answers. Replaces what the home page alone gave.")
FEATURES = node_of(
    "features", name="competitor_features", title="Extract features", icon="list", done="Has features", none="None named",
    about="Everything each product does, read from all its pages. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". Each feature keeps the page it was read from.")
PRICING = node_of(
    "pricing", name="competitor_pricing", title="Extract pricing", icon="price", done="Has pricing", none="No price published",
    about="Every plan and price each competitor publishes, and how it charges. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". A price that is not written on the page is never kept.")
CONTENT = node_of(
    "content", name="competitor_content", title="Extract blog and content", icon="article", done="Has content",
    none="No blog or guides", about="What each competitor writes about: every article, by topic. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". Each article gets its topic, who it is for and the search it is "
         "written to win.")

NODES = [HOMEPAGE, HOMEPAGE_CONTACTS, HOMEPAGE_METADATA, HOMEPAGE_SCORE, SITE, SITE_CONTACTS, SITE_METADATA, SOCIALS, SITE_SOCIALS,
         FEATURES, PRICING, CONTENT]
