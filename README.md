# advertcafe-sdk-python

Python SDK for [advert.cafe](https://advert.cafe)'s API. One API key, typed errors, and one
namespace per part of the API.

- [Install](#install)
- [Configuration](#configuration)
- [Quickstart](#quickstart)
- [Which server: api_url](#which-server-api_url)
- [Authentication](#authentication)
- [Errors](#errors)
- [Adding a namespace](#adding-a-namespace)
- [Build a pipeline node (planned)](#build-a-pipeline-node-planned-not-built-yet)
- [Development](#development)

## Install

```bash
poetry add "git+https://github.com/pamfilico/advertcafe-sdk-python.git#v0.1.0"
```

Pin a tag. Python 3.10+; the only dependency is `requests`.

## Configuration

| Variable | What it is |
|---|---|
| `ADVERTCAFE_API_KEY` | required: an advert.cafe API key (`advertcafe-key_…`) |
| `ADVERTCAFE_API_URL` | optional: another server, without `/api/v1`. Unset means production, `https://api.advert.cafe` |
| `ADVERTCAFE_CLIENT_ID` | optional: the client the namespaces address when no `client=` is passed |

## Quickstart

```python
from advertcafe_sdk import AdvertcafeApiClient

sdk = AdvertcafeApiClient.from_env()
sdk.health()
# {"api_url": "https://api.advert.cafe", "server": "healthy", "key": "accepted",
#  "user_id": "…", "role": "admin"}
sdk.auth.me()                      # who the key is: role, permissions, client_ids
sdk.request("GET", "/health")      # any route no namespace wraps yet
```

From a shell, the same check: `python examples/health.py` (exit 1 and the reason when it fails).

## Which server: api_url

The SDK knows one address: production. Any other server is passed in as `api_url`, or set in
`ADVERTCAFE_API_URL`; the code does not change.

```python
AdvertcafeApiClient(api_key)                                         # https://api.advert.cafe
AdvertcafeApiClient(api_key, api_url="http://api.advertcafe.local")  # the local suite (Caddy)
AdvertcafeApiClient(api_key, api_url="http://localhost:5050")        # the local backend, no Caddy
AdvertcafeApiClient(api_key, api_url="http://backend:5000")          # inside the suite's Docker network
```

The SDK adds `/api/v1` to the address.

## Authentication

The key is sent as `Authorization: Bearer <key>`, which advert.cafe accepts on every route that
takes an API key. `auth_header="ADVERTCAFE-API-KEY"` sends the raw key in that header instead. The
key is never printed: `repr()` of the client leaves it out.

## Errors

| Raised | When | Retry? |
|---|---|---|
| `AdvertcafeAuthError` | 401, 403: wrong, revoked, or not allowed this client | no |
| `AdvertcafeNotFound` | 404 | no |
| `AdvertcafeValidationError` | 400, 422: refused as sent | no |
| `AdvertcafeServerError` | 5xx, after the retries | later |
| `AdvertcafeError` | anything else; base of all of them | — |

429, 502, 503, 504 and connection errors are retried for you (`retries=3`; pass `retries=1` where
a repeated POST would do harm). Each error carries `.status_code`, `.message` (the server's own
words) and `.payload`.

## Adding a namespace

1. `src/advertcafe_sdk/<domain>.py`: subclass `Namespace`, one method per route, `seg()` on every
   value in a path, the route in each docstring (`auth.py` is the smallest example).
2. Attach it in `AdvertcafeApiClient.__init__`: `self.<domain> = <Domain>(self._transport, client_id)`.
3. `tests/test_<domain>.py`: pin what each method SENDS (method, URL, body), with the fake session.
4. A line in `CHANGELOG.md`.

## Build a pipeline node (planned, not built yet)

> Planned. Nothing in this section exists yet: no `nodes/`, no `templates/`, no `scripts/new-node`.
> Design and the reasons: the advert.cafe core repo,
> `docs/features/pipeline-nodes/case-study-source-node-sdk.md` (§0, §4, §8).

A pipeline node is a small folder of Python that runs in advert.cafe core's worker. It imports
`advertcafe_sdk.nodes` and its own files, nothing else from core: no SQL, no session, no key, no
URL. Core's runner hands it an `sdk` built for one client and one pipeline. It handles the switch,
the skip, the lock, the commit, the cron and the follow-up tasks.

This repo is where a node starts, and where the SDK grows when a node needs more of it:

```
src/advertcafe_sdk/nodes/   what a node imports: NodeSpec, Setting, Output, Rule, Task, NodeSdk
                            backend.py  the NodeBackend protocol core implements
                            fake.py     FakeSdk, for each node's tests (no database, no network)
templates/node/             node.py  choice.py  work.py  tests/test_work.py  README.md
scripts/new-node            copy the template and rename it
examples/hello/             one tiny node built from the template; its test runs in `make test`
```

### The developer loop

```bash
scripts/new-node owner_check --kind read --into <core>/backends/core/app/lib/pipelines/nodes
```

1. Pick the kind: `read` (reads leads by its settings), `sort` (sorts what comes in by `Rule`s),
   `job` (does each lead once, may call another service's SDK), `combine` (joins lines).
2. Fill `node.py` (the words on the card, settings, outputs), `choice.py` (one method per question
   the settings answer), `work.py` (a few SDK calls). The generated test already passes; make it
   say what your node does.
3. **The SDK lacks a method?** Add it here, all in one change: `nodes/backend.py` (protocol),
   `nodes/facade.py`, `nodes/fake.py`, a test. Then core implements it in `app/lib/sdk/backend.py`.
   In the suite's dev stack this checkout (`~/Programming/advertcafe/advertcafe-sdk-python`, beside
   `advertcafe_monorepo/`) is mounted and installed editable, so both edits are live at once; no
   release to try it.
4. Before core's change is pushed: tag this repo (`vX.Y.Z`, CHANGELOG), raise core's pin.

### Rules for nodes

- **No client names or internal app names** in templates, examples or tests: this repo is meant to
  be published. Use `client-42`, `example.test`.
- **No copy of a real core node here.** Real nodes live in core; `examples/hello/` is the only example.
- **No SQL in a node**, sort nodes included: a sort node gives `Rule`s, never a query and never a
  loop over every lead.

## Development

```bash
make test      # no network, no account
```
