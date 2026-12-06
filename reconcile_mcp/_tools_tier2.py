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

"""Tier-2 matching tools: names, FX drift and many-to-many.

Thin wrappers over :mod:`reconcile_mcp.engine`, registered on the shared
server.
"""

from typing import Annotated, Any

from pydantic import Field

from reconcile_mcp import engine
from reconcile_mcp._app import _PURE_READ, _RECORD_DESC, server


@server.tool(
    title="Match names (probabilistic)",
    annotations=_PURE_READ,
    description=(
        "Score two counterparty names using Jaro-Winkler string similarity.\n\n"
        "Purpose:\n"
        "Computes similarity in [0, 1] between two company or individual names, tolerating "
        "typographical variations and legal suffix abbreviations (e.g. 'Corp' vs 'Corporation Inc').\n\n"
        "When to use:\n"
        "- When verifying whether two counterparty or entity names represent the same party.\n"
        "- When evaluating name similarity thresholds for automated matching rules.\n\n"
        "When NOT to use:\n"
        "- Scores counterparty name strings in isolation rather than full "
        "multi-signal transaction records; use reconcile or explain_match "
        "for full records.\n"
        "- Accepts string inputs only.\n\n"
        "Behavioral transparency:\n"
        "Pure, deterministic string calculation; read-only and idempotent."
    ),
)
def match_names_probabilistic(
    name_a: Annotated[str, Field(description="First counterparty name.")],
    name_b: Annotated[str, Field(description="Second counterparty name.")],
    threshold: Annotated[
        float,
        Field(
            description=(
                "Similarity in [0, 1] at or above which the pair is a match."
            )
        ),
    ] = 0.85,
) -> dict[str, Any]:
    """Score two names by Jaro-Winkler similarity and flag a match.

    Args:
        name_a: first counterparty name.
        name_b: second counterparty name.
        threshold: match cutoff in ``[0, 1]``.

    Returns:
        ``{"similarity_score": float, "is_match": bool}``, or ``{"error": ...}``
        if ``threshold`` is out of range.
    """
    try:
        return engine.match_names_probabilistic(name_a, name_b, threshold)
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    title="Match amounts (FX drift)",
    annotations=_PURE_READ,
    description=(
        "Compare two amounts in different currencies within an FX drift tolerance.\n\n"
        "Purpose:\n"
        "Converts currency amounts using a provided exchange rate and verifies if the percentage "
        "difference falls within an acceptable tolerance window using exact decimal arithmetic.\n\n"
        "When to use:\n"
        "- When reconciling cross-currency payments with conversion timing or rate variance.\n"
        "- When evaluating FX tolerance bounds on cross-border transactions.\n\n"
        "When NOT to use:\n"
        "- Designed for cross-currency comparisons with a positive fx_rate; "
        "use reconcile for same-currency tolerance matching.\n"
        "- Rejects zero or negative FX rates.\n\n"
        "Behavioral transparency:\n"
        "Pure mathematical calculation; read-only and idempotent."
    ),
)
def match_amounts_with_fx_drift(
    amount_a: Annotated[
        float, Field(description="Amount denominated in currency_a.")
    ],
    currency_a: Annotated[
        str, Field(description="ISO 4217 code of amount_a.")
    ],
    amount_b: Annotated[
        float, Field(description="Amount denominated in currency_b.")
    ],
    currency_b: Annotated[
        str, Field(description="ISO 4217 code of amount_b.")
    ],
    fx_rate: Annotated[
        float,
        Field(
            description=(
                "Units of currency_a per one unit of currency_b (e.g. an "
                "EUR/USD quote of 1.08 is USD per EUR)."
            )
        ),
    ],
    tolerance_pct: Annotated[
        float,
        Field(
            description="Max percentage difference still counted as a match."
        ),
    ] = 1.0,
) -> dict[str, Any]:
    """Compare two cross-currency amounts, tolerating small FX drift.

    Args:
        amount_a: amount in ``currency_a``.
        currency_a: ISO 4217 code of ``amount_a``.
        amount_b: amount in ``currency_b`` to compare against.
        currency_b: ISO 4217 code of ``amount_b``.
        fx_rate: units of ``currency_a`` per one unit of ``currency_b``.
        tolerance_pct: match tolerance as a percentage.

    Returns:
        ``{"converted_amount": str, "difference_pct": float, "is_match":
        bool}``, or ``{"error": ...}`` if ``fx_rate`` is not positive.
    """
    try:
        return engine.match_amounts_with_fx_drift(
            amount_a,
            currency_a,
            amount_b,
            currency_b,
            fx_rate,
            tolerance_pct,
        )
    except ValueError as exc:
        return {"error": str(exc)}


@server.tool(
    title="Reconcile many-to-many",
    annotations=_PURE_READ,
    description=(
        "Match statement deposits to disjoint subsets of invoices via subset-sum ILP.\n\n"
        "Purpose:\n"
        "Solves bounded subset-sum as an integer linear program (ILP) to pair statement "
        "deposits against matching combinations of outstanding invoice records.\n\n"
        "When to use:\n"
        "- When customer deposits consolidate multiple invoices or split remittances.\n"
        "- When one-to-one or one-to-many heuristics leave unmatched aggregates.\n\n"
        "When NOT to use:\n"
        "- Solves combinatorial subset-sum rather than standard 1:1 or 1:N "
        "reconciliation, where reconcile is faster.\n"
        "- Requires the optional ilp extra (pip install "
        "reconcile-mcp[ilp]).\n\n"
        "Behavioral transparency:\n"
        "Deterministic ILP optimization; read-only and idempotent."
    ),
)
def reconcile_many_to_many(
    statements: Annotated[
        list[dict[str, Any]], Field(description=_RECORD_DESC)
    ],
    invoices: Annotated[list[dict[str, Any]], Field(description=_RECORD_DESC)],
) -> dict[str, Any]:
    """Match statement deposits to invoice subsets via subset-sum ILP.

    Args:
        statements: canonical deposit records (each needs ``id`` + ``amount``).
        invoices: canonical invoice records (each needs ``id`` + ``amount``).

    Returns:
        ``{"matches": [...], "unmatched_statements": [...],
        "unmatched_invoices": [...]}``; ``{"error": ...}`` if the optional ILP
        solver is unavailable or a record is malformed.
    """
    try:
        return engine.reconcile_many_to_many(statements, invoices)
    except ValueError as exc:
        return {"error": str(exc)}
