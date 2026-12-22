"""The `advertcafe` command: which calls each command makes, what it prints, what it writes. No network."""

from __future__ import annotations

import json

import pytest

from advertcafe_sdk import cli

from fakes import FakeResponse, ok, sdk_with

API = "https://api.example.test/api/v1"
CLIENT = "8bd2c4dc-48ad-4483-9199-081a5ed98655"

PAGE_EN = {"site": "https://example.test", "slug": "booking-software", "locale": "en", "title": "Booking software",
           "blocks": [{"type": "paragraph", "content": []}], "tracking": {"content": {"page_id": "p-1"}}}
PAGE_EL = {**PAGE_EN, "locale": "el"}
EXPORT = {"site": "https://example.test", "generated_at": "2027-01-12T07:00:00Z", "pages": [PAGE_EN, PAGE_EL]}


def run(monkeypatch, responses, argv, *, client_id="client-42"):
    """Runs the command against queued answers; returns (exit code, session)."""
    sdk, session = sdk_with(responses, client_id=client_id)
    monkeypatch.setattr(cli, "build_client", lambda config_path, target: sdk)
    return cli.main(argv), session


def urls(session):
    return [c["url"] for c in session.calls]


# ---- content pull ---------------------------------------------------------------------------------------------

def test_pull_finds_the_public_key_and_writes_the_export(monkeypatch, tmp_path, capsys):
    out = tmp_path / "content" / "content.json"
    code, session = run(monkeypatch, [ok({"public_key": "pk-1"}), ok(EXPORT)],
                        ["content", "pull", "--out", str(out)])
    assert code == 0
    assert urls(session) == [f"{API}/content/client/client-42/delivery", f"{API}/public/content/pk-1/content.json"]
    assert json.loads(out.read_text()) == EXPORT
    assert capsys.readouterr().out == (f"wrote {out}: 1 pages (el 1, en 1) from https://example.test, "
                                       f"generated 2027-01-12T07:00:00Z\n")


def test_pull_leaves_the_file_alone_when_no_page_changed(monkeypatch, tmp_path, capsys):
    out = tmp_path / "content.json"
    out.write_text(json.dumps({**EXPORT, "generated_at": "2027-01-01T00:00:00Z"}))
    code, _ = run(monkeypatch, [ok({"public_key": "pk-1"}), ok(EXPORT)], ["content", "pull", "--out", str(out)])
    assert code == 0
    assert json.loads(out.read_text())["generated_at"] == "2027-01-01T00:00:00Z"
    assert capsys.readouterr().out.startswith(f"unchanged {out}")


def test_pull_reads_the_key_from_the_public_address_and_json_prints_a_summary(monkeypatch, tmp_path, capsys):
    out = tmp_path / "c.json"
    delivery = {"public_url": "https://api.example.test/api/v1/public/content/pk-9/content.json"}
    code, session = run(monkeypatch, [ok(delivery), ok(EXPORT)], ["--json", "content", "pull", "--out", str(out)])
    assert code == 0
    assert urls(session)[1] == f"{API}/public/content/pk-9/content.json"
    summary = json.loads(capsys.readouterr().out)
    assert (summary["pages"], summary["versions"], summary["locales"]) == (1, 2, {"el": 1, "en": 1})


def test_pull_without_a_content_address_writes_nothing(monkeypatch, tmp_path, capsys):
    out = tmp_path / "c.json"
    code, _ = run(monkeypatch, [ok({"public_key": None})], ["content", "pull", "--out", str(out)])
    assert code == 1
    assert not out.exists()
    assert "Content → Delivery" in capsys.readouterr().err


def test_pull_keeps_the_old_file_when_the_answer_has_no_pages(monkeypatch, tmp_path):
    out = tmp_path / "c.json"
    out.write_text('{"pages": []}')
    code, _ = run(monkeypatch, [ok({"public_key": "pk-1"}), ok({"site": "x"})], ["content", "pull", "--out", str(out)])
    assert code == 1
    assert out.read_text() == '{"pages": []}'


# ---- --client --------------------------------------------------------------------------------------------------

def test_a_client_id_is_used_as_given(monkeypatch, tmp_path):
    code, session = run(monkeypatch, [ok({"public_key": "pk-1"}), ok(EXPORT)],
                        ["content", "pull", "--client", CLIENT, "--out", str(tmp_path / "c.json")])
    assert code == 0
    assert urls(session)[0] == f"{API}/content/client/{CLIENT}/delivery"


def test_a_client_name_or_website_is_looked_up(monkeypatch):
    clients = [{"id": "c-1", "name": "Acme", "company_name": "Acme Ltd", "website": "https://www.acme.test/"},
               {"id": "c-2", "name": "Other", "website": None}]
    for given in ("acme", "Acme Ltd", "acme.test"):
        code, session = run(monkeypatch, [ok(clients), ok([])], ["actions", "list", "--client", given])
        assert code == 0
        assert session.calls[0]["url"] == f"{API}/accounts/clients"
        assert session.calls[1]["url"] == f"{API}/seo/client/c-1/suggestions"


def test_an_unknown_or_ambiguous_client_is_an_error(monkeypatch, capsys):
    clients = [{"id": "c-1", "name": "Acme"}, {"id": "c-2", "name": "acme"}]
    code, _ = run(monkeypatch, [ok(clients)], ["actions", "list", "--client", "nobody"])
    assert code == 1
    assert "no client matches 'nobody'" in capsys.readouterr().err
    code, _ = run(monkeypatch, [ok(clients)], ["actions", "list", "--client", "acme"])
    assert code == 1
    assert "2 clients match" in capsys.readouterr().err


def test_no_client_at_all_says_how_to_give_one(monkeypatch, capsys):
    code, session = run(monkeypatch, [], ["actions", "list"], client_id=None)
    assert code == 1
    assert session.calls == []
    assert "--client" in capsys.readouterr().err


# ---- content status --------------------------------------------------------------------------------------------

def test_status_prints_each_page_and_its_languages(monkeypatch, capsys):
    pages = [
        {"id": "p-1", "slug": "booking-software", "kind": "post", "versions": [
            {"locale": "en", "status": "published", "published_at": "2027-01-12T07:00:00Z"},
            {"locale": "el", "status": "scheduled", "publish_at": "2027-02-01T07:00:00Z"}]},
        {"id": "p-2", "slug": "faq", "kind": "faq", "versions": [{"locale": "en", "status": "draft"}]},
    ]
    code, session = run(monkeypatch, [ok(pages)], ["content", "status"])
    assert code == 0
    assert urls(session) == [f"{API}/content/client/client-42/pages"]
    assert capsys.readouterr().out.splitlines() == [
        "booking-software  post      en published 2027-01-12 · el scheduled 2027-02-01",
        "faq               faq       en draft",
        "2 pages; languages: 1 draft, 1 published, 1 scheduled",
    ]


def test_status_with_no_pages(monkeypatch, capsys):
    code, _ = run(monkeypatch, [ok({"pages": []})], ["content", "status"])
    assert (code, capsys.readouterr().out) == (0, "no pages yet\n")


# ---- actions list / check --------------------------------------------------------------------------------------

ACTIONS = [
    {"id": "s-1", "key": "PAGE-01:booking software:en", "kind": "write", "title": "Write a page about booking software",
     "priority": 40, "status": "open", "run_state": "new", "last_run_id": "run-2"},
    {"id": "s-2", "key": "SHARE-03:/en/pricing", "kind": "technical", "title": "The pricing page has no share image",
     "priority": 30, "status": "open", "run_state": "came_back", "last_run_id": "run-2"},
    {"id": "s-3", "key": "HOME-02", "kind": "technical", "title": "One H1 on the homepage",
     "priority": 20, "status": "done", "run_state": "fixed", "last_run_id": "run-2"},
    {"id": "s-4", "key": None, "kind": "listing", "title": "Get listed on example.test",
     "priority": None, "status": "dismissed", "run_state": None, "last_run_id": None},
    {"id": "s-5", "key": "META-10:/", "kind": "technical", "title": "An older one",
     "priority": 50, "status": "done", "run_state": "fixed", "last_run_id": "run-1"},
]


def test_actions_list_prints_every_action(monkeypatch, capsys):
    code, session = run(monkeypatch, [ok(ACTIONS)], ["actions", "list"])
    assert code == 0
    assert urls(session) == [f"{API}/seo/client/client-42/suggestions"]
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == ("open      new        write      p40  Write a page about booking software"
                        "  [PAGE-01:booking software:en]")
    assert lines[3] == "dismissed -          listing         Get listed on example.test"
    assert lines[-1] == "5 actions: 1 dismissed, 2 done, 2 open"


def test_actions_list_open_only_and_json(monkeypatch, capsys):
    code, _ = run(monkeypatch, [ok(ACTIONS)], ["actions", "list", "--open", "--json"])
    assert code == 0
    assert [a["id"] for a in json.loads(capsys.readouterr().out)] == ["s-1", "s-2"]


def test_actions_check_prints_what_the_last_run_changed(monkeypatch, capsys):
    runs = [{"id": "run-2", "created_at": "2027-01-12T08:00:00Z", "app": "web", "repo": "acme/site",
             "commit_sha": "8fab564d0011", "counts": {"new": 1, "still_open": 21, "fixed": 1, "came_back": 1,
                                                      "dismissed": 2}},
            {"id": "run-1", "created_at": "2027-01-05T08:00:00Z"}]
    code, session = run(monkeypatch, [ok(runs), ok(ACTIONS)], ["actions", "check"])
    assert code == 0
    assert urls(session) == [f"{API}/seo/client/client-42/audit-runs", f"{API}/seo/client/client-42/suggestions"]
    assert capsys.readouterr().out.splitlines() == [
        "last run 2027-01-12 08:00 · web · acme/site @ 8fab564d",
        "  new 1 · still open 21 · fixed 1 · came back 1 · dismissed 2",
        "new:",
        "  Write a page about booking software  [PAGE-01:booking software:en]",
        "fixed:",
        "  One H1 on the homepage  [HOME-02]",
        "came back:",
        "  The pricing page has no share image  [SHARE-03:/en/pricing]",
    ]


def test_actions_check_with_no_runs_yet(monkeypatch, capsys):
    code, session = run(monkeypatch, [ok([])], ["actions", "check"])
    assert code == 0
    assert len(session.calls) == 1
    assert capsys.readouterr().out.startswith("no audit runs yet")


def test_a_refused_key_exits_1_with_the_reason(monkeypatch, capsys):
    code, _ = run(monkeypatch, [FakeResponse(401, {"error": True, "ui_message": "Unauthorized"})],
                  ["actions", "list"])
    assert code == 1
    assert capsys.readouterr().err == "advertcafe: Unauthorized\n"


def test_options_go_before_or_after_the_command(monkeypatch):
    seen = {}

    def fake_build(config_path, target):
        seen.update(config=config_path, target=target)
        return sdk_with([ok([])])[0]

    monkeypatch.setattr(cli, "build_client", fake_build)
    assert cli.main(["--config", "a.rc", "actions", "list", "--target", "local"]) == 0
    assert seen == {"config": "a.rc", "target": "local"}


def test_a_wrong_command_line_exits_2():
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["content", "publish"])
    assert excinfo.value.code == 2
