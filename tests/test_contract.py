"""The published contract: contracts/openapi.json matches the code, and the admin API is opt-in.
If the first test fails, run: uv run python scripts/export_openapi.py (and bump CONTRACT_VERSION
in src/soc/contract.py when a client would notice the change)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import httpx

from soc import api
from soc.models import Status

ROOT = Path(__file__).parents[1]


def _exporter():
    spec = importlib.util.spec_from_file_location("export", ROOT / "scripts" / "export_openapi.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_openapi_contract_is_up_to_date():
    exported = (ROOT / "contracts" / "openapi.json").read_text()
    assert exported == _exporter().render(), "run scripts/export_openapi.py"


def test_contract_publishes_the_case_status_enum():
    schemas = api.app.openapi()["components"]["schemas"]
    assert schemas["Status"]["enum"] == [s.value for s in Status]


async def test_admin_routes_are_off_without_soc_admin(monkeypatch):
    monkeypatch.delenv("SOC_ADMIN", raising=False)
    transport = httpx.ASGITransport(app=api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as http:
        for path, body in [
            ("/api/seed", {}),
            ("/api/alerts", {"alert_id": "X"}),
            ("/api/chaos", {"target": "grok"}),
            ("/api/caption", {"text": "hi"}),
        ]:
            response = await http.post(path, json=body)
            assert response.status_code == 403, path
            assert "SOC_ADMIN" in response.json()["detail"]
