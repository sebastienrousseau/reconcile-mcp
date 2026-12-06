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

"""Combination matching: one record settled by several on the far side.

The second pass of :func:`reconcile_mcp.engine.reconcile`: residuals the
one-to-one pass left are matched ``one_to_many`` (one expected, several
observed) and ``many_to_one`` (several expected, one observed) by a
bounded subset-sum over the remaining records.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import combinations
from typing import Any

from reconcile_mcp._records import Item, Options


def _subset_sum(
    target: Decimal, parts: list[Item], opts: Options
) -> list[Item] | None:
    """Smallest combination of >=2 ``parts`` whose amounts sum to ``target``.

    Bounded at ``opts.max_combination`` members. Deterministic: combinations
    are generated in index order and the first size-k hit (parts pre-sorted by
    id) wins. Tolerance mirrors the one-to-one amount rule.
    """
    tol = max(opts.abs_tol, opts.rel_tol * abs(target))
    limit = min(opts.max_combination, len(parts))
    for size in range(2, limit + 1):
        for combo in combinations(parts, size):
            total = sum((p.amount for p in combo), Decimal(0))
            if abs(total - target) <= tol:
                return list(combo)
    return None


def _one_to_many(
    expected: list[Item],
    observed: list[Item],
    used_exp: set[str],
    used_obs: set[str],
    opts: Options,
) -> list[dict[str, Any]]:
    """Match residuals where one record equals a sum of several on the far side.

    Runs both directions: one expected settled by many observed
    (``one_to_many``) and many expected covered by one observed
    (``many_to_one``). Records consumed here are added to ``used_*`` in place.
    """
    rem_exp = sorted(
        (e for e in expected if e.id not in used_exp), key=lambda i: i.id
    )
    rem_obs = sorted(
        (o for o in observed if o.id not in used_obs), key=lambda i: i.id
    )

    # One expected <- many observed. rem_exp is already free of one-to-one
    # matches and each expected is visited once, so no per-item used-guard is
    # needed here (unlike the observed side below, which rem_obs may have had
    # entries consumed from by the loop above).
    matches = _settle_expected(rem_exp, rem_obs, used_exp, used_obs, opts)
    # Many expected -> one observed.
    matches += _settle_observed(rem_exp, rem_obs, used_exp, used_obs, opts)
    return matches


def _settle_expected(
    rem_exp: list[Item],
    rem_obs: list[Item],
    used_exp: set[str],
    used_obs: set[str],
    opts: Options,
) -> list[dict[str, Any]]:
    """One expected settled by several observed (``one_to_many``)."""
    matches: list[dict[str, Any]] = []
    for exp in rem_exp:
        pool = [
            o
            for o in rem_obs
            if o.id not in used_obs and _currency_ok(exp, o, opts)
        ]
        combo = _subset_sum(exp.amount, pool, opts)
        if combo is None:
            continue
        used_exp.add(exp.id)
        for o in combo:
            used_obs.add(o.id)
        matches.append(_combo_match("one_to_many", [exp], combo, opts))
    return matches


def _settle_observed(
    rem_exp: list[Item],
    rem_obs: list[Item],
    used_exp: set[str],
    used_obs: set[str],
    opts: Options,
) -> list[dict[str, Any]]:
    """Several expected covered by one observed (``many_to_one``)."""
    matches: list[dict[str, Any]] = []
    for obs in rem_obs:
        if obs.id in used_obs:
            continue
        pool = [
            e
            for e in rem_exp
            if e.id not in used_exp and _currency_ok(e, obs, opts)
        ]
        combo = _subset_sum(obs.amount, pool, opts)
        if combo is None:
            continue
        used_obs.add(obs.id)
        for e in combo:
            used_exp.add(e.id)
        matches.append(_combo_match("many_to_one", combo, [obs], opts))
    return matches


def _currency_ok(expected: Item, observed: Item, opts: Options) -> bool:
    """Whether two records may combine given the currency-strict setting."""
    if not opts.currency_strict:
        return True
    if not expected.currency or not observed.currency:
        return True
    return expected.currency == observed.currency


def _combo_match(
    kind: str, exp_side: list[Item], obs_side: list[Item], opts: Options
) -> dict[str, Any]:
    """Assemble a one-to-many / many-to-one match record."""
    exp_total = sum((i.amount for i in exp_side), Decimal(0))
    obs_total = sum((i.amount for i in obs_side), Decimal(0))
    currency = ""
    for i in (*exp_side, *obs_side):
        if i.currency:
            currency = i.currency
            break
    n = len(obs_side) if kind == "one_to_many" else len(exp_side)
    return {
        "type": kind,
        "expected": [i.id for i in exp_side],
        "observed": [i.id for i in obs_side],
        "score": 1.0,
        "confidence": "high",
        "amount_expected": str(exp_total),
        "amount_observed": str(obs_total),
        "amount_delta": str(obs_total - exp_total),
        "currency": currency,
        "reasons": [f"amount sum of {n} entries"],
    }
