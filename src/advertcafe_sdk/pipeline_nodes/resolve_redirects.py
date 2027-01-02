"""Resolve Google redirects (external): the real site behind each Google redirect that comes in, put in its raw result.
Input: items (Clean links' "Google redirect"). No output: the real link goes into the raw result in advert.cafe and
into the item it was made from (by item key), so Clean links takes that item again and moves it out of "Google
redirect" to where its link belongs. Plain HTTP both ways; core knows nothing about
the crawl service, the crawl service nothing about core.

    tick(sdk, crawl, node)   one run. Example: {"sent": 950, "replaced": 30, "failed": 2, "again_in": 60}
    node(crawl)              its ExternalNode (crawl: CrawlService(url, key), from the worker's env)

    a run
    -------------------------------------------------------------------------------------------------------------------
    1  answers: for each batch its "sent" items wait on, the crawl service's done / failed works ->
         done    core puts the real link in the raw result (sdk.serper.<table>.replace_links); item "done"
         failed  core keeps why on the raw result; item "failed" with the reason
       a batch that is finished and never named an item: its record is forgotten, so the item comes in again (2)
    2  new items (at most 1,000): each item's raw result, "result_id" in its data, or else the result of its search
       term that is the same place (cid) or has the same link (sdk.serper.<table>.found). Never by page and position:
       a rank changes between searches, and two items then named one result (2026-12-29: 368 items never answered)
         no raw result (a place read from a lead before results were saved)  item "failed": "no_raw_result"
         several items of one raw result  one work that names them all ("item_keys"): each gets the answer
         else one batch to google_redirect_resolver, key "<table>:<result_id>" (a redirect is never visited twice)
           accepted                      item "sent", its note the batch id
           sent before and done/failed   answered now, as in 1
           sent before, still running    not recorded: comes in again on a later run

Google refusing (rate limit, captcha) is never a failure: the crawl service puts the work back and pauses for
30 minutes; the item stays "sent", and the node sends nothing new while 1,000 are on the way.

Each item is recorded in advert.cafe (sdk.nodes.record_items), so the card counts only what really waits. The crawl
service keeps every work (key, input, result, state, times). No webhook: the node asks. Asks first: it makes Google
traffic from the machine the crawl service runs on (60 a minute).
"""

from __future__ import annotations

import json

import requests

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMMON

PROVIDER = "google_redirect_resolver"
KIND = "resolve"
#: Items one run takes (core gives at most 1,000)
PER_RUN = 1000
#: Items on the way at most: more wait at the input (Google may have paused the crawl service for 30 minutes)
MOST_OUT = 1000
#: Seconds until it looks again while anything is on the way
SOON = 60
#: The crawl service's words for a work that has its answer
FINISHED = ("done", "failed")
#: source in the item (Clean links) -> the raw table's path
TABLES = {"search": "lead-search", "places": "lead-places"}

SPEC = {
    "key": "ext:resolve_redirects",
    "title": "Resolve Google redirects (SDK)",
    "scope": COMMON,
    "category": categories.RESULTS,
    "about": "Finds the real site behind each Google redirect and puts it in the search result. Runs outside core.",
    "help": "Connect Clean links' \"Google redirect\". Each address such as google.com/goto?url=… is opened once; "
            "the site it leads to replaces it in the saved result.",
    "icon": "website",
    "asks_first": True,
    "inputs": [{"key": "redirects", "label": "Google redirects", "accepts": "item"}],
    "outputs": [],
}


class CrawlService:
    """The calls this node makes to the crawl service (the crawl service's API docs), with an environment key."""

    def __init__(self, url: str, key: str):
        self.url, self.headers = url.rstrip("/"), {"Authorization": f"Bearer {key}"}

    def send(self, user_id: str, items: list[dict]) -> dict:
        """Post one batch (no callback: the node asks) -> {"batch_id": … or None, "refused": [{"key", "reason":
        "already_submitted", "work_id", "state"}]}."""
        response = requests.post(f"{self.url}/batches", headers=self.headers, timeout=60,
                                 json={"user_id": user_id, "provider": PROVIDER, "kind": KIND, "items": items})
        if response.status_code == 409:                       # every item was sent before
            return {"batch_id": None, "refused": response.json()["detail"]["refused"]}
        response.raise_for_status()
        body = response.json()
        return {"batch_id": body["batch_id"], "refused": body.get("refused") or []}

    def works(self, batch_id: str) -> list[dict]:
        """Every work of the batch (key, metadata, state, result, reason)."""
        works, after = [], None
        while True:
            params = {"batch_id": batch_id, "limit": 1000}
            if after:
                params["after"] = after
            response = requests.get(f"{self.url}/works", headers=self.headers, params=params, timeout=60)
            response.raise_for_status()
            page = response.json()
            works += page["works"]
            after = page.get("next_after")
            if not after:
                return works

    def work(self, work_id: str) -> dict:
        response = requests.get(f"{self.url}/works/{work_id}", headers=self.headers, timeout=60)
        response.raise_for_status()
        return response.json()


def answer_of(work: dict) -> dict:
    """A finished work as core's answer for its raw result."""
    result_id = work["key"].split(":", 1)[1]
    resolved = (work.get("result") or {}).get("resolved") if work.get("state") == "done" else None
    if resolved:
        return {"result_id": result_id, "link": resolved}
    return {"result_id": result_id, "failed": work.get("reason") or "no_target"}


def chunks_naming_a_result_once(pairs: list[tuple[str, dict]]) -> list[list[tuple[str, dict]]]:
    """At most PER_RUN pairs each, a raw result once in each: core keeps one answer per result and call, so two items
    of one result go in two calls."""
    rounds, times_seen = [], {}
    for item_key, answer in pairs:
        turn = times_seen.get(answer["result_id"], 0)
        times_seen[answer["result_id"]] = turn + 1
        if turn == len(rounds):
            rounds.append([])
        rounds[turn].append((item_key, answer))
    return [one[start:start + PER_RUN] for one in rounds for start in range(0, len(one), PER_RUN)]


def settle(sdk, node_id: str, finished: list[tuple[str, dict]]) -> dict:
    """``finished``: (item key, its finished work). The answers into core, then each item recorded done / failed."""
    counts = {"replaced": 0, "failed": 0}
    by_table: dict[str, list] = {}
    for item_key, work in finished:
        # item_key: core gives the real link to that item too, so Clean links sorts it again
        by_table.setdefault(work["key"].split(":", 1)[0], []).append((item_key, {**answer_of(work), "item_key": item_key}))
    for path, pairs in by_table.items():
        table = sdk.serper.lead_search if path == "lead-search" else sdk.serper.lead_places
        for chunk in chunks_naming_a_result_once(pairs):
            answer = table.replace_links([one for _, one in chunk])
            counts["replaced"] += answer["replaced"]
            counts["failed"] += answer["failed"]
            done = [key for key, one in chunk if "link" in one]
            if done:
                sdk.nodes.record_items(node_id, done, "done")
            for reason in {one["failed"] for _, one in chunk if "failed" in one}:
                sdk.nodes.record_items(node_id, [key for key, one in chunk if one.get("failed") == reason],
                                       "failed", reason)
    return counts


def items_named_by(work: dict) -> list[str]:
    metadata = work.get("metadata") or {}
    return metadata.get("item_keys") or [metadata.get("item_key")]


def collect(sdk, crawl: CrawlService, node_id: str) -> dict:
    """Step 1: the answers for the items sent before; the items a finished batch never named come in again."""
    sent = sdk.nodes.recorded_items(node_id, "sent")["items"]
    waiting: dict[str, set] = {}
    for one in sent:
        if one["reason"]:
            waiting.setdefault(one["reason"], set()).add(one["key"])
    finished, batches_with_lost_items, lost = [], [], 0
    for batch_id, item_keys in waiting.items():
        works = crawl.works(batch_id)
        named = {key for work in works for key in items_named_by(work)}
        finished += [(key, work) for work in works if work["state"] in FINISHED
                     for key in items_named_by(work) if key in item_keys]
        if works and all(work["state"] in FINISHED for work in works) and item_keys - named:
            batches_with_lost_items.append(batch_id)
            lost += len(item_keys - named)
    report = settle(sdk, node_id, finished)
    for batch_id in batches_with_lost_items:   # its answered items are recorded by now: only the lost are still "sent"
        sdk.nodes.forget_items(node_id, "sent", batch_id)
    return {**report, "sent_again": lost, "still_sent": len(sent) - len(finished) - lost}


def path_of(data: dict) -> str:
    return TABLES.get(data.get("source") or ("search" if data.get("link") and not data.get("cid") else "places"))


def result_ids(sdk, items: list[dict]) -> dict:
    """item key -> its raw result's id: from the item, or the result of its search term that is the same place / link."""
    ids, lookup = {}, {}
    for item in items:
        data = item["data"] or {}
        if data.get("result_id"):
            ids[item["key"]] = data["result_id"]
        elif data.get("search_term_id"):
            lookup.setdefault(path_of(data), []).append(item)
    for path, waiting in lookup.items():
        table = sdk.serper.lead_search if path == "lead-search" else sdk.serper.lead_places
        terms = list(dict.fromkeys(item["data"]["search_term_id"] for item in waiting))
        saved = {}
        for start in range(0, len(terms), 1000):
            saved.update(table.found(terms[start:start + 1000]))
        for item in waiting:
            result = same_result(item["data"], saved.get(item["data"]["search_term_id"]) or [])
            if result:
                ids[item["key"]] = result["result_id"]
    return ids


def same_result(data: dict, results: list[dict]) -> dict | None:
    """The saved result that is this item: the same place (cid), else, for an item without one, the same link."""
    if data.get("cid"):
        return next((one for one in results if str(one.get("cid") or "") == str(data["cid"])), None)
    links = {data.get("link"), data.get("website")} - {None, ""}
    return next((one for one in results if {one.get("link"), one.get("website")} & links), None)


def tick(sdk, crawl: CrawlService, node: dict) -> dict:
    report = collect(sdk, crawl, node["id"])
    if report["still_sent"] >= MOST_OUT:
        # the crawl service is behind (or Google paused it): send nothing more until it catches up
        return {**report, "sent": 0, "no_raw_result": 0, "again_in": SOON}
    items = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    ids = result_ids(sdk, items)
    no_raw, to_send = [], {}
    for item in items:
        data = item["data"] or {}
        path, result_id = path_of(data), ids.get(item["key"])
        if not result_id:
            no_raw.append(item["key"])
            continue
        work = to_send.setdefault(f"{path}:{result_id}", {
            "key": f"{path}:{result_id}", "input": {"url": data.get("link")},
            "metadata": {"client_id": sdk.client_id, "table": path, "result_id": result_id, "item_key": item["key"],
                         "item_keys": [], "node_id": node["id"]}})
        work["metadata"]["item_keys"].append(item["key"])
    if no_raw:
        sdk.nodes.record_items(node["id"], no_raw, "failed", "no_raw_result")
    report["no_raw_result"], report["sent"] = len(no_raw), 0
    if to_send:
        receipt = crawl.send(sdk.client_id, list(to_send.values()))
        refused = {one["key"]: one for one in receipt["refused"]}
        accepted = [key for one in to_send.values() if one["key"] not in refused for key in one["metadata"]["item_keys"]]
        if accepted:
            sdk.nodes.record_items(node["id"], accepted, "sent", receipt["batch_id"])
        report["sent"] = len(accepted)
        finished = []
        for one in to_send.values():
            known = refused.get(one["key"])
            if known and known.get("reason") == "already_submitted" and known.get("state") in FINISHED:
                work = crawl.work(known["work_id"])
                finished += [(key, work) for key in one["metadata"]["item_keys"]]
        answered = settle(sdk, node["id"], finished)
        report["replaced"] += answered["replaced"]
        report["failed"] += answered["failed"]
    busy = report["sent"] or report["still_sent"] or len(items) == PER_RUN
    return {**report, **({"again_in": SOON} if busy else {})}


def node(crawl: CrawlService) -> ExternalNode:
    return ExternalNode(SPEC, lambda sdk, placed: tick(sdk, crawl, placed))
