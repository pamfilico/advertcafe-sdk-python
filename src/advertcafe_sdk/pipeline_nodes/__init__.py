"""The external pipeline nodes this SDK ships, and the worker that runs them (worker.py).

    search_group_places.NODE     Search group: places (SDK)   no Serper needed
    serper_places.node(serper)   Serper: places (SDK)         needs serper-sdk-python (extra "nodes")
    search_group_places.node_for("search"), serper_places.node(serper, url, "search")
                                 the same pair for Google Search: Search group: search, Serper: search (2026-12-21)
    search_group_competitors.node_for(kind)   Search group: competitor places / search (SDK)   competitor pipelines only
    serper_competitors.node(serper, url, kind)   Serper: competitor places / search (SDK)   the same; a search with no
                                 country is allowed; saves to the competitor raw results
    competitor_snippet_score.NODE   Competitor snippet score (SDK)   is this Google result a competitor? The client's
                                 competitor schema; competitor pipelines only. Costs AI: off
    clean_links.NODE             Clean links (SDK)            sorts results (places or search) by their link's kind
    social_page.NODE             Social page (SDK)            which platform each social link is on (Facebook, Instagram …)
    social_breakdown.FACEBOOK    Facebook breakdown (SDK)     page / post on a page / no page in the link
    social_breakdown.INSTAGRAM   Instagram breakdown (SDK)    profile / on a profile / post or reel, no profile
    snippet_score.NODE           Snippet score (SDK)          scores items' Google title and snippet with the AI
                                 service (the client's prompt); the score goes on in the item. Costs AI: off
    lead_snippet_score.NODE      Lead snippet score (SDK)     the same for leads: each scored once. Costs AI: off
    score_threshold.LEADS        Score threshold (SDK)        leads sorted by a score they have. Spends nothing
    score_threshold.RESULTS      Result score threshold (SDK) raw results sorted by the score they carry
    create_lead.NODE             Create lead (SDK)            each item becomes a lead (or the live lead it already
                                 was), at "Leads" for the lead nodes. Writes leads: off
    crawl_problems.NODE          Crawl problems                why crawlfast could not get the website, one output per kind
    homepage_score.NODE          Homepage score                each lead sorted by its homepage score; on: unscored sent to AI
    create_competitor.NODE       Create competitor (SDK)      each search result a competitor, one per website
    saved_competitors.NODE      Saved competitors (SDK)      every competitor nobody rejected, those of before too
    competitor_steps.HOMEPAGE, HOMEPAGE_CONTACTS, HOMEPAGE_METADATA, HOMEPAGE_SCORE, SITE, SITE_CONTACTS, SITE_METADATA, SOCIALS, SITE_SOCIALS, ROBOTS, SITEMAPS, SITEMAP_LINKS, FEATURES, PRICING, CONTENT
                                 one step each: scrape the home page, its contacts, score it, scrape every page,
                                 contacts again, features, prices, blog and content; on: done
    mark_competitors.NODE       Mark competitors (SDK)       qualified, candidate or rejected from the homepage score;
                                 a person's decision stands
    ask_homepage.NODE            Ask about the homepage        separate questions per homepage; each answer an output
    extract_from_pages.EMAILS    Extract emails / phones / logos (also .PHONES, .LOGOS, .CMS, .SOCIALS)   saved pages read, no outputs
    free_email.LEADS_NODE        Free email (SDK)             a free mailbox (Gmail, Otenet) or the business's own domain; a
                                 column and a filter on the leads. No AI, costs nothing
    free_email.COMPETITORS_NODE  Competitor free email (SDK)  the same for competitors, from their contacts
    crawled_in_crawlfast.NODE    Crawled already? (crawlfast)  each lead sorted by what crawlfast has of its website:
                                 whole site, homepage, nothing. Reads only: no switch
    scrape_homepage.NODE         Scrape homepage (SDK)        input only: each lead's homepage asked for once, from
                                 crawlfast or the crawl service (advert.cafe asks). Sends traffic: off
    mark_leads.NODE              Mark leads (SDK)             every lead that comes in given the node's status (e.g.
                                 rejected), prospect and above kept; nothing deleted. Writes statuses: off
    remove_leads.NODE            Remove leads (SDK)           every lead that comes in deleted, prospect and above
                                 kept; raw results never touched. Deletes: off
    dedup_places.NODE            Dedup places by cid (SDK)    places in, each place once out (by cid); their dedup keys saved
                                 (cid, website, social page, phone); no lead, no merge
    search_group_deduped_places.NODE   Search group: deduped places (SDK)   a Places group's places, each once
    dedup_search.NODE            Dedup search (SDK)           search results in, nothing out: the key of each link saved
                                 (a site's domain, social account, directory page; a Google redirect waits)
    search_group_deduped_search.NODE   Search group: deduped search (SDK)   a Search group's results, each website once
    country_deduped_results.NODE Country: deduped results (SDK)   a country's places and search results joined on their
                                 website, by output: website, Facebook only, Instagram only, other social, directory,
                                 Maps only
    resolve_redirects.node(crawl) Resolve Google redirects    items in; the real link in place of a redirect in the raw results,
                                 through the crawl service (CRAWL_SERVICE_URL / _API_KEY)

A new node: copy template_node.py (what advert.cafe already does for you is in its docstring): SPEC and
tick(sdk, node) -> dict, its ExternalNode, and a line in worker.nodes(). One node for several kinds (places, search):
spec_for(kind) / node_for(kind), as search_group_places.py.
"""
