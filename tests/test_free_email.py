"""Free mailbox or own domain: the rule, and both nodes against a fake advert.cafe."""
import pytest

from fakes import ok, sdk_with
from advertcafe_sdk.email_providers import free_provider_of, is_on_website
from advertcafe_sdk.pipeline_nodes import free_email


@pytest.mark.parametrize("email, provider", [
    ("suncars@gmail.com", "Gmail"), ("A@GoogleMail.com ", "Gmail"), ("a@yahoo.co.uk", "Yahoo"), ("a@hotmail.fr", "Hotmail"),
    ("a@otenet.gr", "Otenet"), ("a@t-online.de", "T-online"), ("a@web.de", "web.de"), ("a@email.it", "email.it"),
    ("info@suncars.gr", None), ("info@gmail.suncars.gr", None), ("info@yahoo-cars.com", None), ("not an address", None)])
def test_free_provider(email, provider):
    assert free_provider_of(email) == provider


def test_on_its_own_website():
    assert is_on_website("info@suncars.gr", "https://www.suncars.gr/en")
    assert is_on_website("info@suncars.gr", "app.suncars.gr")
    assert not is_on_website("info@webdesigner.gr", "https://suncars.gr")
    assert not is_on_website("info@cars.gr", "https://suncars.gr")
    assert not is_on_website("info@suncars.gr", None)


@pytest.mark.parametrize("emails, answer", [
    (["suncars@gmail.com"], ("free", "Gmail", "suncars@gmail.com")),
    (["a@otenet.gr", "a@gmail.com"], ("free", "Otenet", "a@otenet.gr")),
    (["suncars@gmail.com", "info@suncars.gr"], ("own_domain", "Own domain", "info@suncars.gr")),
    ([], ("no_email", None, None)), (["", "broken"], ("no_email", None, None))])
def test_the_rule(emails, answer):
    assert free_email.sort_emails(emails) == answer


def test_a_competitors_web_designer_does_not_count():
    contacts = {"website": "https://rentsyst.com/", "contacts": {"emails": ["hi@designer.test", "rentsyst@gmail.com"]}}
    assert free_email.sort_emails(free_email.emails_of_competitor(contacts))[:2] == ("free", "Gmail")
    contacts["contacts"]["emails"] = ["hi@designer.test"]
    assert free_email.sort_emails(free_email.emails_of_competitor(contacts))[0] == "no_email"


class FakeAdvertcafe:
    """sdk.nodes, sdk.leads and sdk.signals in one: what comes in, and what the node wrote, in order."""

    def __init__(self, coming=(), again=(), emails=None):
        self.nodes = self.leads = self.signals = self
        self.coming, self.again, self.emails_of_lead, self.wrote = list(coming), list(again), emails or {}, []

    def coming_in(self, node_id, limit):
        return self.coming

    def leads_recorded_longest_ago(self, node_id, state, older_than_seconds, limit):
        return self.again if state == "no_email" else []

    def emails(self, lead_ids):
        return {lead_id: self.emails_of_lead[lead_id] for lead_id in lead_ids if lead_id in self.emails_of_lead}

    def save(self, key, definition, values):
        self.wrote.append(("save", key, definition["subject"], {one["subject_id"]: one["value_num"] for one in values}))
        return {"saved": len(values), "unchanged": 0, "retired": 0}

    def record_leads(self, node_id, records):
        self.wrote.append(("record", {one["lead_id"]: (one["state"], one["reason"]) for one in records}))
        return {"at_outputs": {"free": 1}}

    def add_items(self, node_id, output, items, moves=False):
        self.wrote.append(("place", output, [one["key"] for one in items], moves))

    def record_items(self, node_id, keys, state):
        self.wrote.append(("record", keys, state))


def test_leads_are_saved_then_recorded_and_those_without_an_email_read_again():
    sdk = FakeAdvertcafe(coming=[{"id": "new"}, {"id": "gone"}], again=["had-none"],
                         emails={"new": ["a@gmail.com"], "had-none": ["info@suncars.gr"]})
    report = free_email.LEADS_NODE.tick(sdk, {"id": "n1", "enabled": True, "settings": {}})
    assert sdk.wrote == [
        ("save", "lead_uses_free_email", "lead", {"new": 1, "had-none": 0}),
        ("record", {"new": ("free", "Gmail"), "gone": ("no_email", "no email found yet"), "had-none": ("own_domain", "Own domain")})]
    assert report["new"] == 2 and report["read_again"] == 1 and report["saved"] == 2 and report["again_in"] == 60


def test_no_leads_still_refreshes_the_outputs():
    sdk = FakeAdvertcafe()
    free_email.LEADS_NODE.tick(sdk, {"id": "n1"})
    assert sdk.wrote == [("record", {})]


def test_competitors_are_placed_and_recorded():
    def contacts(key, *emails):
        return {"key": key, "data": {"competitor_id": key, "website": f"https://{key}.test", "contacts": {"emails": list(emails)}}}

    sdk = FakeAdvertcafe(coming=[contacts("one", "info@one.test"), contacts("two", "two@gmail.com"), contacts("three")])
    report = free_email.COMPETITORS_NODE.tick(sdk, {"id": "n1"})
    assert sdk.wrote == [
        ("save", "competitor_uses_free_email", "competitor", {"one": 0, "two": 1, "three": None}),
        ("place", "own_domain", ["one"], True), ("place", "free", ["two"], True), ("place", "no_email", ["three"], True),
        ("record", ["one", "two", "three"], "done")]
    assert (report["own_domain"], report["free"], report["no_email"]) == (1, 1, 1)


def test_the_two_routes():
    sdk, session = sdk_with([ok({"emails": {"l1": ["a@b.test"]}}), ok({"saved": 1, "unchanged": 0, "retired": 0})])
    assert sdk.leads.emails(["l1"]) == {"l1": ["a@b.test"]}
    sdk.signals.save("lead_x", {"version": "v1"}, [{"subject_id": "l1", "value_num": 1}])
    assert [(call["method"], call["url"].split("/api/v1")[1]) for call in session.calls] == [
        ("POST", "/sdk/clients/client-42/leads/emails"), ("PUT", "/sdk/clients/client-42/signals/lead_x/values")]
