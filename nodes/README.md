# Pipeline nodes

Pipeline nodes whose work runs outside advert.cafe and talks to it only through this SDK. advert.cafe draws them in
the canvas toolbox under the heading of their `category`, connects them, counts their outputs, and decides when each one runs. The code
lives in `src/advertcafe_sdk/pipeline_nodes/`.

| node | key | takes in | gives | spends |
|---|---|---|---|---|
| Search group: places (SDK) | `ext:search_group_places` | nothing: Country + Search group settings | search terms: "to run", "completed" | nothing |
| Serper: places (SDK) | `ext:serper_places` | search terms | items: every place found, and one per place (distinct) | Serper credits (asks first) |

## How a node runs

```
advert.cafe                                   jobs (pamfilico-jobs)            this worker
-----------                                   ---------------------            -----------
a node is due (settings, switch, a line,
its input changed, or its "again in")
core.pipeline.dispatch_external (each minute)
  takes the due nodes (SKIP LOCKED)  ──run──▶ core.pipeline.node.ext_<key>  ──▶ NodeRuntime.handle(input)
  one run each, with a token for                                               SDK opened with the token,
  that client and that node (15 min)                                           tick(sdk, node), then
                                    ◀──────────────── /api/v1/sdk ──────────── sdk.nodes.ran(again_in)
```

The worker holds no advert.cafe key: each run brings its own token, good for one node. It knows no jobs internals
either: pamfilico-jobs reads `JOBS_API_URL` / `JOBS_API_KEY` from the environment of the process.

## A new node

A module in `pipeline_nodes/` with:

- `SPEC`: the key (`ext:<lowercase_name>`), title, scope, category, inputs, outputs, settings (see core's
  `lib/pipelines/external/spec.py`);
- `tick(sdk, node) -> dict`: one run for one placed node. Return `"again_in": <seconds>` when there is more to do;
  leave it out and it runs again in an hour, or as soon as its input changes;
- `NODE = ExternalNode(SPEC, tick)`, and a line in `worker.nodes()`.

## Run the worker

```bash
pip install -e ".[nodes]"                          # the SDK + serper-sdk-python + pamfilico-jobs
python -m advertcafe_sdk.pipeline_nodes.worker     # env: see the top of pipeline_nodes/worker.py
```

In advert.cafe's local suite it is the `pipeline-nodes-worker` service (`devops/suite/compose/dev.yml`), with this
repo mounted.
