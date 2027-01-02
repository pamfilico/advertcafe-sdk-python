"""Free email (external): does the business write from a free mailbox (@gmail.com: semi-pro) or its own domain (pro)?

    LEADS_NODE         ext:free_email              leads in; their saved emails are asked for by id
    COMPETITORS_NODE   ext:competitor_free_email   contacts in; the emails are in the item

    the business's emails                     output       signal     shown as
    ----------------------------------------  -----------  ---------  ------------------
    one or more on a business domain          own_domain   0 (no)     "Own domain"
    only free ones, internet providers too    free         1 (yes)    "Gmail", "Otenet"
    none                                      no_email     taken away "Not checked"

A lead's saved emails were checked to be its own, so any that is not free is the business's. A competitor's were not (the web
designer's is among them): one that is not free counts only on the competitor's own website's domain.

The signal is a column and a filter on the leads and the competitors, like "has a booking form". No AI, costs nothing.
Mass balance: came in = waiting + own_domain + free + no_email.
"""
from __future__ import annotations

from advertcafe_sdk.email_providers import free_provider_of, is_on_website
from advertcafe_sdk.node_runtime import ExternalNode
from advertcafe_sdk.pipeline_nodes import categories
from advertcafe_sdk.pipeline_nodes.scopes import COMPETITORS, LEADS

OWN_DOMAIN, FREE, NO_EMAIL = "own_domain", "free", "no_email"
PER_RUN = 1000
SOON, EVERY_MINUTE = 30, 60
#: Leads read again: (output, seconds since, at most). None yet: Extract emails may still be reading its website
READ_AGAIN = ((NO_EMAIL, 600, 500), (FREE, 86400, 500), (OWN_DOMAIN, 86400, 500))

LEAD_SIGNAL, COMPETITOR_SIGNAL = "lead_uses_free_email", "competitor_uses_free_email"
DISPLAY = {"label": "Free email", "icon": "email",
           "help": "Yes: it only has a free mailbox, for example Gmail or Outlook. No: it has an address on its own domain."}


def definition_for(subject: str) -> dict:
    """Another rule or other words: raise the version."""
    return {"version": "v1", "subject": subject, "display": DISPLAY}


def outputs(carries: str) -> list[dict]:
    return [
        {"key": OWN_DOMAIN, "label": "Own domain", "carries": carries, "has_reason": carries == "lead",
         "help": "At least one address on a business domain, for example info@suncars.gr."},
        {"key": FREE, "label": "Free email", "carries": carries, "has_reason": carries == "lead",
         "help": "Only free addresses: Gmail, Outlook, Yahoo, or an internet provider such as otenet.gr."},
        {"key": NO_EMAIL, "label": "No email", "carries": carries, "has_reason": carries == "lead",
         "help": "No address of its own found yet. Looked at again when one is found."}]


LEADS_SPEC = {
    "key": "ext:free_email",
    "title": "Free email (SDK)",
    "scope": LEADS,
    "category": categories.CONTACTS,
    "about": "Does the business use a free mailbox (Gmail, Outlook) or its own domain? No AI.",
    "help": "Connect the same leads as Extract emails. Leads without an email are looked at again every 10 minutes.",
    "icon": "email",
    "total": "sum",
    "inputs": [{"key": "leads", "label": "Leads", "accepts": "lead"}],
    "outputs": outputs("lead"),
    "settings": [],
}
COMPETITORS_SPEC = {
    "key": "ext:competitor_free_email",
    "title": "Competitor free email (SDK)",
    "scope": COMPETITORS,
    "category": categories.CONTACTS,
    "about": "Does the competitor use a free mailbox (Gmail, Outlook) or its own domain? No AI.",
    "help": "Connect Contacts on the homepage, or on the whole website → \"Contacts\".",
    "icon": "email",
    "total": "sum",
    "inputs": [{"key": "contacts", "label": "Contacts", "accepts": "contacts", "counts_what_it_recorded": True,
                "holds_only_what_comes_in": True}],
    "outputs": outputs("item"),
    "settings": [],
}


def sort_emails(emails: list[str]) -> tuple[str, str | None, str | None]:
    """(output, what is shown, the address that decided). ["suncars@gmail.com"] -> ("free", "Gmail", "suncars@gmail.com")"""
    addresses = [email for email in emails if email and "@" in email]
    providers = [(free_provider_of(address), address) for address in addresses]
    on_a_business_domain = [address for provider, address in providers if provider is None]
    if on_a_business_domain:
        return OWN_DOMAIN, "Own domain", on_a_business_domain[0]
    return (FREE, *providers[0]) if providers else (NO_EMAIL, None, None)


def emails_of_competitor(contacts: dict) -> list[str]:
    """Without the addresses of others: one that is not free counts only on the competitor's own domain."""
    emails = (contacts.get("contacts") or {}).get("emails") or []
    return [email for email in emails if free_provider_of(email) or is_on_website(email, contacts.get("website"))]


def value_of(subject_id: str, output: str, shown: str | None, address: str | None) -> dict:
    number = {OWN_DOMAIN: 0, FREE: 1, NO_EMAIL: None}[output]
    return {"subject_id": subject_id, "value_num": number, "value_label": shown, "evidence": address}


def sort_leads(sdk, node: dict) -> dict:
    new = [lead["id"] for lead in sdk.nodes.coming_in(node["id"], limit=PER_RUN)]
    again = [lead_id for output, seconds, most in READ_AGAIN
             for lead_id in sdk.nodes.leads_recorded_longest_ago(node["id"], output, seconds, most)]
    to_sort = list(dict.fromkeys(new + again))
    at_outputs, saved = {}, 0
    # at least one call a run, even with nothing sorted: advert.cafe saves the outputs again from what comes in now
    for start in range(0, max(len(to_sort), 1), PER_RUN):
        lead_ids = to_sort[start:start + PER_RUN]
        emails_of_lead = sdk.leads.emails(lead_ids) if lead_ids else {}
        sorted_leads = {lead_id: sort_emails(emails) for lead_id, emails in emails_of_lead.items()}
        if sorted_leads:
            values = [value_of(lead_id, *answer) for lead_id, answer in sorted_leads.items()]
            saved += sdk.signals.save(LEAD_SIGNAL, definition_for("lead"), values)["saved"]
        # a lead advert.cafe no longer has is recorded too, or it would wait here forever
        records = [{"lead_id": lead_id, "state": output, "reason": shown or "no email found yet"}
                   for lead_id in lead_ids for output, shown, _ in [sorted_leads.get(lead_id, (NO_EMAIL, None, None))]]
        at_outputs = sdk.nodes.record_leads(node["id"], records).get("at_outputs", at_outputs)
    return {**{output: at_outputs.get(output, 0) for output in (OWN_DOMAIN, FREE, NO_EMAIL)}, "new": len(new),
            "read_again": len(again), "saved": saved, "again_in": SOON if len(new) >= PER_RUN else EVERY_MINUTE}


def sort_competitors(sdk, node: dict) -> dict:
    coming_in = sdk.nodes.coming_in(node["id"], limit=PER_RUN)
    items_of_output, values = {OWN_DOMAIN: [], FREE: [], NO_EMAIL: []}, []
    for competitor in coming_in:
        contacts = competitor["data"]
        output, shown, address = sort_emails(emails_of_competitor(contacts))
        values.append(value_of(competitor["key"], output, shown, address))
        about_it = {name: contacts.get(name) for name in ("competitor_id", "title", "website", "site") if contacts.get(name)}
        items_of_output[output].append({"key": competitor["key"], "data": {**about_it, "email": address, "email_provider": shown}})
    saved = sdk.signals.save(COMPETITOR_SIGNAL, definition_for("competitor"), values)["saved"] if values else 0
    for output, items in items_of_output.items():
        if items:
            sdk.nodes.add_items(node["id"], output, items, moves=True)
    if coming_in:
        sdk.nodes.record_items(node["id"], [competitor["key"] for competitor in coming_in], "done")
    return {**{output: len(items) for output, items in items_of_output.items()}, "saved": saved,
            "again_in": SOON if len(coming_in) >= PER_RUN else EVERY_MINUTE}


LEADS_NODE = ExternalNode(LEADS_SPEC, sort_leads)
COMPETITORS_NODE = ExternalNode(COMPETITORS_SPEC, sort_competitors)
