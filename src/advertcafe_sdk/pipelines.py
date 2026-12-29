"""`sdk.pipelines`: is every node of a pipeline canvas working, or stuck, and why.

    status = sdk.pipelines.status(pipeline_id)
    status["state"]        # "working" | "nothing_to_do" | "off" | "paused" | "stuck" | "cannot_check"
    status["stuck"]        # how many nodes are stuck
    status["nodes"][0]     # stuck ones first: {"title": "Clean links (SDK)", "state": "not_picked_up",
                           #   "why": "Nothing is picking up work right now", "is_stuck": True, "on_the_way": 0, …}
    status["services"]     # the services this canvas uses: [{"key": "serper", "name": "Serper", "state": "working"}]

"cannot_check" is never fine: advert.cafe could not ask, so it does not know.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class Pipelines(Namespace):
    def status(self, pipeline_id: str) -> dict:
        """One canvas of the key's user, now. Somebody else's pipeline is a 404."""
        return self._t.get(f"/pipelines/{seg(pipeline_id)}/status")
