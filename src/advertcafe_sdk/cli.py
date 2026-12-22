"""The `advertcafe` command: the SDK from a shell, with the key from `.advertcaferc` (rc.py).

    advertcafe content pull   [--client <id|name>] [--out content/content.json]
    advertcafe content status [--client <id|name>]
    advertcafe actions list   [--client <id|name>] [--open]
    advertcafe actions check  [--client <id|name>]

Every command also takes --config <rc>, --target <section> and --json (the raw answer instead of lines). Without
--client, the rc's `client_id` is used. Exit codes: 0 done, 1 advert.cafe refused or failed (the reason on stderr),
2 the command line was wrong.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from advertcafe_sdk import __version__
from advertcafe_sdk.client import AdvertcafeApiClient
from advertcafe_sdk.errors import AdvertcafeError

UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
DEFAULT_OUT = "content/content.json"
RUN_STATES = ("new", "fixed", "came_back")


# ---- the command line -------------------------------------------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    # SUPPRESS: an option given before OR after the command is kept, and a default never overwrites it.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", "-c", default=argparse.SUPPRESS, help="the .advertcaferc to read")
    common.add_argument("--target", default=argparse.SUPPRESS, help="its section, when it has several (default)")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print the raw answer")

    top = argparse.ArgumentParser(prog="advertcafe", parents=[common],
                                  description="advert.cafe from a shell: content and SEO actions.")
    top.add_argument("--version", action="version", version=f"advertcafe-sdk-python {__version__}")
    groups = top.add_subparsers(dest="group", required=True, metavar="{content,actions}")

    content = groups.add_parser("content", help="the pages advert.cafe publishes for the client's site")
    content_cmds = content.add_subparsers(dest="command", required=True, metavar="{pull,status}")
    pull = content_cmds.add_parser("pull", parents=[common], help="write everything published into one JSON file")
    pull.add_argument("--client", help="the client's id or name (default: client_id in the rc)")
    pull.add_argument("--out", default=DEFAULT_OUT, help=f"where to write it (default {DEFAULT_OUT})")
    pull.set_defaults(run=content_pull)
    status = content_cmds.add_parser("status", parents=[common], help="each page and its languages")
    status.add_argument("--client", help="the client's id or name (default: client_id in the rc)")
    status.set_defaults(run=content_status)

    actions = groups.add_parser("actions", help="the client's SEO actions")
    action_cmds = actions.add_subparsers(dest="command", required=True, metavar="{list,check}")
    listing = action_cmds.add_parser("list", parents=[common], help="every action, open first")
    listing.add_argument("--client", help="the client's id or name (default: client_id in the rc)")
    listing.add_argument("--open", action="store_true", help="only the open ones")
    listing.set_defaults(run=actions_list)
    check = action_cmds.add_parser("check", parents=[common],
                                   help="what the last audit run found: new, fixed, came back")
    check.add_argument("--client", help="the client's id or name (default: client_id in the rc)")
    check.set_defaults(run=actions_check)
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        sdk = build_client(getattr(args, "config", None), getattr(args, "target", "default"))
        args.run(sdk, args)
    except AdvertcafeError as exc:
        print(f"advertcafe: {exc.message}", file=sys.stderr)
        return 1
    return 0


def build_client(config_path: str | None, target: str) -> AdvertcafeApiClient:
    """The SDK client from the rc (a seam the tests replace)."""
    return AdvertcafeApiClient.from_rc(config_path, target=target)


def resolve_client(sdk: AdvertcafeApiClient, given: str | None) -> str:
    """--client as an id, a client's name or company name (any case), or its website's host; else the rc's."""
    if not given:
        if sdk.client_id:
            return sdk.client_id
        raise AdvertcafeError("no client: pass --client <id|name> or add client_id to .advertcaferc")
    if UUID.match(given):
        return given
    wanted = given.strip().lower()
    clients = sdk.clients.list()
    found = [c for c in clients if wanted in {
        (c.get("name") or "").strip().lower(),
        (c.get("company_name") or "").strip().lower(),
        _host(c.get("website")),
    }]
    if len(found) == 1:
        return str(found[0]["id"])
    names = ", ".join(sorted(c.get("name") or str(c.get("id")) for c in (found or clients)))
    if found:
        raise AdvertcafeError(f"{len(found)} clients match {given!r}: {names}; pass the id")
    raise AdvertcafeError(f"no client matches {given!r} (yours: {names or 'none'})")


def _host(url: str | None) -> str:
    host = re.sub(r"^[a-z]+://", "", (url or "").strip().lower()).split("/")[0]
    return host.removeprefix("www.")


def _json(args) -> bool:
    return getattr(args, "json", False)


def _dump(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _items(answer, key: str) -> list:
    """A list answer, or the list under ``key`` when the server wraps it."""
    if isinstance(answer, dict):
        return answer.get(key) or []
    return answer or []


def _day(value) -> str:
    return (value or "")[:10]


# ---- advertcafe content … ---------------------------------------------------------------------------------------

def content_pull(sdk: AdvertcafeApiClient, args) -> None:
    """Everything published, in one JSON file (the same file a site fetches from the public address)."""
    client = resolve_client(sdk, args.client)
    key = public_key_of(sdk.content.delivery(client=client))
    if not key:
        raise AdvertcafeError("this client has no content address yet: set it up in advert.cafe, Content → Delivery")
    export = sdk.content.export(key)
    if not isinstance(export, dict) or not isinstance(export.get("pages"), list):
        raise AdvertcafeError("advert.cafe answered without a pages list; nothing written")

    out = Path(args.out)
    unchanged = _same_pages(out, export["pages"])
    if not unchanged:
        _write_atomically(out, export)
    locales = Counter(p.get("locale") or "?" for p in export["pages"])
    summary = {
        "out": str(out), "written": not unchanged, "site": export.get("site"),
        "generated_at": export.get("generated_at"), "pages": len({p.get("slug") for p in export["pages"]}),
        "versions": len(export["pages"]), "locales": dict(sorted(locales.items())),
    }
    if _json(args):
        _dump(summary)
        return
    by_locale = ", ".join(f"{loc} {n}" for loc, n in summary["locales"].items()) or "none"
    verb = "unchanged" if unchanged else "wrote"
    print(f"{verb} {out}: {summary['pages']} pages ({by_locale}) from {summary['site'] or '?'}, "
          f"generated {summary['generated_at'] or '?'}")


def public_key_of(delivery: dict | None) -> str | None:
    """The delivery's public key, or the one in its public address (…/public/content/<key>/…)."""
    delivery = delivery or {}
    if delivery.get("public_key"):
        return delivery["public_key"]
    for field in ("public_url", "content_url", "url"):
        match = re.search(r"/public/content/([^/?#]+)", delivery.get(field) or "")
        if match:
            return match.group(1)
    return None


def _same_pages(out: Path, pages: list) -> bool:
    """The file already holds exactly these pages: leave it (and its generated_at) as it is."""
    try:
        return json.loads(out.read_text()).get("pages") == pages
    except (OSError, ValueError, AttributeError):
        return False


def _write_atomically(out: Path, data: dict) -> None:
    """A temp file beside it, then a rename: a failure never leaves half a file where the site reads it."""
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{out.name}.", dir=out.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp, out)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def content_status(sdk: AdvertcafeApiClient, args) -> None:
    """One line per page: slug, kind, and each language's status with its date."""
    client = resolve_client(sdk, args.client)
    pages = _items(sdk.content.pages.list(client=client), "pages")
    if _json(args):
        _dump(pages)
        return
    if not pages:
        print("no pages yet")
        return
    states: Counter = Counter()
    width = max(len(p.get("slug") or "") for p in pages)
    for page in pages:
        cells = []
        for version in page.get("versions") or []:
            status = version.get("status") or "?"
            states[status] += 1
            when = {"published": version.get("published_at"),
                    "scheduled": version.get("publish_at")}.get(status)
            cells.append(f"{version.get('locale')} {status}" + (f" {_day(when)}" if when else ""))
        print(f"{page.get('slug') or '?':<{width}}  {page.get('kind') or '?':<8}  {' · '.join(cells) or 'no languages'}")
    totals = ", ".join(f"{n} {status}" for status, n in sorted(states.items()))
    print(f"{len(pages)} pages; languages: {totals or 'none'}")


# ---- advertcafe actions … ---------------------------------------------------------------------------------------

def actions_list(sdk: AdvertcafeApiClient, args) -> None:
    """Every action, open first then by priority (the server's order)."""
    client = resolve_client(sdk, args.client)
    actions = _items(sdk.seo.actions.list(client=client), "items")
    if args.open:
        actions = [a for a in actions if a.get("status") == "open"]
    if _json(args):
        _dump(actions)
        return
    if not actions:
        print("no open actions" if args.open else "no actions")
        return
    for action in actions:
        print(_action_line(action))
    counts = Counter(a.get("status") or "?" for a in actions)
    print(f"{len(actions)} actions: " + ", ".join(f"{n} {s}" for s, n in sorted(counts.items())))


def _action_line(action: dict) -> str:
    state = (action.get("run_state") or "-").replace("_", " ")
    priority = action.get("priority")
    line = (f"{action.get('status') or '?':<9} {state:<10} {action.get('kind') or '?':<9} "
            f"{'p' + str(priority) if priority is not None else '':>4}  {action.get('title') or ''}")
    return line + (f"  [{action['key']}]" if action.get("key") else "")


def actions_check(sdk: AdvertcafeApiClient, args) -> None:
    """What the last audit run changed: its counts, then the actions it found new, fixed and came back."""
    client = resolve_client(sdk, args.client)
    runs = _items(sdk.seo.audit_runs.list(client=client), "runs")
    if not runs:
        if _json(args):
            _dump({"run": None})
        else:
            print("no audit runs yet: run the advertcafe-seo full-analysis in the app's repo")
        return
    run = runs[0]
    actions = _items(sdk.seo.actions.list(client=client), "items")
    seen = [a for a in actions if str(a.get("last_run_id") or "") == str(run.get("id"))]
    grouped = {state: [a for a in seen if a.get("run_state") == state] for state in RUN_STATES}
    if _json(args):
        _dump({"run": run, **grouped})
        return
    sha = (run.get("commit_sha") or "")[:8]
    print(f"last run {(run.get('created_at') or '?')[:16].replace('T', ' ')} · {run.get('app') or '?'} · "
          f"{run.get('repo') or '?'}" + (f" @ {sha}" if sha else ""))
    counts = run.get("counts") or {}
    print("  " + " · ".join(f"{name.replace('_', ' ')} {counts.get(name, 0)}"
                            for name in ("new", "still_open", "fixed", "came_back", "dismissed")))
    for state in RUN_STATES:
        if grouped[state]:
            print(f"{state.replace('_', ' ')}:")
            for action in grouped[state]:
                print(f"  {action.get('title') or ''}" + (f"  [{action['key']}]" if action.get("key") else ""))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
