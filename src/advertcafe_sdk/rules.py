"""Rules for a sort node, as data: the author writes these, never SQL; advert.cafe turns them into one SQL statement
(core: lib/pipelines/external/rules.py) so 50,000 leads are sorted at once (owner, 2026-12-21).

    rule("website", when=all_of(fact("website_kind") == "website", fact("website_host").matches(OWN)))
    rule("social", when=has_page(["facebook", "instagram"]))
    sdk.nodes.sort(node_id, [rule(...), ...], otherwise="no_website")      the first rule that holds wins

    fact(name)                     a fact of the lead: website, website_kind, website_host, category, title
      .missing()                   no value
      .blank()                     no value, or empty text
      == value / .one_of([...])    equal / one of
      .matches(regex)              a regular expression (Postgres ~)
      .in_list(key)                in the client's domain list of that key, e.g. "directory"
    has_page([kinds])              a confirmed page of one of those kinds (facebook, instagram, …)
    all_of(...), any_of(...), not_(...)
"""
from __future__ import annotations


class fact:  # noqa: N801  (reads as a word in a rule)
    def __init__(self, name: str):
        self.name = name

    def missing(self) -> dict:
        return {"fact": self.name, "missing": True}

    def blank(self) -> dict:
        return {"fact": self.name, "blank": True}

    def __eq__(self, value) -> dict:  # type: ignore[override]
        return {"fact": self.name, "eq": value}

    __hash__ = None  # a fact is not a value

    def one_of(self, values) -> dict:
        return {"fact": self.name, "in": list(values)}

    def matches(self, regex: str) -> dict:
        return {"fact": self.name, "matches": regex}

    def in_list(self, key: str) -> dict:
        return {"fact": self.name, "in_list": key}


def has_page(kinds) -> dict:
    return {"has_page": list(kinds)}


def all_of(*conditions) -> dict:
    return {"all": list(conditions)}


def any_of(*conditions) -> dict:
    return {"any": list(conditions)}


def not_(condition) -> dict:
    return {"not": condition}


def rule(output: str, when: dict) -> dict:
    return {"output": output, "when": when}
