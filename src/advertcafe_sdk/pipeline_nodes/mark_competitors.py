"""Mark competitors (external): the homepage score decides, unless a person did.

    homepage score            marked       (with "Qualified from" 0.70 and "Rejected below" 0.30)
    ------------------------  -----------
    0.70 or more              qualified
    0.30 to 0.69              candidate    a person decides on the Competitors page
    below 0.30                rejected
    any, a person marked it   as the person marked it

Mass balance: came in = waiting + qualified + candidate + rejected.

Every run reads each one's status again, so one a person marks on the page moves to that output within a minute.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

STATUSES = ("qualified", "candidate", "rejected")
NEW_PER_RUN = 500
EVERY_MINUTE = 60
#: "legacy": qualified by a person while competitors were still kept among the leads
DECIDED_BY_PEOPLE = ("person", "legacy")


def scores(*values: float) -> list[dict]:
    return [{"value": f"{value:.2f}", "label": f"{value:.2f}"} for value in values]


SPEC = {
    "key": "ext:mark_competitors",
    "title": "Mark competitors (SDK)",
    "scope": COMPETITORS,
    "category": categories.COMPETITORS,
    "about": "Qualified, candidate or rejected, from the homepage score.",
    "help": "Connect Competitor homepage score → \"Scored\". What a person marked on the Competitors page is never changed.",
    "icon": "filter",
    "asks_first": True,
    "inputs": [{"key": "competitors", "label": "Scored competitors", "accepts": "item",
                "counts_what_it_recorded": True, "holds_only_what_comes_in": True}],
    "outputs": [
        {"key": "qualified", "label": "Qualified", "carries": "item", "help": "They compete with you."},
        {"key": "candidate", "label": "Candidate", "carries": "item", "help": "In between: a person decides."},
        {"key": "rejected", "label": "Rejected", "carries": "item", "help": "Not a competitor."}],
    "settings": [
        {"key": "qualify_from", "label": "Qualified from", "options": scores(0.5, 0.6, 0.7, 0.8, 0.9), "default": "0.70"},
        {"key": "reject_below", "label": "Rejected below", "options": scores(0.1, 0.2, 0.3, 0.4, 0.5), "default": "0.30"}],
}


def status_for(score: float | None, qualify_from: float, reject_below: float) -> str:
    if score is None:
        return "candidate"
    return "qualified" if score >= qualify_from else "rejected" if score < reject_below else "candidate"


def tick(sdk, node: dict) -> dict:
    if not node["enabled"]:
        return {"not_marked": "switched off", "again_in": EVERY_MINUTE}
    settings = node["settings"] or {}
    qualify_from = float(settings.get("qualify_from") or 0.7)
    reject_below = float(settings.get("reject_below") or 0.3)
    now_at = {item["key"]: output for output in STATUSES for item in sdk.nodes.read_all(node["id"], output)}
    new = [item["key"] for item in sdk.nodes.coming_in(node["id"], limit=NEW_PER_RUN)]
    keys = list(dict.fromkeys([*new, *now_at]))
    counts = dict.fromkeys(STATUSES, 0)
    for start in range(0, len(keys), 500):
        found = sdk.competitors.scores(keys[start:start + 500])
        to_mark, to_place = {}, {}
        for key, one in found.items():
            status = one["status"]
            if one["status_set_by"] not in DECIDED_BY_PEOPLE:
                status = status_for(one["homepage_score"], qualify_from, reject_below)
                if status != one["status"]:
                    to_mark.setdefault(status, []).append(key)
            counts[status] += 1
            if now_at.get(key) != status or key in new:
                to_place.setdefault(status, []).append({"key": key, "data": one["data"]})
        for status, marked in to_mark.items():
            sdk.competitors.mark(marked, status)
        for status, items in to_place.items():
            sdk.nodes.add_items(node["id"], status, items, moves=True)
        sdk.nodes.record_items(node["id"], list(found), "done")
    return {**counts, "new": len(new), "again_in": EVERY_MINUTE}


NODE = ExternalNode(SPEC, tick)
