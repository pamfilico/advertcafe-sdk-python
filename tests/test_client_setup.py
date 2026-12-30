"""Setting a client up: create it, its brief, branding, logo and what competitor research starts from."""

from fakes import ok, sdk_with

HOME = "/api/v1/clients/client-42"


def sent(session):
    return [(call["method"], call["url"].split("example.test")[-1], call["json"]) for call in session.calls]


def test_a_client_is_created_with_a_website_only_when_it_has_one():
    sdk, session = sdk_with([ok({"id": "a"}), ok({"id": "b"})])
    sdk.clients.create("One", "https://one.test")
    sdk.clients.create("Two")
    assert [call["json"] for call in session.calls] == [{"name": "One", "website": "https://one.test"}, {"name": "Two"}]
    assert all(call["method"] == "POST" and call["url"].endswith("/api/v1/accounts/clients") for call in session.calls)


def test_brief_and_branding_go_to_the_client():
    sdk, session = sdk_with([ok({"filled": 1}), ok({"features": [{"slug": "map"}]}), ok({}), ok({"variables": []})])
    sdk.brief.save({"offer": "x"})
    assert sdk.brief.save_features([{"slug": "map"}]) == [{"slug": "map"}]
    sdk.branding.save({"primary": "#000000"})
    sdk.branding.save_variables({"client.website": "https://one.test"})
    assert [(call["method"], call["url"].split("/api/v1")[-1], call["json"]) for call in session.calls] == [
        ("PUT", "/clients/client-42/campaign-brief", {"data": {"offer": "x"}}),
        ("PUT", "/clients/client-42/campaign-brief/features", {"features": [{"slug": "map"}]}),
        ("PUT", "/clients/client-42/email-branding", {"primary": "#000000"}),
        ("PUT", "/clients/client-42/variables", {"values": {"client.website": "https://one.test"}}),
    ]


def test_a_logo_is_sent_as_a_file_not_as_json(tmp_path):
    sdk, _ = sdk_with([])
    seen = {}

    def request(method, url, files=None, headers=None, timeout=None):
        seen.update(method=method, url=url, name=files["file"][0], bytes=files["file"][1].read(), headers=headers)
        return ok({"logo_url": "x"})

    sdk._transport._session.request = request
    (tmp_path / "logo.png").write_bytes(b"png")
    assert sdk.branding.upload_logo(tmp_path / "logo.png") == {"logo_url": "x"}
    assert (seen["name"], seen["bytes"], seen["headers"]) == ("logo.png", b"png", {"Content-Type": None})


def test_groups_and_competitor_setup():
    sdk, session = sdk_with([ok([{"id": "g"}]), ok({}), ok({"saved": []}), ok({})])
    assert sdk.client_groups.list() == [{"id": "g"}]
    sdk.client_groups.assign("c", None)
    sdk.competitor_setup.save_research({"unit": "tree"})
    sdk.competitor_setup.save_ours({"title": "x"})
    assert session.calls[1]["json"] == {"client_id": "c", "group_id": None}
    assert [call["url"].split("/api/v1")[-1] for call in session.calls[2:]] == [
        "/competitors/clients/client-42/research", "/competitors/clients/client-42/ours"]
