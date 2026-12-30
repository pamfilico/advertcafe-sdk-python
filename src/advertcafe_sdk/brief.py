"""`sdk.brief`: what the client sells, to whom and how to write for it, and the features its product really has.

    sdk.brief.get()                   # {"fields": [{key, label, hint}], "data": {key: text}, "filled", "total"}
    sdk.brief.save({"offer": "…"})    # the whole brief: a key left out is emptied, so send get()["data"] with your changes
    sdk.brief.features()              # [{slug, name, status: shipped | beta | planned | no, pitch, …}]
    sdk.brief.save_features([…])      # the whole list
    sdk.brief.readme()                # all of it as one text, for an agent
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class Brief(Namespace):
    def _home(self, client: str | None) -> str:
        return f"/clients/{self._client(client)}/campaign-brief"

    def get(self, *, client: str | None = None) -> dict:
        return self._t.get(self._home(client))

    def save(self, data: dict, *, client: str | None = None) -> dict:
        return self._t.put(self._home(client), {"data": data})

    def features(self, *, client: str | None = None) -> list[dict]:
        return self._t.get(f"{self._home(client)}/features")["features"]

    def save_features(self, features: list[dict], *, client: str | None = None) -> list[dict]:
        return self._t.put(f"{self._home(client)}/features", {"features": features})["features"]

    def readme(self, lead_id: str | None = None, *, client: str | None = None) -> str:
        return self._t.get(f"{self._home(client)}/readme", params={"lead_id": lead_id} if lead_id else None)["markdown"]
