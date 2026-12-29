"""Run external pipeline nodes: a node is its SPEC and a ``tick(sdk, node)``; this turns it into what a job runner
calls. advert.cafe decides when a node runs and hands one run per due node to its spec's ``task``, with a token for
that node alone; the runtime opens the SDK with that token, ticks, and reports.

    runtime = NodeRuntime([search_group_places.NODE, serper_places.node(serper)])
    runtime.register(sdk)                 # the types, with an account key (once per deploy)
    runtime.handle(run_input)             # one run: {"client_id", "node_id", "token"} -> what the tick did
    runtime.tasks(jobs)                   # one task per node on a job runner you give it (pamfilico-jobs' `jobs`):
                                          #   jobs.task(spec["task"])(lambda inp, ctx: runtime.handle(inp))

Knows nothing of the job runner's address, keys or lanes: the host process configures its runner (pamfilico-jobs
reads JOBS_API_URL / JOBS_API_KEY itself) and starts its worker. Knows one advert.cafe address: ``api_url``.

    a tick                                        the runtime
    --------------------------------------------  ----------------------------------------------------------------
    returns {"…": …, "again_in": 60}              reports the run; the node runs again in 60 s (more to do)
    returns without again_in                      reports the run; the node runs again at the heartbeat (an hour),
                                                  or sooner when something it reads changes
    returns {"switched_off": "no credits left"}    reports that as the card's error and switches the node off, until a
                                                  person switches it on again (it cannot go on by itself)
    raises                                        reports the error on the node's card, then raises (the run fails)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from advertcafe_sdk import config
from advertcafe_sdk.client import AdvertcafeApiClient

#: Seconds until a node whose run failed runs again
RETRY_IN = 60


@dataclass(frozen=True)
class ExternalNode:
    """``spec``: what advert.cafe draws (key "ext:…", task, inputs, outputs, settings). ``tick(sdk, node) -> dict``:
    one run for one placed node; ``node`` = {id, pipeline_id, type, settings, enabled, lines_in, …}."""
    spec: dict
    tick: Callable[..., dict]

    @property
    def key(self) -> str:
        return self.spec["key"]

    @property
    def task(self) -> str:
        """The name advert.cafe hands this node's runs to: "ext:serper_places" -> core.pipeline.node.ext_serper_places
        (the same rule as core's lib/pipelines/external/spec.task_for)."""
        return self.spec.get("task") or "core.pipeline.node.ext_" + self.key[len("ext:"):]


class NodeRuntime:
    def __init__(self, nodes: list[ExternalNode], api_url: str = config.API_URL):
        self.nodes = {node.key: node for node in nodes}
        self.api_url = api_url

    def register(self, sdk: AdvertcafeApiClient, runner: str | None = None) -> list[str]:
        return sdk.nodes.register([node.spec for node in self.nodes.values()], runner=runner)

    def handle(self, run_input: dict) -> dict:
        """One run of one node. ``run_input``: what advert.cafe's dispatcher put in the run."""
        sdk = AdvertcafeApiClient(run_input["token"], api_url=self.api_url, client_id=run_input["client_id"])
        try:
            node = sdk.nodes.get(run_input["node_id"])
            found = self.nodes.get(node["type"])
            if found is None:
                raise ValueError(f"this runtime has no node {node['type']!r}")
            result = dict(found.tick(sdk, node) or {})
        except Exception as error:
            # Any failure, even reading the node, is reported, and the node tries again soon. Unreported, core held it
            # for its whole lease (15 min); reported without again_in, for the 1 h heartbeat (2026-12-20).
            try:
                sdk.nodes.ran(run_input["node_id"], error=f"{type(error).__name__}: {error}", again_in=RETRY_IN)
            except Exception:  # noqa: BLE001 - core unreachable: its lease runs the node again
                pass
            raise
        again_in = result.pop("again_in", None)
        why_off = result.get("switched_off")
        if why_off:
            sdk.nodes.ran(node["id"], error=why_off, switch_off=True)
            return {**result, "again_in": None}
        sdk.nodes.ran(node["id"], error=None, again_in=again_in)
        return {**result, "again_in": again_in}

    def tasks(self, jobs, timeout: str = "10m") -> list[str]:
        """Declare one task per node on ``jobs`` (pamfilico-jobs' client, or anything with the same ``task``
        decorator). Returns the task names. The host then starts its worker for the tasks' app."""
        names = []
        for node in self.nodes.values():
            jobs.task(node.task, timeout=timeout, retries=0)(self._handler(node.key))
            names.append(node.task)
        return names

    def _handler(self, key: str):
        def run(inp, ctx):
            return self.handle(inp or {})
        run.__name__ = f"run_{key.replace(':', '_')}"
        return run
