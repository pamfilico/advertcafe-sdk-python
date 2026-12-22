# Changelog

## Unreleased

- `sdk.seo`: `audit_runs.create/list/get`, `actions.list/add/set_status` (the server's `/suggestions`),
  `keywords.list/import_rows`, `offering.get/put`.
- `sdk.content`: `pages.list/get`, `delivery`, `results`, and the public `public_pages`, `public_page`, `export`.
- `sdk.clients.list()` (the plain list, used to turn a client's name into its id).
- `AdvertcafeApiClient.from_rc()`: the key from `.advertcaferc` (`--config`, `$ADVERTCAFE_CONFIG`, `./`, `~/`);
  `advertcafe_sdk.rc`.
- The `advertcafe` command: `content pull`, `content status`, `actions list`, `actions check`. No new dependency
  (argparse).

## 0.1.1

- The first release on GitHub (0.1.0 was tagged but never published: its CI tested without the
  `[nodes]` extra). CI now tests the extra too; on Python 3.10, where serper-sdk-python does not
  install, the node tests skip themselves.

## 0.1.0

- Rebuilt from the `app-sdk-python` template.
- `AdvertcafeApiClient(api_key, api_url=…)`: production (`https://api.advert.cafe`) unless
  `api_url` (or `ADVERTCAFE_API_URL`) names another server. `from_env` needs only
  `ADVERTCAFE_API_KEY`.
- The key is sent as `Authorization: Bearer <key>` (the pre-template draft sent `X-API-Key`, which
  advert.cafe ignores: every call was a 401). `auth_header=` sends it raw in another header.
- `health()`: `GET /health` and `GET /auth/me`, proves the server answers and the key is accepted.
  `examples/health.py` runs it from a shell.
- `auth.me()`.
- Typed errors: `AdvertcafeAuthError`, `AdvertcafeNotFound`, `AdvertcafeValidationError`,
  `AdvertcafeServerError`; retries on 429/502/503/504 and connection errors.
- External pipeline nodes: `ExternalNode(spec, tick)` and `NodeRuntime` (one task per node on a
  job runner you give it), `sdk.nodes.*` (outputs, items, terms, `search_group_batch`,
  `source_leads`, `sort`), `advertcafe_sdk.rules` (sort rules as data, compiled to SQL by
  advert.cafe).
- `advertcafe_sdk.pipeline_nodes` (extra `[nodes]`): Search group and Serper pairs (places, search),
  Source, Link categories, a copyable `template_node.py`, and the node worker.
