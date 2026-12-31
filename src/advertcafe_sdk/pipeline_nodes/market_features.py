"""The features of the client's market, one small node a stage (external, competitors canvas).

    raw features -> Collect features -> Make rows -> Place features -> Add missing rows -> Our features
                                                                                        -> Kano

    node               does one thing                                              table it fills in advert.cafe
    -----------------  ----------------------------------------------------------  -------------------------------------
    Collect features   brings each competitor's raw features in                    market_feature_line
    Make rows          decides the rows of the comparison table                    market_feature
    Place features     puts each raw feature in its row                            market_feature_line (its row)
    Add missing rows   adds rows for what fitted none; Place looks once more       market_feature
    Our features       says which rows our own product has                         market_feature_line (ours)
    Kano               must-be, performance, attractive or indifferent, per row    market_feature (kano)

The table is one for the whole market, so a run works on all of it: every QUALIFIED competitor, also one that did not
come in through this canvas. That is why a run goes on when nothing new came in; with nothing left it costs nothing.
advert.cafe does the work (its app/lib/market_features/advancing.py) and says where each competitor stands. Graphs and the
comparison are no node: they are worked out when read, so taking a competitor off changes them at once.
Mass balance: came in = on the way + at its outputs; what no line brings any more leaves.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS

NEW_PER_RUN = 300
WHILE_WORKING = 30
#: An earlier stage is not finished: look again
WHILE_WAITING = 60
EVERY_HOUR = 3600
DONE, NONE, SENT = "done", "none", "sent"


def spec_of(stage: str, title: str, icon: str, about: str, help_text: str, done: str,
            more_outputs: tuple = ()) -> dict:
    return {
        "key": f"ext:competitor_market_{stage}", "title": f"{title} (SDK)", "scope": COMPETITORS, "icon": icon,
        "asks_first": True, "about": about, "help": help_text,
        "inputs": [{"key": "competitors", "label": "Competitors", "accepts": "item",
                    "counts_what_it_recorded": True, "holds_only_what_comes_in": True}],
        "outputs": [{"key": DONE, "label": done, "carries": "item",
                     "help": f"{done}: nothing is left to do here for this competitor."}, *more_outputs],
        "settings": [],
    }


def tick_of(stage: str, outputs: tuple[str, ...]):
    """One run of the stage; then each competitor that came in, or was on the way, is put where it stands."""
    def tick(sdk, node: dict) -> dict:
        if not node["enabled"]:
            return {"not_run": "switched off", "again_in": EVERY_HOUR}
        coming = {item["key"]: item.get("data") or {} for item in sdk.nodes.coming_in(node["id"], limit=NEW_PER_RUN)}
        sent = [item["key"] for item in sdk.nodes.recorded_items(node["id"], SENT)["items"]]
        answer = sdk.competitors.advance_market_stage(stage, list(coming) + [key for key in sent if key not in coming])
        states = answer.pop("states")
        on_the_way = [key for key, state in states.items() if state == "waiting"]
        placed = {output: [] for output in outputs}
        for key, state in states.items():
            if state != "waiting":
                placed[state if state in outputs else DONE].append(key)
        for output, keys in placed.items():
            if keys:
                sdk.nodes.add_items(node["id"], output, [{"key": key, "data": coming.get(key) or {"competitor_id": key}}
                                                         for key in keys], moves=True)
                sdk.nodes.record_items(node["id"], keys, "done")
        newly_sent = [key for key in on_the_way if key in coming]
        if newly_sent:
            sdk.nodes.record_items(node["id"], newly_sent, SENT, answer.get("not_run"))
        again_in = WHILE_WAITING if answer.get("not_run") else WHILE_WORKING if (
            answer["left"] or len(coming) >= NEW_PER_RUN) else EVERY_HOUR
        return {**{output: len(keys) for output, keys in placed.items()}, "on_the_way": len(on_the_way), **answer,
                "again_in": again_in}
    return tick


NODES = [
    ExternalNode(spec_of(
        "collect", "Collect features", "source",
        "Brings each competitor's raw features in, to be put in one table.",
        "Connect Join features → \"Has features\". Example: Rentsyst's website names 74 features; each becomes one "
        "line, with what is needed to tell whether two lines mean the same. Only qualified competitors count.",
        "Collected",
        more_outputs=({"key": NONE, "label": "No features", "carries": "item",
                       "help": "Its website named no feature, or it is not a qualified competitor any more."},)),
        tick_of("collect", (DONE, NONE))),
    ExternalNode(spec_of(
        "rows", "Make rows", "combine",
        "Decides the rows of the comparison table: the things a buyer compares. Costs a little AI.",
        "Connect Collect features. Example: out of \"Take a deposit\", \"Security deposit handling\" and 60 more "
        "wordings comes one row, \"Security deposits\". Rows are made once; see and change them under Features → "
        "Normalized.", "Rows made"), tick_of("rows", (DONE,))),
    ExternalNode(spec_of(
        "place", "Place features", "merge",
        "Puts each competitor's raw features in their rows. Costs a little AI.",
        "Connect Make rows. Example: \"Calendar of all bookings\" goes in the row \"Booking calendar\". What fits no row, "
        "like \"Easy to use\", is left out and listed under Features → Normalized.",
        "All placed"), tick_of("place", (DONE,))),
    ExternalNode(spec_of(
        "missing", "Add missing rows", "combine",
        "Adds rows for what many say and fitted no row. Costs a little AI.",
        "Connect Place features. Example: 40 websites say \"Booking management\" and no row was about it: it becomes a row, "
        "and Place features looks at what was left out once more. What fits no row then stays out.",
        "Complete"), tick_of("missing", (DONE,))),
    ExternalNode(spec_of(
        "ours", "Our features", "unique",
        "Says which rows our own product has. Costs a little AI.",
        "Connect Add missing rows. Our features are the ones under Features → Ours; change one there and this runs "
        "again.", "Compared with ours"), tick_of("ours", (DONE,))),
    ExternalNode(spec_of(
        "kano", "Kano", "score",
        "Which rows buyers expect, want more of, are delighted by, or do not care about. Costs a little AI.",
        "Connect Add missing rows. Example, car rental software: a booking calendar is must-be, keyless unlock "
        "attractive. A class a person sets under Features → Normalized stays.",
        "Classified"), tick_of("kano", (DONE,))),
]
