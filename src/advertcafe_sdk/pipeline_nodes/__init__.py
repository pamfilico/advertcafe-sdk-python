"""The external pipeline nodes this SDK ships, and the worker that runs them (worker.py).

    search_group_places.NODE     Search group: places (SDK)   no Serper needed
    serper_places.node(serper)   Serper: places (SDK)         needs serper-sdk-python (extra "nodes")
    search_group_places.node_for("search"), serper_places.node(serper, url, "search")
                                 the same pair for Google Search: Search group: search, Serper: search (2026-12-21)

A new node: copy template_node.py (what advert.cafe already does for you is in its docstring): SPEC and
tick(sdk, node) -> dict, its ExternalNode, and a line in worker.nodes(). One node for several kinds (places, search):
spec_for(kind) / node_for(kind), as search_group_places.py.
"""
