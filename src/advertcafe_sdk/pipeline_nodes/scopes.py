"""On which pipelines a node is offered: its spec's "scope", always one of these three.

    LEADS         it takes or gives leads, or it works for leads and competitors have a node of their own for it
    COMPETITORS   it takes or gives competitors, or it works from a competitor's schema or search groups
    COMMON        raw places and search results, before anybody is a lead or a competitor

tests/test_scopes.py holds every node to it.
"""
LEADS = ["leads"]
COMPETITORS = ["competitors"]
COMMON = ["leads", "competitors"]
