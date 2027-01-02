"""`sdk.signals`: a fact a node works out about leads or competitors, shown in advert.cafe as a column and a yes / no filter
(core: lib/signals/node_signals.py). advert.cafe knows the signal only from what is sent here.

    sdk.signals.save("lead_uses_free_email",
                     {"version": "v1", "subject": "lead", "display": {"label": "Free email", "help": "…"}},
                     [{"subject_id": "<lead id>", "value_num": 1, "value_label": "Gmail", "evidence": "suncars@gmail.com"}])
    # {"saved": 1, "unchanged": 0, "retired": 0}
"""
from __future__ import annotations

from advertcafe_sdk.namespace import Namespace, seg


class Signals(Namespace):
    def save(self, key: str, definition: dict, values: list[dict], *, client: str | None = None) -> dict:
        """At most 1,000 values. ``value_num`` 0 to 1 (0.5 and above is yes); None takes the subject's value away. Only what
        changed is saved, so the same values may be sent at every run. Another rule or other words: another ``version``."""
        return self._t.put(f"/sdk/clients/{self._client(client)}/signals/{seg(key)}/values",
                           {"definition": definition, "values": values})
