# The published API

The analyst API is this app's only public contract. The console UI uses it, and so does the
black-box demo director in [vihag/temporal-soc-demo](https://github.com/vihag/temporal-soc-demo),
which never imports `soc` and never talks to Temporal.

- **Machine-readable**: [`contracts/openapi.json`](../contracts/openapi.json) (OpenAPI 3, exported
  from the code; `info.version` is the contract version). A live app serves the same document at
  `GET /openapi.json` and interactive docs at `/docs`.
- **Source of truth**: routes in `src/soc/api.py`, response shapes in `src/soc/contract.py`.
- **Kept honest**: `tests/test_contract.py` fails if the exported file and the code disagree.
  After an API change run `make contract` and commit the diff. Bump `CONTRACT_VERSION` when a
  client would notice. Clients pin a copy and fail loudly on drift.

## Case routes (always on)

| Method and path | What it does | Temporal underneath |
| --- | --- | --- |
| `GET /api/meta` | Roster (round-robin order), Temporal UI link, self-demo list, `worker_in_process`, `admin`, `contract_version` | — |
| `GET /api/cases?status=&assignee=` | The case queue: `{query, rows[]}` | One Visibility list query on `CaseStatus` / `Assignee` |
| `POST /api/cases {scenario}` | Start a case from a recorded scenario | Start Workflow `case-{alert_id}` |
| `GET /api/cases/{id}` | The whole case (`Case`) plus `approval_pending`. 404 until the case exists | Queries `get_case`, `approval_pending` |
| `POST /api/cases/{id}/decide {analyst_id, decision, rationale}` | Approve / reject the proposed disposition | Update `decide` |
| `POST /api/cases/{id}/reassign {analyst_id, to_analyst, reason}` | Hand the case to another analyst | Update `reassign` |
| `POST /api/cases/{id}/park {analyst_id, seconds, reason}` | Park on a durable timer | Update `park` |
| `POST /api/cases/{id}/unpark {analyst_id}` | Resume a parked case | Update `unpark` |
| `POST /api/cases/{id}/ask {analyst_id, question}` | Ask an agent; returns `{accepted: true}`, the answer lands in `questions[]` | Update `ask` → child Workflow |
| `GET /api/cases/{id}/history` | Event history as bars: `{bars[], running, now}` | Workflow history + pending Activities |
| `GET /api/intake` | Intake counters and queue depth | Query `stats` on `alert-intake` |
| `GET /api/report` / `POST /api/report` | Shift report Schedule: latest run, next run / *Run now* | Schedule describe / trigger |
| `GET /api/caption` | The current presenter caption (the UI banner) | — |
| `POST /api/demo/{name}` | Start a self-demo scenario (the console's *Self demo* tab) | Start Workflow (terminates an older run) |
| `GET /api/source/{module}` | The running source of `workflow`, `activities`, `intake` | — |
| `POST /codec/{encode,decode}` | Codec server for the Temporal UI (needs `SOC_CODEC_KEY`) | Payload codec |

**Errors**: an analyst action the Workflow refuses (the Update validator said no, or the case is
closed) is **409** with `{"detail": "..."}`, and nothing is recorded in history. Unknown case: 404.

**Case status** (`Status` in the OpenAPI schemas): `NEW`, `ASSIGNED`, `TRIAGED`, `INVESTIGATING`,
`DISPOSITION_PROPOSED`, `ESCALATED`, `PARKED`, `APPROVED`, `REJECTED`, `SUBMITTED`,
`AUTO_RESOLVED`, `NEEDS_REVIEW`. Only the case Workflow changes it.

**History bars**: `kind` is one of `workflow`, `activity`, `failed`, `timer`, `update`, `child`,
`duplicate`. Optional keys appear only when they apply: `attempt` (> 1 means earlier attempts
failed), `failed_until`, `retrying`, `error`, `fired` (timers), `name` (Activity type), `input`,
`result`, `child_id`.

## Admin routes (tag `admin`, off unless `SOC_ADMIN=1`)

Demo and test hooks. Without `SOC_ADMIN=1` each answers **403**. `make api` and `compose.yml`
turn them on; `make cloud` does not.

| Method and path | What it does |
| --- | --- |
| `POST /api/seed {prefix}` | Push 8 alerts: `{prefix}-1001` … `1007`, then `1001` again (a duplicate). Scenarios: 1001 credential dumping (approve), 1002 / 1007 benign (auto-resolved), 1003 impossible travel (ask, park), 1004 flaky Splunk + lost SOAR reply (exactly-once), 1005 low-confidence triage (needs review), 1006 USB exfiltration (reassign) |
| `POST /api/alerts {alert_id, scenario, approval_timeout_s}` | Put one alert on the queue, like a SIEM would. Intake opens `case-{alert_id}` |
| `POST /api/chaos {target, seconds, code}` | Break something: `queue`, `splunk`, `grok`, `soar` return `code` (503, or 429 for rate limiting) for `seconds`; `worker` stops the in-process worker (409 when it runs elsewhere, see `worker_in_process`); `sla` queues an alert with a 20 s approval SLA |
| `POST /api/caption {text, step, total}` | Show a presenter caption as a banner in the console; empty text clears it |

Each mock service also has its own switch, `POST /admin/outage {"seconds": N, "code": 503|429}`
(`services/common.py`); `/api/chaos` is the published way to reach it.
