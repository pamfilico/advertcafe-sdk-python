"""`sdk.competitor_setup`: what the client's competitor research starts from.

    sdk.competitor_setup.save_research({...})    # what we sell, who competes, the unit prices are compared at. Free:
                                                 # it writes the questions the AI is asked later and starts nothing
    sdk.competitor_setup.save_ours({...})        # our own prices and features, shown beside the competitors'
    sdk.competitor_setup.compare_prices()        # {"unit", "sizes", "rows": [{is_ours, per_month: {size: price}, …}]}
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class CompetitorSetup(Namespace):
    def _home(self, client: str | None) -> str:
        return f"/competitors/clients/{self._client(client)}"

    def save_research(self, research: dict, *, client: str | None = None) -> dict:
        return self._t.put(f"{self._home(client)}/research", research)

    def save_ours(self, ours: dict, *, client: str | None = None) -> dict:
        return self._t.put(f"{self._home(client)}/ours", ours)

    def compare_prices(self, *, client: str | None = None) -> dict:
        return self._t.get(f"{self._home(client)}/pricing/compare")
