"""What a node is about: its spec's "category", always one of these. The toolbox puts it under that heading.

    SEARCH        search groups and the searches at Serper
    RESULTS       raw places and search results: deduped, cleaned, sorted by what their link is
    LEADS         makes, marks or removes leads
    COMPETITORS   makes or marks competitors
    WEBSITE       scrapes a website, or reads something of it no category below is about
    CONTACTS      emails, phones and social profiles
    SCORES        gives a score, or sorts by one
    FEATURES      what products do: read, normalized, compared, classified
    PRICING       what products cost

The headings and their order are advert.cafe's: lib/pipelines/external/categories.py. tests/test_scopes.py holds every
node to one.
"""
SEARCH = "search"
RESULTS = "results"
LEADS = "leads"
COMPETITORS = "competitors"
WEBSITE = "website"
CONTACTS = "contacts"
SCORES = "scores"
FEATURES = "features"
PRICING = "pricing"
ALL = (SEARCH, RESULTS, LEADS, COMPETITORS, WEBSITE, CONTACTS, SCORES, FEATURES, PRICING)
