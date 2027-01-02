"""One node per step a competitor goes through (external). They differ only in their step and words.

    HOMEPAGE, HOMEPAGE_CONTACTS, HOMEPAGE_METADATA, HOMEPAGE_SCORE, SITE, SITE_CONTACTS, SITE_METADATA, SOCIALS, CONTENT,
    ROBOTS, SITEMAPS, SITEMAP_LINKS, PRICE_PAGES, PRICE_DRAFT, PRICE_CHECK, PRICE_PROOF, FEATURES_DRAFT, FEATURES_JOIN; PRICING, FEATURES: those in one node

    a competitor that comes in                       recorded     the card, and where it goes
    -----------------------------------------------  -----------  ----------------------------------------
    not asked for yet                                "sent"       on the way
    done before (any pipeline, or a person's button) "done"       "done" at once, nothing paid twice
    the answer is saved                              "done"       "done"
    looked, nothing there (no price on the website)  "done"       "none"
    small models are not sure (Check prices only)    "done"       "doubt"
    failed, and why                                  "failed"     "failed"

An item's key is the competitor's id. advert.cafe keeps each step's state; a run asks for the new ones and reads the
others. "Try again" on the card brings the failed ones in again, and they are started once more. Costs AI or crawls:
off until a person switches it on. No node knows another.
A node that reads something also has an output of its own kind (Prove prices: "Prices", carries "pricing"): one item
per competitor at "done", with the answer inside, for a later node that takes prices. It is the same competitors again
("overlaps"), so it is not in the balance.
Sitemaps and Sitemap links find several things at one competitor: those outputs carry "sitemap" and "link", one item each,
placed by advert.cafe before the competitor itself is. They are not in the balance either, and leave with their competitor.
A step that ended again since (a person's button; a crawl that waited days for a crawler at a home address): the
competitor is put where it belongs now, and the nodes after it get it again and read the new pages.
Mass balance: came in = waiting + on the way + done + none + doubt + failed; what no line brings any more leaves.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

NEW_PER_RUN = 100
PER_CALL = 200
#: sitemaps and their links are placed for this many competitors a call
PLACED_PER_CALL = 10
WHILE_WAITING = 30
EVERY_MINUTE = 60

DONE, NONE, DOUBT, FAILED = "done", "none", "doubt", "failed"


def chunks(values: list, size: int) -> list[list]:
    return [values[start:start + size] for start in range(0, len(values), size)]


def spec_of(name: str, category: str, title: str, about: str, help: str, icon: str, done: str, none: str | None,
            answer: tuple[str, str] | None = None, doubt: str | None = None, found: list[dict] | None = None) -> dict:
    outputs = [{"key": DONE, "label": done, "carries": "item"}]
    if none:
        outputs.append({"key": NONE, "label": none, "carries": "item"})
    if doubt:
        outputs.append({"key": DOUBT, "label": doubt, "carries": "item"})
    outputs.append({"key": FAILED, "label": "Failed", "carries": "item"})
    if answer:
        carries, label = answer
        outputs.append({"key": carries, "label": label, "carries": carries, "overlaps": True,
                        "help": f"What was read, one per competitor at \"{done}\". Only into a node that takes "
                                f"{label.lower()}."})
    outputs += [{**one, "overlaps": True} for one in found or []]
    return {
        "key": f"ext:{name}", "title": f"{title} (SDK)", "scope": COMPETITORS, "category": category,
        "about": about, "help": help, "icon": icon, "asks_first": True,
        "inputs": [{"key": "competitors", "label": "Competitors", "accepts": "item", "counts_what_it_recorded": True,
                    "holds_only_what_comes_in": True}],
        "outputs": outputs, "settings": []}


def tick_of(step: str, has_none: bool, carries: str | None = None, found: list[str] | None = None, tells: tuple = ()):
    """``found``: its outputs that hold several things per competitor; ``tells``: what of the step's answer goes into the
    competitor's item. Example: ("robots_url", "robots_file")."""
    def tick(sdk, node: dict) -> dict:
        if not node["enabled"]:
            return {"not_run": "switched off", "again_in": EVERY_MINUTE}
        new = [item["key"] for item in sdk.nodes.coming_in(node["id"], limit=NEW_PER_RUN)]
        sent = [item["key"] for item in sdk.nodes.recorded_items(node["id"], "sent")["items"]]
        moved = sdk.competitors.moved(step, node["id"])
        counts = {"started": 0, DONE: 0, NONE: 0, DOUBT: 0, FAILED: 0, "on_the_way": 0}
        for keys, is_new in [(part, True) for part in chunks(new, PER_CALL)] + [(part, False) for part in chunks(sent, PER_CALL)] + \
                [(part, False) for part in chunks([key for key in moved if key not in new + sent], PER_CALL)]:
            answer = sdk.competitors.run_step(step, keys, retry_failed=is_new)
            counts["started"] += answer["started"]
            if found:
                finished = [key for key, now in answer["states"].items() if now["state"] in (DONE, NONE, FAILED)]
                for part in chunks(finished, PLACED_PER_CALL):
                    for output, count in sdk.nodes.place_found(node["id"], step, part, {one: one for one in found}).items():
                        counts[output] = counts.get(output, 0) + count
            settle(sdk, node["id"], keys if is_new else [], answer, has_none, counts, tells)
        if carries:
            counts["given"] = sdk.nodes.fill_answers(node["id"], carries, of_output=DONE)["items"]
        more = counts["on_the_way"] or len(new) >= NEW_PER_RUN
        return {**counts, "again_in": WHILE_WAITING if more else EVERY_MINUTE}
    return tick


def settle(sdk, node_id: str, new: list[str], answer: dict, has_none: bool, counts: dict,
           tells: tuple = ()) -> None:
    by_output, failed_why, asked = {}, {}, []
    for key, now in answer["states"].items():
        state = DONE if now["state"] == NONE and not has_none else now["state"]
        if state in (DONE, NONE, DOUBT, FAILED):
            by_output.setdefault(state, []).append(key)
            counts[state] += 1
            if state == FAILED:
                failed_why.setdefault((now.get("reason") or "It failed")[:200], []).append(key)
        else:
            asked.append(key)
            counts["on_the_way"] += 1
    for output, keys in by_output.items():
        items = [{"key": key, "data": {**(answer["items"].get(key) or {"competitor_id": key}),
                                        **{name: answer["states"][key][name] for name in tells if name in answer["states"][key]}}}
                 for key in keys]
        sdk.nodes.add_items(node_id, output, items, moves=True)
        if output != FAILED:
            sdk.nodes.record_items(node_id, keys, "done")
    for reason, keys in failed_why.items():
        sdk.nodes.record_items(node_id, keys, "failed", reason)
    newly_asked = [key for key in asked if key in new]
    if newly_asked:
        sdk.nodes.record_items(node_id, newly_asked, "sent")


def node_of(step: str, tells: tuple = (), **words) -> ExternalNode:
    return ExternalNode(spec_of(**words), tick_of(step, has_none=words["none"] is not None,
                                                  carries=words["answer"][0] if words.get("answer") else None,
                                                  found=[one["key"] for one in words.get("found") or []], tells=tells))


HOMEPAGE = node_of(
    "homepage", category=categories.WEBSITE, name="competitor_scrape_homepage", title="Scrape homepage", icon="crawl", done="Homepage saved", none=None,
    about="Saves the text of each competitor's home page.",
    help="Connect Create competitor and Saved competitors. A website that was scraped before is read from the saved "
         "pages, not visited again.")
HOMEPAGE_CONTACTS = node_of(
    "homepage_contacts", category=categories.CONTACTS, name="competitor_homepage_contacts", answer=("contacts", "Contacts"),
    title="Contacts on the homepage", icon="phone",
    done="Has contacts", none="None found",
    about="Emails, phones, logos and what the website is built on, from the home page. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\".")
HOMEPAGE_METADATA = node_of(
    "homepage_metadata", category=categories.WEBSITE, name="competitor_homepage_metadata", answer=("metadata", "Metadata"),
    title="Metadata of the homepage", icon="search",
    done="Has metadata", none="None found",
    about="What the home page tells search engines: title, description, headings, languages, structured data. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\". For SEO and research.")
SOCIALS = node_of(
    "socials", category=categories.CONTACTS, name="competitor_socials", answer=("socials", "Social profiles"),
    title="Social profiles on the homepage", icon="link",
    done="Has profiles", none="None found",
    about="The Facebook, Instagram, LinkedIn, YouTube, TikTok and X accounts each website links to. No AI.",
    help="Connect Scrape homepage → \"Homepage saved\". Share buttons and single posts are left out.")
SITE_SOCIALS = node_of(
    "site_socials", category=categories.CONTACTS, name="competitor_website_socials", answer=("socials", "Social profiles"),
    title="Social profiles on the whole website", icon="link",
    done="Has profiles", none="None found",
    about="Every account the whole website links to: its own, and those of its people, writers and customers. No AI.",
    help="Connect Scrape whole website → \"Website saved\".")
HOMEPAGE_SCORE = node_of(
    "homepage_score", category=categories.SCORES, name="competitor_homepage_score", title="Competitor homepage score", icon="score", done="Scored",
    none=None, about="Is it a competitor? Judged from its own home page. Costs AI.",
    help="Uses the client's competitor homepage schema. Example: a car rental software 0.90, a rental company 0.05. "
         "Mark competitors decides what the score means.")
SITE = node_of(
    "site", category=categories.WEBSITE, name="competitor_scrape_website", title="Scrape whole website", icon="crawl", done="Website saved", none=None,
    about="Saves every page of each competitor's website, in one language.",
    help="Connect Mark competitors → \"Qualified\". At most 100 pages a website. A website that was scraped before is read "
         "from the saved pages.")
SITE_CONTACTS = node_of(
    "site_contacts", category=categories.CONTACTS, name="competitor_website_contacts", answer=("contacts", "Contacts"),
    title="Contacts on the whole website", icon="phone",
    done="Has contacts", none="None found",
    about="Emails, phones, logos and what the website is built on, from every saved page. No AI.",
    help="Connect Scrape whole website → \"Website saved\". Replaces what the home page alone gave.")
SITE_METADATA = node_of(
    "site_metadata", category=categories.WEBSITE, name="competitor_website_metadata", answer=("metadata", "Metadata"),
    title="Metadata of the whole website", icon="search",
    done="Has metadata", none="None found",
    about="What every page tells search engines: titles, descriptions, headings, languages, structured data. No AI.",
    help="Connect Scrape whole website → \"Website saved\". Shows which searches each page is written for, and the questions "
         "its FAQ answers. Replaces what the home page alone gave.")
ROBOTS = node_of(
    "robots", category=categories.WEBSITE, name="competitor_robots", title="robots.txt", icon="article",
    done="Has robots.txt", none="No robots.txt", tells=("robots_url", "robots_file"),
    about="Fetches and keeps each website's robots.txt: what it asks crawlers to leave alone. No AI, no page is crawled.",
    help="Connect Saved competitors or Mark competitors → \"Qualified\". The file is kept as it was. With Sitemaps on the same "
         "canvas the website is visited once for both.")
SITEMAPS = node_of(
    "sitemaps", category=categories.WEBSITE, name="competitor_sitemaps", title="Sitemaps", icon="list",
    done="Has a sitemap", none="No sitemap", tells=("count", "sitemaps", "languages", "not_read", "cut_short"),
    found=[{"key": "sitemaps", "label": "Sitemaps found", "carries": "sitemap",
            "help": "One per sitemap file, with its address, its kind (pages, or an index of other sitemaps) and how many "
                    "links it has."}],
    about="Finds each website's sitemaps, the ones inside a sitemap too, and every link in them. No AI, no page is crawled.",
    help="Connect Saved competitors, Mark competitors → \"Qualified\", or Scrape whole website → \"Website saved\". At most 50 "
         "sitemaps and 20,000 links a website; each file is kept as it was. A website that refused is at \"Failed\", not at "
         "\"No sitemap\".")
SITEMAP_LINKS = node_of(
    "sitemap_links", category=categories.WEBSITE, name="competitor_sitemap_links", title="Sitemap links", icon="link",
    done="Compared", none=None, tells=("count", "crawled", "not_crawled"),
    found=[{"key": "crawled", "label": "Links crawled", "carries": "link",
            "help": "Links of the sitemaps whose page is saved."},
           {"key": "not_crawled", "label": "Links not crawled yet", "carries": "link",
            "help": "Links of the sitemaps whose page is not saved. Each says its language, when the website gives it."}],
    about="Which links of each website's sitemaps were crawled, and which not yet. No AI, nothing is crawled.",
    help="Connect Sitemaps → \"Has a sitemap\". Also for websites crawled before their sitemap was read. Compared again when "
         "the website is crawled again or its sitemaps are read again.")
FEATURES = node_of(
    "features", category=categories.FEATURES, name="competitor_features", answer=("features", "Features"),
    title="Extract features", icon="list", done="Has features", none="None named",
    about="Everything each product does, read from all its pages. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". Each feature keeps the page it was read from.")
PRICING = node_of(
    "pricing", category=categories.PRICING, name="competitor_pricing", answer=("pricing", "Prices"),
    title="Extract pricing", icon="price", done="Has pricing", none="No price published",
    about="Every plan and price each competitor publishes, and how it charges. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". A price that is not written on the page is never kept.")
PRICE_PAGES = node_of(
    "price_pages", category=categories.PRICING, name="competitor_price_pages", title="Find price pages", icon="search", done="Has price pages",
    none="Never mentions a price",
    about="Which pages of each website say what the company charges for its product. Costs a little AI, a question a page.",
    help="Connect Scrape whole website → \"Website saved\". A page called pricing with money on it is always kept. A website "
         "with money on it but no clear price page goes on too: nothing is given up on here.")
PRICE_DRAFT = node_of(
    "price_draft", category=categories.PRICING, name="competitor_price_draft", title="Draft prices", icon="price", done="Drafted", none=None,
    about="A small, cheap model writes down every plan and price from the price pages. Costs a little AI.",
    help="Connect Find price pages → \"Has price pages\". A draft: Check prices decides whether it can be trusted.")
PRICE_CHECK = node_of(
    "price_check", category=categories.PRICING, name="competitor_price_check", answer=("pricing", "Prices"), title="Check prices", icon="score",
    done="Proven", none="No price published", doubt="Needs a stronger reader",
    about="Is each drafted price on the page, for that plan, period and size? Costs a little AI, a question a price.",
    help="Connect Draft prices → \"Drafted\". Every number is looked up on the page first, without AI. What is proven is saved; "
         "connect \"Needs a stronger reader\" to Prove prices.")
PRICE_PROOF = node_of(
    "price_proof", category=categories.PRICING, name="competitor_price_proof", answer=("pricing", "Prices"), title="Prove prices", icon="price",
    done="Has prices", none="No price published",
    about="The strongest model reads the price pages again, only where the check was not sure. Costs more AI, at half price.",
    help="Connect Check prices → \"Needs a stronger reader\". Half price means OpenAI takes its time: up to a day, usually less.")
FEATURES_DRAFT = node_of(
    "features_draft", category=categories.FEATURES, name="competitor_features_draft", title="Draft features", icon="list", done="Drafted",
    none="None named",
    about="Lists what each product does, page by page; slogans are left out. Costs AI, at half price.",
    help="Connect Scrape whole website → \"Website saved\". The same feature can still be there under two names: Join features "
         "puts them together. Half price means OpenAI takes its time: up to a day, usually less.")
FEATURES_JOIN = node_of(
    "features_join", category=categories.FEATURES, name="competitor_features_join", answer=("features", "Features"), title="Join features", icon="list",
    done="Has features", none="None named",
    about="Puts together what is the same feature under different names. Costs AI, at half price.",
    help="Connect Draft features → \"Drafted\". Each feature keeps the page it was read from. Half price means OpenAI takes its "
         "time: up to a day, usually less.")
CONTENT = node_of(
    "content", category=categories.WEBSITE, name="competitor_content", answer=("content", "Blog and content"),
    title="Extract blog and content", icon="article", done="Has content",
    none="No blog or guides", about="What each competitor writes about: every article, by topic. Costs AI.",
    help="Connect Scrape whole website → \"Website saved\". Each article gets its topic, who it is for and the search it is "
         "written to win.")

NODES = [HOMEPAGE, HOMEPAGE_CONTACTS, HOMEPAGE_METADATA, HOMEPAGE_SCORE, SITE, SITE_CONTACTS, SITE_METADATA, SOCIALS, SITE_SOCIALS,
         ROBOTS, SITEMAPS, SITEMAP_LINKS, FEATURES, PRICING, CONTENT, PRICE_PAGES, PRICE_DRAFT, PRICE_CHECK, PRICE_PROOF, FEATURES_DRAFT, FEATURES_JOIN]
