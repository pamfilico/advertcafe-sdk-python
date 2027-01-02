"""Extract emails / phones / logos / CMS / social profiles (SDK) (external): each lead that comes in has its saved pages read by crawlfast,
and what is found is put on the lead (its emails, its phone numbers, its logo, its platform, its social accounts). No outputs: each lead is
recorded, and the card counts them (done, on the way, failed, waiting). No AI, no money: it only reads.

    EMAILS, PHONES, LOGOS, CMS, SOCIALS   the five nodes
    node_of_what(what)      one of them. Example: node_of_what("emails").spec["key"] == "ext:extract_emails"

    a lead that comes in                                   the card
    -----------------------------------------------------  ----------
    found before, or its saved pages read                  done
    handed to the crawl service, being read                on the way
    no page saved, or the saved pages cannot be read       failed
    being scraped now                                      waiting

The node only calls advert.cafe (sdk.nodes.extract_from_leads). advert.cafe finds each lead's website in crawlfast and
hands the reading to the crawl service in one batch; the answers come back to advert.cafe by webhook. So a run is quick,
and the card moves as the answers come back.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Seconds until it looks again: soon while leads wait, else once a minute
SOON = 20
EVERY_MINUTE = 60

#: what -> (title word, about, help: which line to connect)
WHATS = {
    "emails": ("emails", "Adds the email addresses on the saved pages to each lead.",
               "Connect Crawled already? → \"Whole website, checked good\": the more pages are saved, the more "
               "addresses are found. Only the business's own addresses are added; one of its web designer, for "
               "example, is noted but not added."),
    "phones": ("phones", "Adds the phone numbers on the saved pages to each lead.",
               "Connect Crawled already? → \"Whole website, checked good\". With only the homepage saved, only the "
               "homepage is read."),
    "logos": ("logos", "Looks for the logo on each lead's saved homepage and adds it.",
              "Connect Crawled already? → \"Homepage, checked good\" (or \"Whole website, checked good\"). A logo "
              "found once is not looked for again."),
    "cms": ("CMS", "What each lead's website is built on, such as WordPress, from its saved pages.",
            "Connect Homepage score → \"Above threshold\" (or Crawled already?). The lead keeps what was found: "
            "\"wordpress\", or \"none\" when no platform is recognised. A lead checked once is not checked again."),
    "socials": ("social profiles", "Adds the Facebook, Instagram, LinkedIn, YouTube, TikTok and X accounts each website links to.",
                "Connect Crawled already? → \"Homepage, checked good\" or \"Whole website, checked good\". Share buttons and "
                "single posts are left out. Read again only after a new crawl."),
}


def node_of_what(what: str) -> ExternalNode:
    word, about, help_text = WHATS[what]
    spec = {
        "key": f"ext:extract_{what}",
        "title": f"Extract {word} (SDK)",
        "scope": LEADS,
        "category": categories.WEBSITE if what in ("logos", "cms") else categories.CONTACTS,
        "about": about,
        "help": help_text + "\n\nNothing comes out of it: each lead read is counted as done (also when nothing was "
                            "found), or failed when its pages cannot be read. The lead keeps what was found.",
        "icon": {"emails": "email", "phones": "phone", "logos": "logo", "cms": "platform", "socials": "link"}[what],
        "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
        "outputs": [],
        # The leads dialog: a Details button with crawlfast's record of the website and its saved homepage (core)
        "lead_details_from": "crawlfast.website",
    }

    def tick(sdk, node: dict) -> dict:
        done = sdk.nodes.extract_from_leads(node["id"], what)
        # soon while answers are coming back (the card recounts at each run) or a full run left more waiting
        done["again_in"] = SOON if done.get("on_the_way") or done.get("sent", 0) >= 1000 else EVERY_MINUTE
        return done

    return ExternalNode(spec, tick)


EMAILS = node_of_what("emails")
PHONES = node_of_what("phones")
LOGOS = node_of_what("logos")
CMS = node_of_what("cms")
SOCIALS = node_of_what("socials")
