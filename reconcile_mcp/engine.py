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

"""Explainable reconciliation engine for ISO 20022 cash flows.

The engine matches *expected* payments (what you instructed or anticipated --
typically derived from ``pain.001`` credit transfers) against *observed*
entries (what actually booked on the account -- typically derived from a
``camt.053`` statement). It is intentionally decoupled from any parsing
library: every function operates on small canonical dictionaries, so the core
logic is pure, deterministic and fully unit-testable without XML fixtures.

Design goals, in order:

1. **Explainability.** Every match carries a ``reasons`` list and a numeric
   ``score`` so a human (or an agent surfacing to a human) can see *why* two
   records were paired -- a hard requirement in finance.
2. **Determinism.** No randomness and a total tiebreak order, so the same
   inputs always yield the same output (safe to cache, safe to diff).
3. **Money-safe arithmetic.** Amounts are coerced to :class:`~decimal.Decimal`;
   floats never participate in equality or summation.

Match shapes produced:

* ``exact``          -- one expected <-> one observed, amount equal.
* ``amount_mismatch``-- one expected <-> one observed, strong reference but the
  amounts differ (short/over payment); the delta is reported.
* ``probable``       -- one expected <-> one observed above the review
  threshold but below high confidence; flagged for a human.
* ``one_to_many``    -- one expected settled by several observed entries
  (instalments / split settlement) summing to it within tolerance.
* ``many_to_one``    -- several expected covered by one observed entry (a lump
  or batch credit) summing to it within tolerance.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

# The records, the signal scoring, the combination matching and the
# pairwise matchers live in their own modules; every name they define is
# re-exported here, so ``reconcile_mcp.engine`` stays the one import
# surface for callers.
from reconcile_mcp._combine import _combo_match as _combo_match
from reconcile_mcp._combine import _currency_ok as _currency_ok
from reconcile_mcp._combine import _one_to_many as _one_to_many
from reconcile_mcp._combine import _subset_sum as _subset_sum
from reconcile_mcp._pairwise import _finite as _finite
from reconcile_mcp._pairwise import (
    match_amounts_with_fx_drift as match_amounts_with_fx_drift,
)
from reconcile_mcp._pairwise import (
    match_names_probabilistic as match_names_probabilistic,
)
from reconcile_mcp._records import _AMOUNT_LIMIT as _AMOUNT_LIMIT
from reconcile_mcp._records import _DEFAULT_ABS_TOL as _DEFAULT_ABS_TOL
from reconcile_mcp._records import _DEFAULT_DATE_WINDOW as _DEFAULT_DATE_WINDOW
from reconcile_mcp._records import _DEFAULT_HIGH as _DEFAULT_HIGH
from reconcile_mcp._records import _DEFAULT_REL_TOL as _DEFAULT_REL_TOL
from reconcile_mcp._records import _DEFAULT_REVIEW as _DEFAULT_REVIEW
from reconcile_mcp._records import _MAX_COMBINATION as _MAX_COMBINATION
from reconcile_mcp._records import Candidate as Candidate
from reconcile_mcp._records import Item as Item
from reconcile_mcp._records import Options as Options
from reconcile_mcp._records import _option as _option
from reconcile_mcp._records import _to_date as _to_date
from reconcile_mcp._records import _to_decimal as _to_decimal
from reconcile_mcp._records import to_item as to_item
from reconcile_mcp._scoring import _NON_ALNUM as _NON_ALNUM
from reconcile_mcp._scoring import _W_AMOUNT as _W_AMOUNT
from reconcile_mcp._scoring import _W_DATE as _W_DATE
from reconcile_mcp._scoring import _W_NAME as _W_NAME
from reconcile_mcp._scoring import _W_REFERENCE as _W_REFERENCE
from reconcile_mcp._scoring import _confidence as _confidence
from reconcile_mcp._scoring import _normalize_ref as _normalize_ref
from reconcile_mcp._scoring import _tokenize as _tokenize
from reconcile_mcp._scoring import amount_similarity as amount_similarity
from reconcile_mcp._scoring import date_similarity as date_similarity
from reconcile_mcp._scoring import name_similarity as name_similarity
from reconcile_mcp._scoring import (
    reference_similarity as reference_similarity,
)
from reconcile_mcp._scoring import score_pair as score_pair

# --- Assignment -------------------------------------------------------------


def _one_to_one(
    expected: list[Item], observed: list[Item], opts: Options
) -> tuple[list[dict[str, Any]], set[str], set[str]]:
    """Greedy highest-score-first one-to-one assignment.

    Returns ``(matches, used_expected_ids, used_observed_ids)``. Greedy (not
    optimal Hungarian) is a deliberate trade: it is simpler, deterministic and
    its decisions are individually explainable, which matters more here than
    squeezing out a marginally higher global score.
    """
    used_exp: set[str] = set()
    used_obs: set[str] = set()
    matches: list[dict[str, Any]] = []
    for cand in _candidates(expected, observed, opts):
        if cand.expected.id in used_exp or cand.observed.id in used_obs:
            continue
        used_exp.add(cand.expected.id)
        used_obs.add(cand.observed.id)
        matches.append(_pair_match(cand, opts))
    return matches, used_exp, used_obs


def _candidates(
    expected: list[Item], observed: list[Item], opts: Options
) -> list[Candidate]:
    """Every pair scoring at least the review threshold, best first."""
    candidates: list[Candidate] = []
    for exp in expected:
        for obs in observed:
            cand = score_pair(exp, obs, opts)
            if cand is not None and cand.score >= opts.review_threshold:
                candidates.append(cand)
    # Total order: score desc, then ids asc for full determinism.
    candidates.sort(key=lambda c: (-c.score, c.expected.id, c.observed.id))
    return candidates


def _match_kind(cand: Candidate, opts: Options) -> str:
    """Classify an assigned pair as exact, amount_mismatch or probable."""
    within = "amount exact" in cand.reasons
    if within and cand.score >= opts.high_threshold:
        return "exact"
    if "reference exact" in cand.reasons and not within:
        return "amount_mismatch"
    return "probable"


def _pair_match(cand: Candidate, opts: Options) -> dict[str, Any]:
    """Assemble a one-to-one match record."""
    return {
        "type": _match_kind(cand, opts),
        "expected": [cand.expected.id],
        "observed": [cand.observed.id],
        "score": cand.score,
        "confidence": _confidence(cand.score, opts),
        "amount_expected": str(cand.expected.amount),
        "amount_observed": str(cand.observed.amount),
        "amount_delta": str(cand.amount_delta),
        "currency": cand.expected.currency or cand.observed.currency,
        "reasons": cand.reasons,
    }


def reconcile(
    expected_raw: list[dict[str, Any]],
    observed_raw: list[dict[str, Any]],
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Reconcile expected payments against observed statement entries.

    Args:
        expected_raw: canonical dicts for anticipated payments (from pain.001).
        observed_raw: canonical dicts for booked entries (from camt.053).
        options: optional tunables (see :class:`Options`).

    Returns:
        A JSON-serializable report: ``summary``, ``matches``,
        ``unmatched_expected`` and ``unmatched_observed``.

    Raises:
        ValueError: if any record lacks an ``id`` or a numeric ``amount``.
    """
    opts = Options.from_dict(options)
    expected = [to_item(r) for r in expected_raw]
    observed = [to_item(r) for r in observed_raw]

    matches, used_exp, used_obs = _one_to_one(expected, observed, opts)
    if opts.enable_one_to_many:
        matches += _one_to_many(expected, observed, used_exp, used_obs, opts)

    unmatched_exp = [e.id for e in expected if e.id not in used_exp]
    unmatched_obs = [o.id for o in observed if o.id not in used_obs]

    by_type: dict[str, int] = {}
    for m in matches:
        by_type[m["type"]] = by_type.get(m["type"], 0) + 1

    return {
        "summary": {
            "expected_count": len(expected),
            "observed_count": len(observed),
            "matched_expected": len(used_exp),
            "matched_observed": len(used_obs),
            "unmatched_expected": len(unmatched_exp),
            "unmatched_observed": len(unmatched_obs),
            "matches_by_type": by_type,
            "fully_reconciled": not unmatched_exp and not unmatched_obs,
        },
        "matches": matches,
        "unmatched_expected": unmatched_exp,
        "unmatched_observed": unmatched_obs,
    }


def explain_pair(
    expected_raw: dict[str, Any],
    observed_raw: dict[str, Any],
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score a single expected/observed pair and explain the signals.

    A tuning aid: shows the per-signal breakdown and the resulting score even
    for a pair that would fall below the review threshold in a full run.
    """
    opts = Options.from_dict(options)
    exp = to_item(expected_raw)
    obs = to_item(observed_raw)
    ref = reference_similarity(exp, obs)
    amt, delta, within = amount_similarity(exp, obs, opts)
    dat = date_similarity(exp, obs, opts)
    nam = name_similarity(exp, obs)
    cand = score_pair(exp, obs, opts)
    score = cand.score if cand is not None else 0.0
    return {
        "score": score,
        "confidence": _confidence(score, opts),
        "disqualified": cand is None,
        "signals": {
            "reference": round(ref, 4),
            "amount": round(amt, 4),
            "date": round(dat, 4),
            "name": round(nam, 4),
        },
        "amount_delta": str(delta),
        "within_amount_tolerance": within,
        "reasons": cand.reasons if cand is not None else ["currency mismatch"],
    }


# --- Cap 23: many-to-many (subset-sum) reconciliation -----------------------


def _import_ilp() -> tuple[Any, Any, Any, Any]:
    """Import the scipy/numpy ILP stack lazily.

    Isolated so scipy stays an optional (``[ilp]``) dependency and so tests can
    monkeypatch it to exercise the graceful-degradation path. Imports go
    through :func:`importlib.import_module` so a static type checker never has
    to resolve (and choke on) the heavy scipy/numpy stubs.
    """
    import importlib

    np = importlib.import_module("numpy")
    optimize = importlib.import_module("scipy.optimize")
    return np, optimize.milp, optimize.LinearConstraint, optimize.Bounds


def _ilp_subset(
    target: Decimal,
    parts: list[Item],
    tol: Decimal,
    np: Any,
    milp: Any,
    linear_constraint: Any,
    bounds: Any,
) -> list[Item] | None:
    """Return a subset of ``parts`` summing to ``target`` within ``tol``.

    Modelled as a 0/1 integer program: one binary variable per part, an
    equality-with-tolerance constraint on the weighted sum, and a
    "select at least one" constraint. The objective minimises the number of
    parts selected, so the smallest satisfying subset wins.
    """
    if not parts:
        return None
    n = len(parts)
    amounts = np.array([float(p.amount) for p in parts]).reshape(1, n)
    target_f = float(target)
    tol_f = float(tol)
    constraints = [
        linear_constraint(amounts, target_f - tol_f, target_f + tol_f),
        linear_constraint(np.ones((1, n)), 1, n),
    ]
    result = milp(
        c=np.ones(n),
        constraints=constraints,
        integrality=np.ones(n),
        bounds=bounds(0, 1),
    )
    if not result.success:
        return None
    return [parts[i] for i in range(n) if round(result.x[i]) == 1]


def reconcile_many_to_many(
    statements_raw: list[dict[str, Any]],
    invoices_raw: list[dict[str, Any]],
    tolerance: Any = "0.01",
) -> dict[str, Any]:
    """Match each statement/deposit to a disjoint subset of invoices.

    Each statement amount is settled by a subset of the still-unused invoices
    that sums to it within ``tolerance`` (a bounded subset-sum solved as an
    integer program). Statements are processed in order and consumed invoices
    are removed from the pool, so no invoice is claimed twice.

    Args:
        statements_raw: canonical deposit records (each needs ``id`` and
            ``amount``).
        invoices_raw: canonical invoice records (each needs ``id`` and
            ``amount``).
        tolerance: absolute amount tolerance for a subset sum.

    Returns:
        ``{"matches": [...], "unmatched_statements": [...],
        "unmatched_invoices": [...]}`` on success, or ``{"error": ...}`` if the
        optional ILP solver is not installed.

    Raises:
        ValueError: if any record lacks an ``id`` or a numeric ``amount``.
    """
    try:
        np, milp, linear_constraint, bounds = _import_ilp()
    except ImportError:
        return {
            "error": "ILP solver unavailable; pip install reconcile-mcp[ilp]"
        }

    statements = [to_item(r) for r in statements_raw]
    invoices = [to_item(r) for r in invoices_raw]
    tol = _to_decimal(tolerance) or Decimal("0.01")

    used: set[str] = set()
    matches, unmatched_statements = _settle_statements(
        statements, invoices, tol, used, (np, milp, linear_constraint, bounds)
    )
    unmatched_invoices = [inv.id for inv in invoices if inv.id not in used]
    return {
        "matches": matches,
        "unmatched_statements": unmatched_statements,
        "unmatched_invoices": unmatched_invoices,
    }


def _settle_statements(
    statements: list[Item],
    invoices: list[Item],
    tol: Decimal,
    used: set[str],
    solver: tuple[Any, Any, Any, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Settle each statement from the unused invoices, in order.

    Returns ``(matches, unmatched_statement_ids)``; invoices consumed are
    added to ``used`` in place.
    """
    np, milp, linear_constraint, bounds = solver
    matches: list[dict[str, Any]] = []
    unmatched_statements: list[str] = []
    for stmt in statements:
        pool = [inv for inv in invoices if inv.id not in used]
        combo = _ilp_subset(
            stmt.amount, pool, tol, np, milp, linear_constraint, bounds
        )
        if combo is None:
            unmatched_statements.append(stmt.id)
            continue
        for inv in combo:
            used.add(inv.id)
        matches.append(_statement_match(stmt, combo))
    return matches, unmatched_statements


def _statement_match(stmt: Item, combo: list[Item]) -> dict[str, Any]:
    """Assemble a many-to-many match record for one settled statement."""
    total = sum((i.amount for i in combo), Decimal(0))
    return {
        "statement": stmt.id,
        "statement_amount": str(stmt.amount),
        "invoices": [i.id for i in combo],
        "invoices_total": str(total),
        "residual": str(stmt.amount - total),
    }
