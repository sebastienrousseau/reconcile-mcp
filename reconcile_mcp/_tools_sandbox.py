# Copyright (C) 2023-2026 Sebastien Rousseau.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Sandbox scenario tools: deterministic test-mode fixtures.

Thin wrappers over :mod:`reconcile_mcp.sandbox`, registered on the shared
server.
"""

from typing import Annotated, Any

from pydantic import Field

from reconcile_mcp import engine, sandbox
from reconcile_mcp._app import _OPTIONS_DESC, _PURE_READ, server


@server.tool(
    annotations=_PURE_READ,
    description=(
        "List built-in sandbox reconciliation scenarios and magic references.\n\n"
        "Purpose:\n"
        "Returns the catalog of deterministic test-mode scenarios and synthetic "
        "magic references to demonstrate reconciliation outcomes without production data.\n\n"
        "When to use:\n"
        "- When discovering available test scenarios (e.g. clean_match, month_end, fx_drift).\n"
        "- When testing agent decision-making workflows with zero setup.\n\n"
        "When NOT to use:\n"
        "- Returns static synthetic test fixtures only, not production "
        "reconciliation batches.\n\n"
        "Behavioral transparency:\n"
        "Static catalogue retrieval; read-only and instantaneous."
    ),
)
def list_sandbox_scenarios() -> dict[str, Any]:
    """Return the catalogue of deterministic sandbox scenarios."""
    return {
        "scenarios": sandbox.list_scenarios(),
        "magic_references": sandbox.MAGIC_REFERENCES,
    }


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Load expected and observed record inputs for a named sandbox scenario.\n\n"
        "Purpose:\n"
        "Retrieves the test-mode expected and observed fixture records for a named scenario "
        "so they can be inspected, customized, or passed to reconcile.\n\n"
        "When to use:\n"
        "- When reviewing fixture data prior to executing reconciliation runs.\n"
        "- When creating custom variations of standard reconciliation scenarios.\n\n"
        "When NOT to use:\n"
        "- Returns raw fixture inputs without running matching; use "
        "run_sandbox_scenario to load and reconcile a scenario in one step.\n"
        "- Requires a registered scenario name from "
        "list_sandbox_scenarios.\n\n"
        "Behavioral transparency:\n"
        "Deterministic dictionary lookup; read-only with no side effects."
    ),
)
def load_sandbox_scenario(
    name: Annotated[
        str, Field(description="Scenario name, e.g. 'clean_match'.")
    ],
) -> dict[str, Any]:
    """Return one sandbox scenario's expected and observed record lists."""
    try:
        return sandbox.load_scenario(name)
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Load a named sandbox scenario and immediately return its reconciliation report.\n\n"
        "Purpose:\n"
        "One-call execution that loads built-in fixture records and executes the reconciliation "
        "pipeline, returning a complete explainable match report.\n\n"
        "When to use:\n"
        "- When performing quick verification, smoke tests, or initial agent demonstrations.\n"
        "- When verifying tolerance tuning against standard test cases.\n\n"
        "When NOT to use:\n"
        "- Operates on built-in synthetic fixtures rather than live "
        "production data.\n"
        "- Uses fixed scenario inputs; use reconcile to supply custom "
        "expected and observed records.\n\n"
        "Behavioral transparency:\n"
        "Deterministic, in-memory execution; read-only and idempotent."
    ),
)
def run_sandbox_scenario(
    name: Annotated[
        str, Field(description="Scenario name, e.g. 'month_end'.")
    ],
    options: Annotated[
        dict[str, Any] | None, Field(description=_OPTIONS_DESC)
    ] = None,
) -> dict[str, Any]:
    """Load a sandbox scenario and return its reconciliation report."""
    try:
        scenario = sandbox.load_scenario(name)
        report = engine.reconcile(
            scenario["expected"], scenario["observed"], options
        )
        report["scenario"] = {
            "name": scenario["name"],
            "demonstrates": scenario["demonstrates"],
            "description": scenario["description"],
        }
        return report
    except ValueError as exc:
        return {"error": str(exc)}
