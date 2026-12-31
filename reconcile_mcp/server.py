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

"""Model Context Protocol (MCP) server for ISO 20022 reconciliation.

This server matches *expected* payments (typically from ``pain.001`` credit
transfers) against *observed* booked entries (typically from a ``camt.053``
statement) and returns an explainable reconciliation report: exact matches,
short/over payments, split settlements (one-to-many), batch credits
(many-to-one) and the residual unmatched items on each side.

Every tool is a thin, typed wrapper over :mod:`reconcile_mcp.engine` (the pure
matching core), :mod:`reconcile_mcp.adapters` (bridges from the rest of the
ISO 20022 suite) and :mod:`reconcile_mcp.sandbox` (deterministic test-mode
fixtures). Tools return JSON-serializable data; on a :class:`ValueError` they
return an ``{"error": ...}`` payload rather than raising.

Launching the server:
    * As a console script::

        reconcile-mcp

    * In an MCP client config (e.g. Claude Desktop)::

        {
          "mcpServers": {
            "reconcile": {
              "command": "reconcile-mcp"
            }
          }
        }

stdio by default; ``--transport streamable-http`` or ``--transport sse``
listens on ``--host``/``--port`` instead. See :mod:`reconcile_mcp._cli`.
"""

import argparse
import json
from typing import Annotated

from pydantic import Field

from reconcile_mcp import __version__, _cli, sandbox

# The server object and the tools live in their own modules; importing
# them registers every tool, in this order, on the one server. Each name
# is re-exported so ``reconcile_mcp.server`` stays the import surface.
from reconcile_mcp._app import _OPTIONS_DESC as _OPTIONS_DESC
from reconcile_mcp._app import _PURE_READ as _PURE_READ
from reconcile_mcp._app import _RECORD_DESC as _RECORD_DESC
from reconcile_mcp._app import server as server
from reconcile_mcp._tools_core import explain_match as explain_match
from reconcile_mcp._tools_core import normalize_camt053 as normalize_camt053
from reconcile_mcp._tools_core import normalize_pain001 as normalize_pain001
from reconcile_mcp._tools_core import reconcile as reconcile
from reconcile_mcp._tools_sandbox import (
    list_sandbox_scenarios as list_sandbox_scenarios,
)
from reconcile_mcp._tools_sandbox import (
    load_sandbox_scenario as load_sandbox_scenario,
)
from reconcile_mcp._tools_sandbox import (
    run_sandbox_scenario as run_sandbox_scenario,
)
from reconcile_mcp._tools_tier2 import (
    match_amounts_with_fx_drift as match_amounts_with_fx_drift,
)
from reconcile_mcp._tools_tier2 import (
    match_names_probabilistic as match_names_probabilistic,
)
from reconcile_mcp._tools_tier2 import (
    reconcile_many_to_many as reconcile_many_to_many,
)


@server.prompt(
    title="Reconciliation workflow",
    description=(
        "Step-by-step guidance for driving an end-to-end ISO 20022 "
        "reconciliation with these tools, from raw pain.001/camt.053 through "
        "to an explained match report."
    ),
)
def reconcile_workflow(
    scenario: Annotated[
        str,
        Field(
            description=(
                "Optional sandbox scenario name (e.g. 'clean_match') to walk "
                "through concretely; leave blank for the general workflow."
            )
        ),
    ] = "",
) -> str:
    """Return prose teaching the normalize -> reconcile -> explain workflow."""
    steps = (
        "How to reconcile with this server:\n"
        "1. Normalize your inputs to canonical records. Pass parsed pain.001 "
        "instructions through `normalize_pain001` to get the `expected` list, "
        "and parsed camt.053 entries through `normalize_camt053` to get the "
        "`observed` list. Each canonical record needs an 'id' and 'amount', "
        "plus optional 'currency', 'date', 'counterparty' and 'reference'.\n"
        "2. Reconcile. Call `reconcile` with those `expected` and `observed` "
        "lists (and an optional tuning `options` object) to get exact "
        "matches, short/over payments, split settlements (one-to-many), batch "
        "credits (many-to-one) and the unmatched residuals on each side.\n"
        "3. Explain. For any pair you want to understand or tune, call "
        "`explain_match` on that single expected/observed pair to break down "
        "the reference, amount, date and name signals behind its score."
    )
    if scenario:
        return (
            steps + "\n\nTo see it end-to-end with zero real data, call "
            f"`run_sandbox_scenario` with name={scenario!r}; use "
            "`load_sandbox_scenario` first if you want to inspect or edit its "
            "expected/observed inputs before reconciling."
        )
    return (
        steps + "\n\nTo try the flow with zero real data, browse the built-in "
        "fixtures via `list_sandbox_scenarios`, then `run_sandbox_scenario` "
        "(e.g. name='clean_match') for a full explained result in one call."
    )


@server.resource(
    "reconcile://sandbox-scenarios",
    title="Sandbox scenarios",
    description=(
        "The catalogue of built-in sandbox scenarios and magic references, "
        "as JSON -- the resource form of `list_sandbox_scenarios`."
    ),
    mime_type="application/json",
)
def sandbox_scenarios_resource() -> str:
    """Serialize the sandbox scenario catalogue and magic references."""
    return json.dumps(
        {
            "scenarios": sandbox.list_scenarios(),
            "magic_references": sandbox.MAGIC_REFERENCES,
        }
    )


@server.resource(
    "reconcile://sandbox/{scenario_id}",
    title="Sandbox scenario",
    description=(
        "One named sandbox scenario's expected/observed inputs as JSON -- the "
        "resource form of `load_sandbox_scenario`. Unknown ids return an "
        "'error' payload."
    ),
    mime_type="application/json",
)
def sandbox_scenario_resource(
    scenario_id: Annotated[
        str, Field(description="Scenario name, e.g. 'clean_match'.")
    ],
) -> str:
    """Serialize one sandbox scenario's expected and observed record lists."""
    try:
        return json.dumps(sandbox.load_scenario(scenario_id))
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def build_parser() -> argparse.ArgumentParser:
    """The command line of ``reconcile-mcp``; ``make man`` reads it."""
    return _cli.build_parser("reconcile-mcp", __version__)


def main(argv: list[str] | None = None) -> None:
    """Run the reconcile MCP server (the ``reconcile-mcp`` entry point).

    stdio by default; ``--transport streamable-http`` or ``--transport sse``
    listens on ``--host``/``--port`` instead. See :mod:`reconcile_mcp._cli`.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv[1:]``.
    """
    _cli.serve(server, argv, "reconcile-mcp", __version__)


if __name__ == "__main__":
    main()
