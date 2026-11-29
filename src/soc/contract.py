"""The published HTTP contract: response shapes of the analyst API.

FastAPI turns these (plus the request bodies in api.py) into the OpenAPI document that is
exported to contracts/openapi.json. Outside clients, like the demo harness in
github.com/vihag/temporal-soc-demo, code against that file and nothing else.
Bump CONTRACT_VERSION when a shape changes in a way a client would notice.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from soc.models import ShiftReport, Status

CONTRACT_VERSION = "1.0.0"

BarKind = Literal["workflow", "activity", "failed", "timer", "update", "child", "duplicate"]


class Meta(BaseModel):
    temporal_ui: str
    simulations: list[dict[str, str]]
    roster: list[str]  # analysts on shift, in round-robin order
    worker_in_process: bool  # true: the `worker` chaos target works
    admin: bool  # true: the admin endpoints (seed, alerts, chaos, captions) are on
    contract_version: str = CONTRACT_VERSION


class CaseRow(BaseModel):
    """One row of the case queue (from Visibility: search attributes + memo)."""

    id: str
    alert_id: str = ""
    run_status: str = ""
    started: str = ""
    status: Status | Literal[""] = ""
    assignee: str = ""
    severity: str = ""
    title: str = ""
    host: str = ""


class CaseList(BaseModel):
    query: str  # the Visibility query that produced the rows
    rows: list[CaseRow]


class HistoryBar(BaseModel):
    """One bar of a Workflow's event history: the Workflow itself, an Activity (with retries),
    a timer, an Update, or a child Workflow. Optional keys appear only when they apply."""

    model_config = ConfigDict(extra="allow")
    kind: BarKind
    label: str
    start: str
    end: str | None = None
    name: str | None = None  # Activity type, e.g. llm_create
    attempt: int | None = None  # > 1 means earlier attempts failed
    failed_until: str | None = None
    retrying: bool | None = None  # a retry is in progress right now
    fired: bool | None = None  # timers: true if the timer fired (was not cancelled)
    error: str | None = None
    input: Any = None
    result: Any = None


class History(BaseModel):
    bars: list[HistoryBar]
    running: bool
    now: str


class Intake(BaseModel):
    id: str
    stats: dict[str, Any]  # IntakeState: started, duplicates, next_analyst, recent[]
    queue_depth: int | None
    queue_down: bool


class Report(BaseModel):
    schedule_id: str
    every_h: float
    runs: int
    next: list[str]
    latest: ShiftReport | None


class Accepted(BaseModel):
    accepted: bool


class Message(BaseModel):
    message: str


class Pushed(BaseModel):
    pushed: int


class CaseRef(BaseModel):
    id: str


class AlertRef(BaseModel):
    case_id: str


class Caption(BaseModel):
    text: str = ""
    step: int = 0
    total: int = 0
    at: str = ""
