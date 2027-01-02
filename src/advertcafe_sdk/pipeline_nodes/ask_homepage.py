"""Ask about the homepage (SDK) (external): asks a group of questions about each lead's saved homepage (does it rent
vehicles? is renting its main business? which main business? part of a chain? how many locations? booking online?),
and shows the answers: each answer is an output of its own, grouped by question ("Main business: travel agency").
Connect Crawled already? → "Homepage, checked good" and "Whole website, checked good". It costs money (an AI call per
lead and question), so it asks first: off until someone switches it on.

    SPEC              input "leads", outputs "answered", "failed" and, from core, one per answer of each question
                      ("outputs_from": "homepage_questions.answers"); setting questions (the group)
    tick(sdk, node)   one run. Example: {"answered": 48, "failed": 2, "again_in": 60}

advert.cafe does the work (sdk.nodes.ask_homepage_questions): the same questions and job as core's Ask about the
homepage, so a lead answered by either node is never asked again.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

#: Seconds until it looks again: answers land within minutes, and the leads move at the run after
EVERY_MINUTE = 60

SPEC = {
    "key": "ext:ask_homepage",
    "title": "Ask about the homepage (SDK)",
    "scope": LEADS,
    "category": categories.WEBSITE,
    "about": "What is this business? Asks its homepage separate questions and shows each answer.",
    "help": "Connect Crawled already? → \"Homepage, checked good\" (and \"Whole website, checked good\"). Choose a group "
            "of questions, such as \"Does it rent vehicles?\", \"What is its main business?\" and \"How many "
            "locations?\". Switched on, each lead's saved homepage is asked every question it has no answer to: one AI "
            "call per question.\n\nEvery answer is an output: \"Main business: travel agency\" holds the travel agencies, "
            "so you can connect them on. A lead answered by Ask about the homepage is not paid for again.",
    "icon": "score",
    "asks_first": True,
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    # The leads dialog: a Details button with crawlfast's record of the website and its saved homepage (core)
    "lead_details_from": "crawlfast.website",
    "outputs": [
        {"key": "answered", "label": "Answered", "carries": "lead",
         "help": "Every question of the group has an answer for this homepage. The answers are the outputs below."},
        {"key": "failed", "label": "Failed to answer", "carries": "lead",
         "help": "The model gave no usable answer to one of the questions. It is not asked again."},
    ],
    # One output per possible answer of each chosen question, grouped by question (core)
    "outputs_from": "homepage_questions.answers",
    "settings": [
        {"key": "questions", "label": "Questions", "options_from": "homepage_questions.groups"},
    ],
}


def tick(sdk, node: dict) -> dict:
    done = sdk.nodes.ask_homepage_questions(node["id"])
    done["again_in"] = EVERY_MINUTE
    return done


NODE = ExternalNode(SPEC, tick)
