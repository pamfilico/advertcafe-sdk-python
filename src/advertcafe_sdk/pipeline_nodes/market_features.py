"""The features of the client's market, one small node a stage (external, competitors canvas).

    Join features -> Gather raw features -> List normalized features -> Match raw to normalized features
                  -> Add missed features -> Mark features we have
                                         -> Classify features by Kano

    A RAW feature is what one website says, in its own words: "Calendar of all bookings".
    A NORMALIZED feature is the one name for the same thing on every website: "Booking calendar".

    node                       key ends in  does one thing                                         writes in advert.cafe
    -------------------------  -----------  -----------------------------------------------------  ----------------------------
    Gather raw features        collect      copies every competitor's raw features into one pile   market_feature_line
    List normalized features   rows         reads the pile and writes the list of features, once   market_feature
    Match raw to normalized features    place        says which normalized feature each raw one is          market_feature_line (its row)
    Add missed features        missing      adds what many say and the list lacked, matches again  market_feature
    Mark features we have          ours         says which normalized features our product has         market_feature_line (ours)
    Classify features by Kano           kano         must-be, performance, attractive or indifferent        market_feature (kano)

The table is one for the whole market, so a run works on all of it: every QUALIFIED competitor, also one that did not
come in through this canvas. That is why a run goes on when nothing new came in; with nothing left it costs nothing.
advert.cafe does the work (its app/lib/market_features/advancing.py) and says where each competitor stands. Graphs and the
comparison are no node: they are worked out when read, so taking a competitor off changes them at once.
Mass balance: came in = on the way + at its outputs; what no line brings any more leaves.
"""

from __future__ import annotations

from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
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
        "key": f"ext:competitor_market_{stage}", "title": f"{title} (SDK)", "scope": COMPETITORS,
        "category": categories.FEATURES, "icon": icon, "asks_first": True, "about": about, "help": help_text,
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
        "collect", "Gather raw features", "source",
        "Copies every competitor's features, in its own words, into one pile. The start of the normalized list.",
        "Takes in: competitors from Join features → \"Has features\". Does: puts each feature its website names in one "
        "pile with everybody else's. Nothing is renamed or merged yet. Example: Rentsyst's website names 74 features, so "
        "74 raw features are added. Only qualified competitors count. See them under Features → Raw.",
        "Features gathered",
        more_outputs=({"key": NONE, "label": "No features", "carries": "item",
                       "help": "Its website named no feature, or it is not a qualified competitor any more."},)),
        tick_of("collect", (DONE, NONE))),
    ExternalNode(spec_of(
        "rows", "List normalized features", "combine",
        "Reads all the raw features and writes one list where each feature is named once. Costs a little AI.",
        "Takes in: competitors from Gather raw features. Does: writes the list only; who has what comes in the next node. "
        "Example: \"Take a deposit\", \"Security deposit handling\" and 60 more wordings become one feature, \"Security "
        "deposits\". The list is written once. See it, and change it, under Features → Normalized.",
        "List written"), tick_of("rows", (DONE,))),
    ExternalNode(spec_of(
        "place", "Match raw to normalized features", "merge",
        "Says which normalized feature each raw feature is, so we know which competitor has what. Costs a little AI.",
        "Takes in: competitors from List normalized features. Does: goes through each competitor's raw features one by one. "
        "Example: \"Calendar of all bookings\" is matched to \"Booking calendar\", so that competitor now has it. What "
        "matches nothing, like \"Easy to use\", waits for Add missed features.",
        "Features matched"), tick_of("place", (DONE,))),
    ExternalNode(spec_of(
        "missing", "Add missed features", "combine",
        "Adds features many competitors name that the list did not have, then matches again. Costs a little AI.",
        "Takes in: competitors from Match raw to normalized features. Does: looks at the raw features that matched nothing. Example: "
        "40 websites say \"Booking management\" and the list did not have it, so it is added and those 40 are matched to "
        "it. What still matches nothing stays out, and is shown at the bottom of Features → Normalized.",
        "List complete"), tick_of("missing", (DONE,))),
    ExternalNode(spec_of(
        "ours", "Mark features we have", "unique",
        "Says which features of the normalized list our own product has. Costs a little AI.",
        "Takes in: competitors from Add missed features. Does: compares the list with our features under Features → Ours. "
        "Example: we have \"Staff sign in with a PIN\", so \"Staff accounts\" is marked as ours. Change one of ours and "
        "this runs again. See it under Features → Compare.",
        "Compared with ours"), tick_of("ours", (DONE,))),
    ExternalNode(spec_of(
        "kano", "Classify features by Kano", "score",
        "Says how much buyers care about each feature of the normalized list. Costs a little AI.",
        "Takes in: competitors from Add missed features. Does: gives each feature one class. Must-be: buyers expect it. "
        "Performance: the more, the better. Attractive: a nice surprise. Indifferent: nobody chooses for it. Example, car "
        "rental software: a booking calendar is must-be, keyless unlock attractive. A class you set yourself under "
        "Features → Normalized stays.",
        "Classified"), tick_of("kano", (DONE,))),
]
