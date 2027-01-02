# Changelog

## Unreleased

## 0.9.0

- Every search group node has an on/off switch (`"has_switch": True` in its spec), placed switched on. Off, it hands out
  no search terms and passes nothing on. The ones already on a canvas stay on. Needs an advert.cafe server that knows
  `has_switch`; an older one runs them always, as before.

## 0.8.1

- Dedup places also works through the results left at its "Not deduped yet", up to 1,000 a run.
- A write that got no answer in time is not sent again: the server may still be working on it. Reads still are.
- `sdk.nodes.fill_outputs_with_grouped_serper_results` waits up to 110 seconds.

## 0.8.0

- Two nodes: Free email and Competitor free email. Does the business use a free mailbox (Gmail, Outlook, an internet
  provider) or its own domain? Shown as a column and a filter. No AI.
- `sdk.signals.save(key, definition, values)`: any node saves a fact of its own about leads or competitors.
- `sdk.leads.emails(lead_ids)`: the addresses saved on each lead.
- `advertcafe_sdk.email_providers`: `free_provider_of`, `is_on_website`.
- These need an advert.cafe server that has the routes.
- `sdk.seo.search_console`: the client's own site in Google Search Console: `property`, `rows`, `sitemaps`, `inspect`,
  `submit_sitemap`, `remove_sitemap`. `rows` needs an advert.cafe server that has the route.

## 0.7.0

- Three nodes for what a competitor's website says of itself: robots.txt, Sitemaps (the ones inside a sitemap too) and
  Sitemap links (crawled, not crawled yet). No AI, no page is crawled. Their outputs carry two new kinds, `sitemap` and
  `link`, several per competitor; `sdk.nodes.place_found` fills them. Needs an advert.cafe server that knows them.
- Every node says what it is about: `category` in its spec, one of `pipeline_nodes/categories.py` ("features", "pricing",
  "search", …). advert.cafe's toolbox lists it under that heading.
- The six market feature nodes say what they do. Collect features is now Gather raw features; Make rows, List normalized
  features; Place features, Match raw to normalized features; Add missing rows, Add missed features; Our features, Mark what we
  have; Kano, Classify features by Kano. Their keys are the same.

## 0.6.0

- The features of a market in six small pipeline nodes: Collect features, Make rows, Place features, Add missing rows,
  Our features, Kano (`pipeline_nodes/market_features.py`). Each does one thing; only qualified competitors count.
- `sdk.competitors.advance_market_stage(stage, competitor_ids)`: one run of one of those stages.

## 0.5.0

- What a competitor node reads goes out as its own kind too: outputs that carry `pricing`, `features`, `content`,
  `contacts`, `metadata` and `socials`, one item per competitor with the answer inside, only into a node that accepts it.
- `sdk.nodes.fill_answers(node_id, output, of_output)`: such an output filled by advert.cafe.
- A competitor read again elsewhere moves to the output it belongs to now (`sdk.competitors.moved`).
- Prices in four nodes (Find price pages, Draft prices, Check prices, Prove prices) and features in two (Draft features,
  Join features): cheap models first, the strong one only where they are not sure, at half price.
- Every node's `scope` is one of three (`pipeline_nodes/scopes.py`): leads, competitors, or common. Nodes that take or give
  leads are no longer offered on competitor pipelines.
- Needs an advert.cafe server that knows these kinds and steps.

## 0.4.0

- `sdk.competitors`: `saved`, `run_step`, `mark`, `scores`. A competitor is not a lead.
- Competitor pipeline nodes: Saved competitors, Scrape homepage, Contacts on the homepage, Competitor homepage score,
  Mark competitors, Scrape whole website, Contacts on the whole website, Extract features, Extract pricing, Extract blog
  and content. They carry competitors as items.
- Metadata and Social profiles, for the homepage and for the whole website; Extract social profiles (SDK) for leads.
- A competitor whose data changed comes in again at the nodes after it.
- Create competitor puts competitors, not leads, at its output. Needs an advert.cafe server with `/sdk/clients/<c>/competitors`.

## 0.3.1

- Resolve Google redirects: an item is matched to its own place (its Google Maps id), never by its position; every item
  of one result gets the answer; an item its finished batch never named comes in again.
- `sdk.nodes.forget_items(node_id, state, reason)`.

## 0.3.0

- `sdk.pipelines.status(pipeline_id)`: every node of a canvas, working or stuck, and why.
- The pipeline nodes worker sends logged errors and failed runs to Sentry when `SENTRY_DSN` is set.
- The `nodes` extra: serper-sdk-python v0.3.0, pamfilico-jobs v0.3.0, sentry-sdk.

## 0.2.0

- A tick may answer `{"switched_off": why}`: the node goes off and its card says why; `sdk.nodes.ran(switch_off=True)`.
  The Serper nodes do it when Serper has no credits left, the AI nodes when OpenAI has none.
- Lead snippet score (`ext:lead_snippet_score`), Score threshold for leads (`ext:score_threshold`) and for raw results
  (`ext:result_score_threshold`); `rules.score`, `rules.data`, `sdk.nodes.score_leads_coming_in`; `sdk.nodes.sort` without
  `otherwise` leaves the rest waiting.
- Competitor snippet score (`ext:competitor_snippet_score`); `sdk.nodes.snippet_scores(signal="competitor_snippet")`.
- `sdk.serper.competitor_places` / `competitor_search` (`save`, `found`), and four nodes for competitor pipelines:
  Search group and Serper, each for places and search (`ext:search_group_competitor_…`, `ext:serper_competitor_…`).
- Pipeline nodes: every spec says its `scope`, the pipelines that offer it (`leads`, `competitors`).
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
