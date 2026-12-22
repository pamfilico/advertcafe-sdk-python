"""The external pipeline nodes this SDK ships, and the worker that runs them (worker.py).

    search_group_places.NODE     Search group: places (SDK)   no Serper needed
    serper_places.node(serper)   Serper: places (SDK)         needs serper-sdk-python (extra "nodes")
    search_group_places.node_for("search"), serper_places.node(serper, url, "search")
                                 the same pair for Google Search: Search group: search, Serper: search (2026-12-21)
    clean_links.NODE             Clean links (SDK)            sorts results (places or search) by their link's kind
    social_page.NODE             Social page (SDK)            the page each social link (a post too) belongs to
    resolve_redirects.node(crawl) Resolve Google redirects    items in; the real link in place of a redirect in the raw results,
                                 through the crawl service (CRAWL_SERVICE_URL / _API_KEY)

A new node: copy template_node.py (what advert.cafe already does for you is in its docstring): SPEC and
tick(sdk, node) -> dict, its ExternalNode, and a line in worker.nodes(). One node for several kinds (places, search):
spec_for(kind) / node_for(kind), as search_group_places.py.
"""
