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

"""Standalone pairwise matchers: names and cross-currency amounts.

Capabilities 21 and 22. Each compares two values directly rather than
two canonical records, so they sit beside the record-based engine rather
than inside it.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any

from rapidfuzz.distance import JaroWinkler

# --- Cap 21: probabilistic name matching ------------------------------------


def match_names_probabilistic(
    name_a: str, name_b: str, threshold: float = 0.85
) -> dict[str, Any]:
    """Score two counterparty names with Jaro-Winkler similarity.

    Jaro-Winkler rewards a shared prefix, which suits payment names where the
    legal suffix drifts ("ACME Corp" vs "ACME Corporation Inc") far more than
    the plain token-overlap heuristic used elsewhere in the engine.

    Args:
        name_a: first name to compare.
        name_b: second name to compare.
        threshold: similarity in ``[0, 1]`` at or above which the pair is a
            match.

    Returns:
        ``{"similarity_score": float, "is_match": bool}``.

    Raises:
        ValueError: if ``threshold`` falls outside ``[0, 1]``.
    """
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be within [0, 1]")
    score = JaroWinkler.similarity(name_a, name_b)
    return {
        "similarity_score": round(score, 4),
        "is_match": score >= threshold,
    }


# --- Cap 22: FX-aware amount matching ---------------------------------------


def match_amounts_with_fx_drift(
    amount_a: float,
    currency_a: str,
    amount_b: float,
    currency_b: str,
    fx_rate: float,
    tolerance_pct: float = 1.0,
) -> dict[str, Any]:
    """Compare two amounts across currencies, tolerating small FX drift.

    ``fx_rate`` is quoted as units of ``currency_a`` per one unit of
    ``currency_b`` (e.g. an ``EUR/USD`` quote of ``1.08`` is USD per EUR), so
    ``amount_a`` is divided by it to express the value in ``currency_b`` before
    the two are compared. All arithmetic is done in :class:`~decimal.Decimal`.

    Args:
        amount_a: amount denominated in ``currency_a``.
        currency_a: ISO 4217 code of ``amount_a``.
        amount_b: amount denominated in ``currency_b`` to compare against.
        currency_b: ISO 4217 code of ``amount_b``.
        fx_rate: units of ``currency_a`` per one unit of ``currency_b``.
        tolerance_pct: maximum percentage difference still counted as a match.

    Returns:
        ``{"converted_amount": str, "difference_pct": float, "is_match":
        bool}`` -- ``converted_amount`` is ``amount_a`` expressed in
        ``currency_b``.

    Raises:
        ValueError: if ``fx_rate`` is not strictly positive, ``amount_b`` is
            zero (no percentage difference exists), or any of the three is
            not a finite number.
    """
    rate, a, b = (
        _finite(fx_rate, "fx_rate"),
        _finite(amount_a, "amount_a"),
        _finite(amount_b, "amount_b"),
    )
    if rate <= 0:
        raise ValueError("fx_rate must be positive")
    if b == 0:
        raise ValueError("amount_b must be non-zero")
    exact = a / rate
    # Wide enough to hold every digit left of the cent: a large amount over
    # a small rate must not exceed the default 28-digit precision.
    context = Context(prec=max(28, exact.adjusted() + 3))
    converted = exact.quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP, context=context
    )
    difference_pct = abs(converted - b) / abs(b) * Decimal(100)
    diff_float = float(difference_pct)
    return {
        "converted_amount": str(converted),
        "difference_pct": round(diff_float, 4),
        "is_match": diff_float <= tolerance_pct,
    }


def _finite(value: float, name: str) -> Decimal:
    """Return ``value`` as a Decimal; ValueError if NaN or infinite."""
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError(f"{name} must be a finite number")
    return number
