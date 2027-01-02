"""The entry point: `AdvertcafeApiClient`.

One object, one API key, one namespace per backend domain. The SDK knows one address, production;
any other server is passed in as `api_url` (or set in ADVERTCAFE_API_URL):

    AdvertcafeApiClient(api_key)                                        # https://api.advert.cafe
    AdvertcafeApiClient(api_key, api_url="http://api.advertcafe.local") # the local suite
    AdvertcafeApiClient.from_env()     # ADVERTCAFE_API_KEY; ADVERTCAFE_API_URL, _CLIENT_ID when set
    AdvertcafeApiClient.from_rc()      # .advertcaferc (api_key, api_url, client_id), see rc.py

    sdk.health()                       # the server answers AND the key is accepted
"""

from __future__ import annotations

import os

from advertcafe_sdk import config, rc
from advertcafe_sdk.auth import Auth
from advertcafe_sdk.branding import Branding
from advertcafe_sdk.brief import Brief
from advertcafe_sdk.client_groups import ClientGroups
from advertcafe_sdk.clients import Clients
from advertcafe_sdk.competitor_setup import CompetitorSetup
from advertcafe_sdk.competitors import Competitors
from advertcafe_sdk.content import Content
from advertcafe_sdk.crawlfast import Crawlfast
from advertcafe_sdk.errors import AdvertcafeError
from advertcafe_sdk.http import Transport
from advertcafe_sdk.leads import Leads
from advertcafe_sdk.links import Links
from advertcafe_sdk.nodes import Nodes
from advertcafe_sdk.pipelines import Pipelines
from advertcafe_sdk.search_terms import SearchTerms
from advertcafe_sdk.seo import Seo
from advertcafe_sdk.serper import Serper
from advertcafe_sdk.signals import Signals


class AdvertcafeApiClient:
    def __init__(self, api_key: str, *, api_url: str = config.API_URL, client_id: str | None = None,
                 timeout: int = 60, retries: int = 3, auth_header: str | None = None,
                 extra_headers: dict | None = None, on_response=None):
        """``api_url``: the server, without /api/v1; production unless given. ``retries``: attempts
        on 429/502/503/504 and connection errors, for every method; pass ``retries=1`` where a
        repeated POST would do harm. ``auth_header``, ``extra_headers``, ``on_response``: see
        ``Transport``."""
        self._transport = Transport(api_url, api_key, timeout=timeout, retries=retries,
                                    auth_header=auth_header, extra_headers=extra_headers,
                                    on_response=on_response)
        #: The client this key works for. Namespaces address it when no `client=` is passed.
        self.client_id = client_id
        #: Who the key is (`auth.me()`).
        self.auth = Auth(self._transport, client_id)
        #: External pipeline nodes: register types, read what comes in, write outputs.
        self.nodes = Nodes(self._transport, client_id)
        #: Is every node of a canvas working, or stuck, and why: pipelines.status(pipeline_id)
        self.pipelines = Pipelines(self._transport, client_id)
        #: The search terms of the client's search groups.
        self.search_terms = SearchTerms(self._transport, client_id)
        #: What Serper searches returned, per raw result table: serper.lead_places, serper.lead_search
        self.serper = Serper(self._transport, client_id)
        #: What kind of link a URL is, by advert.cafe's rules: links.kinds()
        self.links = Links(self._transport, client_id)
        #: Things advert.cafe does for the client's leads: leads.ask_for_homepages(lead_ids, crawler)
        self.leads = Leads(self._transport, client_id)
        #: Facts about leads and competitors, shown as columns and filters: signals.save(key, definition, values)
        self.signals = Signals(self._transport, client_id)
        #: The client's competitors and the steps they go through: competitors.run_step("pricing", ids)
        self.competitors = Competitors(self._transport, client_id)
        #: What crawlfast holds of the client's lead websites: crawlfast.lead_websites(lead_ids)
        self.crawlfast = Crawlfast(self._transport, client_id)
        #: The clients the key's user may work for.
        self.clients = Clients(self._transport, client_id)
        #: The folders clients are shown in.
        self.client_groups = ClientGroups(self._transport, client_id)
        #: What the client sells and to whom, and its product's features.
        self.brief = Brief(self._transport, client_id)
        #: Colours, logo, sender, and the words templates fill in.
        self.branding = Branding(self._transport, client_id)
        #: What competitor research starts from: who competes, our own prices.
        self.competitor_setup = CompetitorSetup(self._transport, client_id)
        #: Audit runs, actions, target searches, the offering.
        self.seo = Seo(self._transport, client_id)
        #: Pages written and published in advert.cafe, and the JSON a site renders.
        self.content = Content(self._transport, client_id)

    @property
    def api_url(self) -> str:
        return self._transport.api_url

    @classmethod
    def from_env(cls, **kwargs) -> "AdvertcafeApiClient":
        """From `<PREFIX>_API_KEY` (required), `<PREFIX>_API_URL` (production when unset) and
        `<PREFIX>_CLIENT_ID` (optional).

        Raises when the key is missing: a clear failure now beats a 401 deep in a job later.
        """
        key_name = f"{config.ENV_PREFIX}_API_KEY"
        api_key = os.getenv(key_name, "").strip()
        if not api_key:
            raise AdvertcafeError(f"missing environment: {key_name}")
        api_url = os.getenv(f"{config.ENV_PREFIX}_API_URL", "").strip() or config.API_URL
        client_id = os.getenv(f"{config.ENV_PREFIX}_CLIENT_ID", "").strip() or None
        return cls(api_key, api_url=api_url, client_id=client_id, **kwargs)

    @classmethod
    def from_rc(cls, path: str | None = None, *, target: str = "default", **kwargs) -> "AdvertcafeApiClient":
        """From `.advertcaferc` (``path``, $ADVERTCAFE_CONFIG, ./.advertcaferc, ~/.advertcaferc; see rc.py), with
        ADVERTCAFE_API_KEY / _API_URL / _CLIENT_ID in the environment winning over the file.

        Raises when no key is found in either.
        """
        values = rc.load(path, target)
        if not values["api_key"]:
            where = values["path"] or f"no {rc.FILE_NAME} found"
            raise AdvertcafeError(f"no api_key ({where}): add `api_key: {config.KEY_PREFIX}…` to "
                                  f"{rc.FILE_NAME} or set {config.ENV_PREFIX}_API_KEY")
        return cls(values["api_key"], api_url=values["api_url"] or config.API_URL,
                   client_id=values["client_id"], **kwargs)

    def health(self) -> dict:
        """Two calls that prove the SDK can work: `GET /health` (the server answers) and
        `GET /auth/me` (the key is accepted). Raises `AdvertcafeAuthError` when the key is refused.

            {"api_url": "http://api.advertcafe.local", "server": "healthy",
             "key": "accepted", "user_id": "…", "role": "owner"}
        """
        server = self._transport.get("/health")
        me = self.auth.me()
        return {
            "api_url": self.api_url,
            "server": server.get("status") if isinstance(server, dict) else server,
            "key": "accepted",
            "user_id": me.get("user_id"),
            "role": me.get("role"),
        }

    def request(self, method: str, path: str, *, json_body: dict | None = None,
                params: dict | None = None, timeout: int | None = None):
        """Any route, by its path under /api/v1 (`request("GET", "/health")`), for routes no
        namespace wraps yet. Returns the envelope's `data`; raises the typed errors."""
        if not path.startswith("/"):
            path = "/" + path
        return self._transport.request(method.upper(), path, json_body=json_body,
                                       params=params, timeout=timeout)

    def __repr__(self) -> str:  # never print the key
        return f"AdvertcafeApiClient(api_url={self.api_url!r}, client_id={self.client_id!r})"
