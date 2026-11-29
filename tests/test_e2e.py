"""End to end over the published HTTP API: a real local Temporal dev server, the console API and
an in-process worker, on wall-clock time. Alerts go in through the queue, intake opens cases, a
worker crash is survived, an analyst approves, and the case reaches SOAR exactly once.

The full presenter runbook (chaos on every dependency, reassign, park, ask, SLA, schedule) is a
separate black-box project that uses only this API: github.com/vihag/temporal-soc-demo."""

from __future__ import annotations

import asyncio
import os
import socket
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from temporalio.testing import WorkflowEnvironment

from soc import api
from soc.settings import Settings
from soc.worker import WorkerSupervisor, bootstrap

LOCAL_CLI = Path.home() / ".temporalio/bin/temporal"  # reuse it if installed; CI downloads


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def _wait_for(http: httpx.AsyncClient, case_id: str, status: str) -> dict[str, Any]:
    for _ in range(180):
        response = await http.get(f"/api/cases/{case_id}")
        if response.status_code == 200 and response.json()["status"] == status:
            return response.json()
        await asyncio.sleep(0.5)
    raise AssertionError(f"{case_id} never reached {status}")


async def test_alert_to_soar_over_the_http_api(settings, monkeypatch):
    monkeypatch.setenv("SOC_ADMIN", "1")
    existing = str(LOCAL_CLI) if LOCAL_CLI.exists() else None
    async with await WorkflowEnvironment.start_local(dev_server_existing_path=existing) as env:
        task_queue = Settings.from_env().task_queue
        api._client, api._supervisor = env.client, WorkerSupervisor(env.client, task_queue)
        api._supervisor.start()
        await bootstrap(env.client, Settings.from_env())  # intake loop, schedule, search attrs
        port = _free_port()
        server = uvicorn.Server(uvicorn.Config(api.app, port=port, log_level="warning"))
        serving = asyncio.create_task(server.serve())
        while not server.started:
            await asyncio.sleep(0.05)
        try:
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=30) as http:
                for alert_id, scenario in [("E2E-1", "auto-fp-01"), ("E2E-2", "hitl-confirm-01")]:
                    body = {"alert_id": alert_id, "scenario": scenario}
                    (await http.post("/api/alerts", json=body)).raise_for_status()
                await _wait_for(http, "case-E2E-1", "AUTO_RESOLVED")
                chaos = await http.post("/api/chaos", json={"target": "worker", "seconds": 3})
                assert chaos.status_code == 200, chaos.text
                case = await _wait_for(http, "case-E2E-2", "DISPOSITION_PROPOSED")
                assert case["approval_pending"] is True
                decision = {"analyst_id": case["assignee"], "decision": "approve"}
                (await http.post("/api/cases/case-E2E-2/decide", json=decision)).raise_for_status()
                case = await _wait_for(http, "case-E2E-2", "SUBMITTED")
                assert case["soar"]["soar_id"]
                rows = (await http.get("/api/cases", params={"status": "SUBMITTED"})).json()
                for _ in range(20):  # Visibility is eventually consistent
                    if any(r["id"] == "case-E2E-2" for r in rows["rows"]):
                        break
                    await asyncio.sleep(0.5)
                    rows = (await http.get("/api/cases", params={"status": "SUBMITTED"})).json()
                assert any(r["id"] == "case-E2E-2" for r in rows["rows"])
                bars = (await http.get("/api/cases/case-E2E-2/history")).json()["bars"]
                assert any(b["kind"] == "update" and b["label"] == "decide(approve)" for b in bars)
        finally:
            server.should_exit = True
            await serving
            await api._supervisor.stop()
            api._client = api._supervisor = None
    assert os.environ["GROK_CLIENT"] == "fixture"  # the whole run used Mock Grok
