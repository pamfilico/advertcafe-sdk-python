"""`.advertcaferc`: where the key is found, and which value wins."""

from __future__ import annotations

import pytest

from advertcafe_sdk import API_URL, AdvertcafeApiClient, AdvertcafeError, rc


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    """No rc and no ADVERTCAFE_* from the machine running the tests: an empty home and working folder."""
    for name in ("ADVERTCAFE_CONFIG", "ADVERTCAFE_API_KEY", "ADVERTCAFE_API_URL", "ADVERTCAFE_CLIENT_ID"):
        monkeypatch.delenv(name, raising=False)
    home, work = tmp_path / "home", tmp_path / "work"
    home.mkdir()
    work.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(work)
    return home, work


def test_bare_key_value_lines_are_enough(clean):
    _, work = clean
    (work / ".advertcaferc").write_text("api_url: http://api.example.test\napi_key: key-123\n")
    values = rc.load()
    assert (values["api_key"], values["api_url"], values["client_id"]) == ("key-123", "http://api.example.test", None)
    assert values["path"] == str(work / ".advertcaferc")


def test_the_working_folder_wins_over_home(clean):
    home, work = clean
    (home / ".advertcaferc").write_text("api_key = from-home\n")
    assert rc.load()["api_key"] == "from-home"
    (work / ".advertcaferc").write_text("api_key = from-here\n")
    assert rc.load()["api_key"] == "from-here"


def test_a_given_path_and_the_config_variable_come_first(clean, monkeypatch, tmp_path):
    _, work = clean
    (work / ".advertcaferc").write_text("api_key = from-here\n")
    other = tmp_path / "other.rc"
    other.write_text("api_key = from-variable\n")
    monkeypatch.setenv("ADVERTCAFE_CONFIG", str(other))
    assert rc.load()["api_key"] == "from-variable"
    given = tmp_path / "given.rc"
    given.write_text("api_key = given\n")
    assert rc.load(str(given))["api_key"] == "given"


def test_a_given_path_that_does_not_exist_is_an_error(clean, tmp_path):
    with pytest.raises(AdvertcafeError) as excinfo:
        rc.load(str(tmp_path / "missing.rc"))
    assert "missing.rc" in excinfo.value.message


def test_sections_default_or_target(clean):
    _, work = clean
    (work / ".advertcaferc").write_text("[default]\napi_key = prod-key\n\n[local]\napi_key = local-key\n"
                                        "api_url = http://api.example.test\nclient_id = client-42\n")
    assert rc.load()["api_key"] == "prod-key"
    assert rc.load(target="local")["client_id"] == "client-42"
    with pytest.raises(AdvertcafeError):
        rc.load(target="staging")


def test_quotes_are_stripped_and_the_environment_wins(clean, monkeypatch):
    _, work = clean
    (work / ".advertcaferc").write_text("api_key: 'key-123'\nclient_id: \"client-1\"\n")
    assert rc.load()["client_id"] == "client-1"
    monkeypatch.setenv("ADVERTCAFE_CLIENT_ID", "client-2")
    values = rc.load()
    assert (values["api_key"], values["client_id"]) == ("key-123", "client-2")


def test_a_broken_file_names_the_file_not_its_contents(clean):
    _, work = clean
    (work / ".advertcaferc").write_text("[default]\napi_key = secret-value\napi_key = again\n")
    with pytest.raises(AdvertcafeError) as excinfo:
        rc.load()
    assert "secret-value" not in excinfo.value.message


def test_from_rc_builds_the_client(clean):
    _, work = clean
    (work / ".advertcaferc").write_text("api_key: key-123\nclient_id: client-42\n")
    sdk = AdvertcafeApiClient.from_rc()
    assert (sdk.api_url, sdk.client_id) == (API_URL, "client-42")
    assert sdk.seo.actions._default_client == "client-42"


def test_from_rc_without_a_key_says_where_to_put_it(clean):
    with pytest.raises(AdvertcafeError) as excinfo:
        AdvertcafeApiClient.from_rc()
    assert "api_key" in excinfo.value.message
