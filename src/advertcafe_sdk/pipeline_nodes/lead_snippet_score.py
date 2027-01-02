"""Lead snippet score (SDK) (external): does Google's title and description look like a business you want? Leads in, each
scored once with the client's lead schema. Costs AI: off until switched on. (Raw results: snippet_score.py.)

    SPEC              input "leads", outputs "scored", "failed", "other_schema"; settings schema, rescore
    tick(sdk, node)   one run. Example: {"scored": 738, "failed": 2, "other_schema": 0, "sent": 563, "on_the_way": 0,
                      "again_in": 30}

    a lead that comes in                       switched on                    switched off
    -----------------------------------------  -----------------------------  ----------------------
    scored with the chosen schema              "Scored"                       "Scored"
    the model would not score it               "Failed to score"              the same
    scored with another schema                 "Scored with another schema"   the same
                                               (Rescore on: scored again)
    no score                                   waits, sent (up to 1,000 a run) waits
    OpenAI has no credits left                 the node goes off, says why    -

A lead with a score, or on its way from any node, is not paid for again. No threshold: Score threshold sorts by it.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.rules import any_of, rule, score
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import LEADS

SIGNAL = "lead_snippet"
#: Seconds until it looks again while answers are on the way or more wait
SOON = 30

SPEC = {
    "key": "ext:lead_snippet_score",
    "title": "Lead snippet score (SDK)",
    "scope": LEADS,
    "category": categories.SCORES,
    "about": "Does Google's title and description look like a business you want? Costs AI.",
    "help": "Connect leads, for example from Create lead. Each lead is scored once with the chosen schema. A lead that "
            "already has a score is not paid for again. Connect Score threshold to sort them by it.",
    "icon": "score",
    "asks_first": True,
    "sorts_when_off": True,  # off it sends nothing, but the scores already there still show
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [
        {"key": "scored", "label": "Scored", "carries": "lead",
         "help": "Scored with the chosen schema, whatever the score. Connect Score threshold to sort them by it."},
        {"key": "failed", "label": "Failed to score", "carries": "lead",
         "help": "The model answered without a score, so it is not asked again by itself."},
        {"key": "other_schema", "label": "Scored with another schema", "carries": "lead",
         "help": "Scored with an older schema. Switch Rescore on to score them again with the chosen one."},
    ],
    "settings": [
        {"key": "schema", "label": "Schema", "options_from": f"signals.{SIGNAL}.prompts", "default": "latest"},
        {"key": "rescore", "label": "Rescore", "kind": "switch", "default": "off",
         "options": [{"value": "off", "label": "Off"},
                     {"value": "on", "label": "On: score the others again with this schema"}]},
    ],
}


def rules_for(schema: str) -> list[dict]:
    by_chosen, by_any = score(f"{SIGNAL}:{schema}", current=True), score(f"{SIGNAL}:any")
    return [rule("scored", when=by_chosen.scored()),
            rule("failed", when=by_chosen.failed()),
            rule("other_schema", when=any_of(by_any.scored(), by_any.failed()))]


def tick(sdk, node: dict) -> dict:
    settings = node.get("settings") or {}
    schema = settings.get("schema") or "latest"
    scoring = {}
    if node.get("enabled"):
        scoring = sdk.nodes.score_leads_coming_in(node["id"], SIGNAL, schema, rescore=settings.get("rescore") == "on")
    # No "otherwise": a lead without a score is at no output, it waits
    report = dict(sdk.nodes.sort(node["id"], rules_for(schema))["counts"])
    sent = scoring.get("sent") or {}
    report.update({"sent": sent.get("sent", 0), "by_rule": sent.get("by_rule", 0),
                   "on_the_way": scoring.get("on_the_way", 0)})
    for why in ("switched_off", "not_sent"):
        if scoring.get(why):
            report[why] = scoring[why]
            return report
    if sent.get("not_sent"):
        report["not_sent"] = sent["not_sent"]
        return report
    if report["sent"] or report["by_rule"] or report["on_the_way"] or scoring.get("to_collect"):
        report["again_in"] = SOON
    return report


NODE = ExternalNode(SPEC, tick)
