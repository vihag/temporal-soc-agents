"""Write the published API contract, contracts/openapi.json, from the FastAPI app.

Run it after changing a route or a response shape: `uv run python scripts/export_openapi.py`.
tests/test_contract.py fails when the file and the code disagree, so a contract change is always
a visible diff in review. Clients (github.com/vihag/temporal-soc-demo) pin a copy of this file.
"""

from __future__ import annotations

import json
from pathlib import Path

from soc.api import app

OUTPUT = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"


def render() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(render())
    print(f"wrote {OUTPUT.relative_to(OUTPUT.parents[1])}")
