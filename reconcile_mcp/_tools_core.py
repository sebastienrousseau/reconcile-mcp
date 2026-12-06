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

"""Reconciliation and normalization tools.

Thin wrappers over :mod:`reconcile_mcp.engine` and
:mod:`reconcile_mcp.adapters`, registered on the shared server.
"""

from typing import Annotated, Any

from pydantic import Field

from reconcile_mcp import adapters, engine
from reconcile_mcp._app import _OPTIONS_DESC, _PURE_READ, _RECORD_DESC, server


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Reconcile expected payments against observed bank-statement entries.\n\n"
        "Purpose:\n"
        "Matches expected payment instructions (e.g. from pain.001) against observed "
        "bank transactions (e.g. from camt.053) and produces an explainable reconciliation "
        "report covering exact matches, short/over adjustments, split settlements "
        "(one-to-many), batch credits (many-to-one), and unmatched residuals.\n\n"
        "When to use:\n"
        "- When performing multi-transaction cash reconciliation between ledgers and statements.\n"
        "- When transparent per-match confidence scores and reason breakdowns are required for audit.\n\n"
        "When NOT to use:\n"
        "- Expects canonical record dicts rather than raw XML; normalize "
        "parsed inputs first with normalize_pain001 or normalize_camt053.\n"
        "- Evaluates full batches rather than single-pair tuning analysis; "
        "use explain_match to inspect one pair.\n"
        "- Runs greedy and bounded matching rather than unconstrained "
        "combinatorial invoice subsets; use reconcile_many_to_many for "
        "subset-sum ILP.\n\n"
        "Behavioral transparency:\n"
        "Pure, deterministic, side-effect-free, read-only calculation without network or disk access."
    ),
)
def reconcile(
    expected: Annotated[list[dict[str, Any]], Field(description=_RECORD_DESC)],
    observed: Annotated[list[dict[str, Any]], Field(description=_RECORD_DESC)],
    options: Annotated[
        dict[str, Any] | None, Field(description=_OPTIONS_DESC)
    ] = None,
) -> dict[str, Any]:
    """Match expected payments to observed entries; return a full report."""
    try:
        return engine.reconcile(expected, observed, options)
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Explain the match score between one expected and one observed record.\n\n"
        "Purpose:\n"
        "Scores a single transaction pair across reference, amount, date, and name "
        "signals, returning individual signal weights and an explanation even for pairs below threshold.\n\n"
        "When to use:\n"
        "- When tuning scoring weights, tolerances, or debugging match decisions.\n"
        "- When explaining match confidence for human review or exception handling.\n\n"
        "When NOT to use:\n"
        "- Scores one pair rather than an entire batch; use reconcile for "
        "multi-record batches.\n"
        "- Compares amounts directly rather than converting across "
        "currencies; use match_amounts_with_fx_drift with an explicit FX "
        "rate.\n\n"
        "Behavioral transparency:\n"
        "Pure, deterministic, side-effect-free, read-only calculation without external dependencies."
    ),
)
def explain_match(
    expected: Annotated[
        dict[str, Any], Field(description="One expected record.")
    ],
    observed: Annotated[
        dict[str, Any], Field(description="One observed record.")
    ],
    options: Annotated[
        dict[str, Any] | None, Field(description=_OPTIONS_DESC)
    ] = None,
) -> dict[str, Any]:
    """Explain the match score between one expected and one observed record."""
    try:
        return engine.explain_pair(expected, observed, options)
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Convert parsed pain.001 payment instructions into canonical expected records.\n\n"
        "Purpose:\n"
        "Adapts parsed ISO 20022 pain.001 credit transfer documents or transaction "
        "lists into canonical expected records ready for the reconcile engine.\n\n"
        "When to use:\n"
        "- When converting parsed pain.001 files into canonical expected "
        "records for reconcile.\n"
        "- When mapping diverse payment field structures into uniform id, "
        "amount, and reference fields.\n\n"
        "When NOT to use:\n"
        "- Accepts parsed pain.001 payment orders only, not bank statement "
        "entries (camt.053); use normalize_camt053 for statements.\n"
        "- Expects a parsed dictionary or list rather than raw XML text.\n\n"
        "Behavioral transparency:\n"
        "Pure, deterministic, read-only data normalization."
    ),
)
def normalize_pain001(
    document: Annotated[
        Any, Field(description="Parsed pain.001 document or transaction list.")
    ],
) -> dict[str, Any]:
    """Adapt parsed pain.001 output into expected reconcile records."""
    try:
        return {"expected": adapters.from_pain001(document)}
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    annotations=_PURE_READ,
    description=(
        "Convert parsed camt.053 statement entries into canonical observed records.\n\n"
        "Purpose:\n"
        "Adapts parsed ISO 20022 camt.053 bank statement documents or entry lists "
        "into canonical observed records ready for the reconcile engine.\n\n"
        "When to use:\n"
        "- When converting parsed bank statements into canonical observed "
        "records for reconcile.\n"
        "- When transforming bank booking entries into uniform id, amount, "
        "date, and counterparty fields.\n\n"
        "When NOT to use:\n"
        "- Accepts parsed camt.053 bank statements only, not payment "
        "initiation orders (pain.001); use normalize_pain001 for payments.\n"
        "- Expects a parsed dictionary or list rather than raw XML text.\n\n"
        "Behavioral transparency:\n"
        "Pure, deterministic, read-only data normalization."
    ),
)
def normalize_camt053(
    document: Annotated[
        Any, Field(description="Parsed camt.053 document or entry list.")
    ],
) -> dict[str, Any]:
    """Adapt parsed camt.053 output into observed reconcile records."""
    try:
        return {"observed": adapters.from_camt053(document)}
    except ValueError as exc:
        return {"error": str(exc)}
