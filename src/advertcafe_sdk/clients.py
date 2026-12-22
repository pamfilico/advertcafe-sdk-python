"""`sdk.clients`: the clients the key's user may work for.

    sdk.clients.list()        # GET /api/v1/accounts/clients?metrics=0: [{id, name, company_name, website, …}]

The `advertcafe` command uses it to turn `--client <name>` into an id.
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class Clients(Namespace):
    def list(self, include_archived: bool = False) -> list[dict]:
        """The plain list (no hub counts); archived clients only with ``include_archived``."""
        params = {"metrics": "0"}
        if include_archived:
            params["include_archived"] = "1"
        return self._t.get("/accounts/clients", params=params)
