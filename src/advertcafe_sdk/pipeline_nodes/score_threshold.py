"""Score threshold (SDK) (external): sorts by a score that is already there, above or below the threshold. Only sorts: it
scores nothing and spends nothing. Two nodes, because an input takes one kind of thing:

    LEADS     ext:score_threshold         leads, by their snippet or homepage score; setting "score" says which
    RESULTS   ext:result_score_threshold  raw results, by the score a snippet score node put on them

    comes in with                threshold 50%    threshold 95%
    ---------------------------  ---------------  ---------------
    0.92                         "above"          "below"
    0.05                         "below"          "below"
    the model would not score    "failed" (leads) the same
    no score                     "none"           the same

A new threshold sorts again at the next run. New scores arrive through the node before it, which wakes this one.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.rules import data, rule, score
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON, LEADS as LEADS_ONLY

DEFAULT_SCORE = "lead_snippet:latest"
#: Where a snippet score node leaves the score on a raw result
RESULT_SCORE = "snippet_score.probability"
THRESHOLD = {"key": "threshold", "label": "Threshold", "default": "50",
             "options": [{"value": str(percent), "label": f"{percent}%"} for percent in range(5, 100, 5)]}

LEADS_SPEC = {
    "key": "ext:score_threshold",
    "title": "Score threshold (SDK)",
    "scope": LEADS_ONLY,
    "category": categories.SCORES,
    "about": "Sorts leads by the score they have: above or below the threshold.",
    "help": "Connect a score node's \"Scored\". Choose the score and the threshold; changing them only sorts again, "
            "nothing is scored or paid for.",
    "icon": "score",
    "sorts_when_off": True,  # it only sorts: on or off the same
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": [
        {"key": "above", "label": "Above threshold", "carries": "lead", "help": "At or above the threshold."},
        {"key": "below", "label": "Below threshold", "carries": "lead", "help": "Below the threshold."},
        {"key": "failed", "label": "Failed to score", "carries": "lead", "help": "The chosen schema would not score it."},
        {"key": "none", "label": "No score", "carries": "lead", "help": "No score by the chosen schema yet."},
    ],
    "settings": [{"key": "score", "label": "Score", "options_from": "signals.lead_scores.prompts",
                  "default": DEFAULT_SCORE}, THRESHOLD],
    "chart": {"of": "lead_scores"},
}

RESULTS_SPEC = {
    "key": "ext:result_score_threshold",
    "title": "Result score threshold (SDK)",
    "scope": COMMON,
    "category": categories.SCORES,
    "about": "Sorts search results by their score: above or below the threshold.",
    "help": "Connect a snippet score node's \"Scored\". Changing the threshold only sorts again, nothing is scored or "
            "paid for.",
    "icon": "score",
    "sorts_when_off": True,  # it only sorts: on or off the same
    "inputs": [{"key": "items", "label": "Results", "accepts": "item", "holds_only_what_comes_in": True}],
    "outputs": [
        {"key": "above", "label": "Above threshold", "carries": "item", "help": "At or above the threshold."},
        {"key": "below", "label": "Below threshold", "carries": "item", "help": "Below the threshold."},
        {"key": "none", "label": "No score", "carries": "item", "help": "The result carries no score."},
    ],
    "settings": [THRESHOLD],
    "chart": {"of": "item_data", "field": RESULT_SCORE, "label": "Snippet"},
}


def threshold_of(node: dict) -> float:
    return int((node.get("settings") or {}).get("threshold") or 50) / 100


def sort_leads_by_score(sdk, node: dict) -> dict:
    chosen = score((node.get("settings") or {}).get("score") or DEFAULT_SCORE)
    threshold = threshold_of(node)
    rules = [rule("above", when=chosen.at_least(threshold)), rule("below", when=chosen.below(threshold)),
             rule("failed", when=chosen.failed())]
    return dict(sdk.nodes.sort(node["id"], rules, otherwise="none")["counts"])


def sort_results_by_score(sdk, node: dict) -> dict:
    number, threshold = data(RESULT_SCORE), threshold_of(node)
    rules = [rule("above", when=number.at_least(threshold)), rule("below", when=number.below(threshold))]
    return dict(sdk.nodes.sort(node["id"], rules, otherwise="none")["counts"])


LEADS = ExternalNode(LEADS_SPEC, sort_leads_by_score)
RESULTS = ExternalNode(RESULTS_SPEC, sort_results_by_score)
