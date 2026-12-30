"""`sdk.client_groups`: the folders clients are shown in. Display only.

    sdk.client_groups.list()                          # [{id, name, client_count, …}]
    sdk.client_groups.create("Travel Suite")          # the group of that name, made when missing
    sdk.client_groups.assign(client_id, group_id)     # group_id None: out of its group
"""

from __future__ import annotations

from advertcafe_sdk.namespace import Namespace


class ClientGroups(Namespace):
    def list(self) -> list[dict]:
        answer = self._t.get("/client-groups")
        return answer if isinstance(answer, list) else answer.get("groups", [])

    def create(self, name: str) -> dict:
        return self._t.post("/client-groups", {"name": name})

    def assign(self, client_id: str, group_id: str | None) -> dict:
        return self._t.post("/client-groups/assign", {"client_id": client_id, "group_id": group_id})
