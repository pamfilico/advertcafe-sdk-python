"""Has our Serper account credits left? Asked by every node that searches through the Serper service, before it sends.

    why_serper_cannot_search(serper)   None: go on. Else the sentence the node shows when it switches itself off

    the service says                        the node
    --------------------------------------  ----------------------------------------------------------------
    {"balance": 49052}                      searches
    {"balance": 0}                          sends nothing and switches itself off
    it cannot be asked, or does not say     searches: not knowing is not empty, and the service itself holds a
                                            search back, unpaid, while the account is empty

Asking is free. Why (owner, 2026-12-29): "it should first check for credits before run".
"""
from __future__ import annotations

NO_CREDITS = "Serper has no credits left. Top up at serper.dev, then switch this node on again."


def why_serper_cannot_search(serper) -> str | None:
    from serper_sdk import SerperServiceError
    try:
        balance = serper.providers.credits().get("balance")
    except SerperServiceError:
        return None
    return NO_CREDITS if balance is not None and balance <= 0 else None
