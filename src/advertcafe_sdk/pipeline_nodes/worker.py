"""The worker that runs this SDK's pipeline nodes: advert.cafe hands it one run per due node (with a token for that
node), it ticks the node and reports. Many of them may run side by side; each run is one node.

    python -m advertcafe_sdk.pipeline_nodes.worker

    env                       what for
    ------------------------  ------------------------------------------------------------------------------------
    JOBS_API_URL, _KEY        read by pamfilico-jobs itself (the lane the runs come from); this file never reads them
    ADVERTCAFE_API_URL        optional: another advert.cafe, e.g. http://backend:5000 inside the local suite
    ADVERTCAFE_API_KEY        optional: register the node types at start (runs need no key: each brings its token)
    SERPER_SERVICE_API_KEY    Serper: places searches through it (srp_…)
    SERPER_SERVICE_URL        optional: https://api.serper.advert.cafe
    SERPER_CALLBACK_URL       optional: where the service posts when a batch finishes; default: the same advert.cafe
                              (ADVERTCAFE_API_URL + /api/v1/webhooks/serper), never another one
    NODE_WORKER_SLOTS         optional: runs at once (5)
    SENTRY_DSN                optional: logged errors and failed runs go to this Sentry project; empty: off
    SENTRY_ENVIRONMENT        optional: the tag on them ("local")

Needs the "nodes" extra: pip install "advertcafe-sdk-python[nodes] @ git+https://github.com/…".
"""
from __future__ import annotations

import logging
import os
import socket
import time

from advertcafe_sdk import config
from advertcafe_sdk.client import AdvertcafeApiClient
from advertcafe_sdk.node_runtime import ExternalNode, NodeRuntime
from advertcafe_sdk.pipeline_nodes import (ask_homepage, clean_links, extract_from_pages, country_deduped_results, crawl_problems, crawled_in_crawlfast, homepage_score, lead_snippet_score, score_threshold, competitor_steps, market_features, saved_competitors, mark_competitors, create_competitor, create_lead, dedup_places, dedup_search, free_email, link_categories, mark_leads, remove_leads, scrape_homepage,
                                           resolve_redirects, search_group_deduped_places, search_group_deduped_search, competitor_snippet_score, search_group_competitors, search_group_places, serper_competitors, serper_places, social_breakdown,
                                           snippet_score, social_page, source)

#: The jobs app advert.cafe's node tasks belong to (core.pipeline.node.ext_…)
APP = "core"
SERPER_URL = "https://api.serper.advert.cafe"
CRAWL_URL = "https://api.crawl.advert.cafe"


def env(name: str) -> str:
    return os.getenv(name, "").strip()


def nodes(api_url: str) -> list[ExternalNode]:
    from serper_sdk import SerperService

    if not env("SERPER_SERVICE_API_KEY"):
        raise SystemExit("missing environment: SERPER_SERVICE_API_KEY")
    serper = SerperService(env("SERPER_SERVICE_URL") or SERPER_URL, env("SERPER_SERVICE_API_KEY"))
    callback_url = env("SERPER_CALLBACK_URL") or serper_places.callback_url_of(api_url)
    # one pair per kind: Google Places and Google Search
    found = [source.NODE, link_categories.NODE, clean_links.NODE, social_page.NODE, social_breakdown.FACEBOOK,
             social_breakdown.INSTAGRAM, snippet_score.NODE, dedup_places.NODE,
             search_group_deduped_places.NODE, dedup_search.NODE, search_group_deduped_search.NODE,
             country_deduped_results.NODE, create_lead.NODE, mark_leads.NODE, remove_leads.NODE, crawled_in_crawlfast.NODE, crawl_problems.NODE, homepage_score.NODE, ask_homepage.NODE, scrape_homepage.NODE, extract_from_pages.EMAILS, extract_from_pages.PHONES, extract_from_pages.LOGOS, extract_from_pages.CMS, extract_from_pages.SOCIALS, free_email.LEADS_NODE] + [node for kind in ("places", "search")
                            for node in (search_group_places.node_for(kind), serper_places.node(serper, callback_url, kind))]
    found += [saved_competitors.NODE, create_competitor.NODE, mark_competitors.NODE, *competitor_steps.NODES, *market_features.NODES]
    found += [free_email.COMPETITORS_NODE]
    found += [competitor_snippet_score.NODE, lead_snippet_score.NODE, score_threshold.LEADS, score_threshold.RESULTS]
    found += [node for kind in ("places", "search")
              for node in (search_group_competitors.node_for(kind), serper_competitors.node(serper, callback_url, kind))]
    # Resolve Google redirects calls the crawl service: only with its key (CRAWL_SERVICE_URL, CRAWL_SERVICE_API_KEY)
    if env("CRAWL_SERVICE_API_KEY"):
        crawl = resolve_redirects.CrawlService(env("CRAWL_SERVICE_URL") or CRAWL_URL, env("CRAWL_SERVICE_API_KEY"))
        found.append(resolve_redirects.node(crawl))
    # The toolbox lists the nodes of one category in this order: as they follow each other in a pipeline
    for place, node in enumerate(found):
        node.spec["place"] = place
    return found


SAME_ERROR_EVERY = 3600      # seconds
_last_sent: dict[tuple, float] = {}


def once_an_hour(event: dict, hint: dict) -> dict | None:
    """A logged error goes out once an hour per kind: the worker logs through its loop."""
    if not event.get("logger"):
        return event
    kind = (event["logger"], (event.get("logentry") or {}).get("message"))
    if time.monotonic() - _last_sent.get(kind, -SAME_ERROR_EVERY) < SAME_ERROR_EVERY:
        return None
    _last_sent[kind] = time.monotonic()
    return event


def start_sentry() -> bool:
    """False: no SENTRY_DSN, off. Failed runs are sent by pamfilico-jobs itself once Sentry is started."""
    if not env("SENTRY_DSN"):
        return False
    import sentry_sdk
    from sentry_sdk.integrations.logging import LoggingIntegration

    sentry_sdk.init(dsn=env("SENTRY_DSN"), environment=env("SENTRY_ENVIRONMENT") or "local", before_send=once_an_hour,
                    integrations=[LoggingIntegration(event_level=logging.ERROR)], ignore_errors=[KeyboardInterrupt])
    return True


def main() -> None:
    start_sentry()
    from pamfilico_jobs import jobs

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    api_url = env(f"{config.ENV_PREFIX}_API_URL") or config.API_URL
    runtime = NodeRuntime(nodes(api_url), api_url=api_url)
    if env(f"{config.ENV_PREFIX}_API_KEY"):
        registered = runtime.register(AdvertcafeApiClient(env(f"{config.ENV_PREFIX}_API_KEY"), api_url=api_url),
                                      runner=f"advertcafe-sdk-python pipeline_nodes on {socket.gethostname()}")
        logging.info("registered node types: %s", registered)
    logging.info("running tasks: %s", runtime.tasks(jobs))
    jobs.worker(APP, slots=int(env("NODE_WORKER_SLOTS") or 5), name=f"pipeline-nodes@{socket.gethostname()}").start()


if __name__ == "__main__":
    main()
