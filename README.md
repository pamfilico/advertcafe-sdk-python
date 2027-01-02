# advertcafe-sdk-python

Python SDK for [advert.cafe](https://advert.cafe)'s API. One API key, typed errors, and one
namespace per part of the API.

- [Install](#install)
- [Configuration](#configuration)
- [Quickstart](#quickstart)
- [Which server: api_url](#which-server-api_url)
- [Authentication](#authentication)
- [SEO: audit runs, actions, target searches](#seo-audit-runs-actions-target-searches)
- [Content: pages and the JSON a site renders](#content-pages-and-the-json-a-site-renders)
- [The advertcafe command](#the-advertcafe-command)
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
| `ADVERTCAFE_CONFIG` | optional: the `.advertcaferc` to read (`from_rc()` and the `advertcafe` command) |

Or a `.advertcaferc` (INI; bare `key: value` lines are enough), read by `AdvertcafeApiClient.from_rc()` and the
`advertcafe` command from `--config`, `$ADVERTCAFE_CONFIG`, `./.advertcaferc`, then `~/.advertcaferc`:

```ini
api_key: advertcafe-key_…
api_url: http://api.advertcafe.local     # optional: production when left out
client_id: client-42                     # optional: used when no client is given
```

With several sections, `[default]` is read unless `--target` (or `target=`) names another. The variables above win
over the file. Keep the file out of git (`.*rc` is in this repo's `.gitignore`).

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

## SEO: audit runs, actions, target searches

`sdk.seo`, routes `/api/v1/seo/client/<client_id>/…`. Every method addresses the SDK's `client_id`, or `client=`.

```python
sdk.seo.audit_runs.create({
    "source": "advertcafe-seo 0.1.0", "repo": "acme/site", "app": "web", "commit_sha": "8fab564d…",
    "report_md": "# web …",
    "actions": [{"key": "SHARE-03:/en/pricing", "kind": "technical", "title": "The pricing page has no share image",
                 "why": "Links to it show no picture", "how": "src/lib/seo.ts:62", "target": "/en/pricing",
                 "language": "en", "priority": 30, "details": {"check_id": "SHARE-03"}}],
})
# {"run_id": "…", "counts": {"new": 4, "still_open": 21, "fixed": 3, "came_back": 1, "dismissed": 2}}
sdk.seo.audit_runs.list()              # newest first, each with its counts
sdk.seo.audit_runs.get(run_id)         # one run with its report_md

sdk.seo.actions.list()                 # open first, then by priority (key, run_state, last_run_id, status, …)
sdk.seo.actions.add([{"kind": "listing", "title": "Get listed on example.test"}])   # typed by hand, no key
sdk.seo.actions.set_status(action_id, "done")      # open | done | dismissed

sdk.seo.keywords.list()                # {product, topic_words, markets, google_days, rows}
sdk.seo.keywords.import_rows("United Kingdom", "English",
                             [{"keyword": "…", "search_volume": 90, "cpc": 3.1, "competition": 0.4}])   # free
sdk.seo.offering.get()                 # what the client sells, to whom, in which markets

sdk.seo.search_console.rows(["query", "page"], days=90)   # the client's own site in Google, live
sdk.seo.search_console.sitemaps()      # with errors and warnings
sdk.seo.search_console.inspect(url)    # indexed or not, and why
sdk.seo.search_console.submit_sitemap(url)   # changes the live Search Console; remove_sitemap(url) too
sdk.seo.offering.put({...})
```

A run matches its actions by `key`: not seen before → new; seen again → still open; open before and not found now
→ fixed; fixed before and found again → came back. Dismissed actions, and actions without a key, are never touched
by a run. (The server calls actions "suggestions": `/suggestions`.)

## Content: pages and the JSON a site renders

`sdk.content`: pages written and published in advert.cafe for the client's site.

```python
sdk.content.pages.list()               # each page with its languages' status and dates
sdk.content.pages.get(page_id)         # one page with all its languages
sdk.content.delivery()                 # how the site gets it: {public_key, site_url, …}
sdk.content.results(page_id, days=30)  # visits, sources, scroll, call-to-action clicks, leads, Google numbers

# Public: the key only says which site; everything in it is published anyway
sdk.content.public_pages(public_key)                 # [{slug, kind, languages, updated_at}]: for a sitemap
sdk.content.public_page(public_key, "a-slug", "en")  # one page in one language: title, blocks, faq, tracking
sdk.content.export(public_key)         # {site, generated_at, pages: [...]}: everything, in one file
```

A page that is not published is `AdvertcafeNotFound` (404, never a 5xx): a site can tell "gone" from "down".

`sdk.leads.emails(lead_ids)` reads the addresses saved on leads. `sdk.signals.save(key, definition, values)` saves a fact
your code works out about leads or competitors; advert.cafe shows it as a column and a yes / no filter (`signals.py`).

`sdk.clients.list()` lists the clients the key's user may work for.

## The advertcafe command

Installed with the package. The key comes from `.advertcaferc` (see [Configuration](#configuration)).

```bash
advertcafe content pull   [--client <id|name>] [--out content/content.json]
advertcafe content status [--client <id|name>]
advertcafe actions list   [--client <id|name>] [--open]
advertcafe actions check  [--client <id|name>]
```

`--client` takes an id, a client's name or company name, or its website's host; without it the rc's `client_id` is
used. Every command takes `--config`, `--target` and `--json` (the raw answer instead of lines). Exit 0 done, 1
advert.cafe refused or failed (the reason on stderr), 2 a wrong command line.

| Command | Calls | Prints |
|---|---|---|
| `content pull` | delivery, then the public `content.json` | `wrote content/content.json: 8 pages (el 4, en 8) from https://example.test, generated …`. The file is written to a temp file and renamed; when no page changed it is left as it is (`unchanged …`), so a repo that commits it gets no empty diffs |
| `content status` | the client's pages | one line per page: `slug  kind  en published 2027-01-12 · el draft`, then the totals |
| `actions list` | the client's actions | `status  run state  kind  priority  title  [key]`, then the totals; `--open` only the open ones |
| `actions check` | the audit runs and the actions | the last run (when, app, repo @ commit), its counts, then the actions it found new, fixed and came back |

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
   advert.cafe's core checkout) is mounted and installed editable, so both edits are live at once; no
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
