"""`sdk.branding`: how the client's emails and chats look, and the words templates fill in.

    sdk.branding.get()                                # {primary, text, bg, inbox_reply_name, email_from_name, logo_url, …}
    sdk.branding.save({"primary": "#3b5d2a"})         # only the keys given change
    sdk.branding.upload_logo("logo.png")
    sdk.branding.variables()                          # [{"name": "client.website", "value": …}]
    sdk.branding.save_variables({"client.website": "https://…"})
"""

from __future__ import annotations

from pathlib import Path

from advertcafe_sdk.namespace import Namespace


class Branding(Namespace):
    def _home(self, client: str | None) -> str:
        return f"/clients/{self._client(client)}"

    def get(self, *, client: str | None = None) -> dict:
        return self._t.get(f"{self._home(client)}/email-branding")

    def save(self, branding: dict, *, client: str | None = None) -> dict:
        return self._t.put(f"{self._home(client)}/email-branding", branding)

    def upload_logo(self, logo_path: str | Path, *, client: str | None = None) -> dict:
        return self._t.upload(f"{self._home(client)}/email-branding/logo", logo_path)

    def variables(self, *, client: str | None = None) -> list[dict]:
        return self._t.get(f"{self._home(client)}/variables")["variables"]

    def save_variables(self, values: dict, *, client: str | None = None) -> list[dict]:
        return self._t.put(f"{self._home(client)}/variables", {"values": values})["variables"]
