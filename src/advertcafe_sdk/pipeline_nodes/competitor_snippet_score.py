"""Competitor snippet score (external): from Google's title and description, is this result a competitor? Scores search
results with the client's competitor schema. Competitor pipelines only. Costs AI: off until switched on.

    SPEC              input "items", outputs "scored" and "failed_to_score", setting "Schema" (competitor schemas)
    tick(sdk, node)   one run. Example: {"scored": 38, "failed_to_score": 0, "failed": 0, "by_rule": 7, "sent": 38,
                      "on_the_way": 0, "again_in": 30}

    each run                                                   the card
    ---------------------------------------------------------  -------------------------------------------------
    answers collected: each item at "Scored", carrying         done grows
    "snippet_score" (probability, tier, kind, reasoning)
    a listing site, social page or the client's own site       "Scored" at once, no AI (the schema's address rules)
    up to 1,000 of what waits sent                             on the way
    the client has no competitor schema                        nothing sent; the run says why

It scores what comes in and decides nothing with the score. It knows no other node.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

SIGNAL = "competitor_snippet"
#: Items sent per run, and seconds until it looks again while answers are on the way or items wait
PER_RUN = 1000
SOON = 30
OUTPUTS = {"scored": "scored", "failed_to_score": "failed_to_score"}

SPEC = {
    "key": "ext:competitor_snippet_score",
    "title": "Competitor snippet score (SDK)",
    "scope": COMPETITORS,
    "category": categories.SCORES,
    "about": "Is this Google result a competitor? Judged from its title and description. Costs AI.",
    "help": "Connect a competitor search group's results. Each result is scored once with the chosen competitor schema; "
            "the score goes on with it. Example: a rental software vendor's own site 0.92, a \"best 10\" list 0.05.",
    "icon": "score",
    "asks_first": True,
    "inputs": [{"key": "items", "label": "Results", "accepts": "item", "holds_only_what_comes_in": True,
                "counts_what_it_recorded": True}],
    "outputs": [
        {"key": "scored", "label": "Scored", "carries": "item",
         "help": "Scored, whatever the score: the result carries its \"snippet_score\"."},
        {"key": "failed_to_score", "label": "Failed to score", "carries": "item",
         "help": "The model answered without a score, so it is not asked again by itself."},
    ],
    "settings": [{"key": "schema", "label": "Schema", "options_from": f"signals.{SIGNAL}.prompts", "default": "latest"}],
}


def tick(sdk, node: dict) -> dict:
    report = sdk.nodes.snippet_scores(node["id"], OUTPUTS, PER_RUN, signal=SIGNAL)
    if report.get("switched_off") or report.get("not_sent"):
        return report
    if any(report.get(name) for name in ("on_the_way", "sent", "by_rule", "nothing_to_read")):
        report["again_in"] = SOON
    return report


NODE = ExternalNode(SPEC, tick)
