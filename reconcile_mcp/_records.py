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

"""Canonical records and tunables for the reconciliation engine.

The data every matcher works on: :class:`Options` (the tunables),
:class:`Item` (one cash record), :class:`Candidate` (one scored pairing)
and the coercion that turns loose JSON-shaped dicts into them. Amounts
become :class:`~decimal.Decimal` here and nowhere else.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

# --- Tunable defaults -------------------------------------------------------
# Default classification thresholds (overridable via Options).
_DEFAULT_HIGH = 0.80  # >= this and amount exact -> confident match
_DEFAULT_REVIEW = 0.55  # >= this -> candidate worth surfacing
# Amount tolerance: a pair is "amount equal" if within the greater of an
# absolute minor-unit tolerance and a relative fraction of the expected value.
_DEFAULT_ABS_TOL = Decimal("0.00")
_DEFAULT_REL_TOL = Decimal("0.00")
_DEFAULT_DATE_WINDOW = 5  # days either side still counts, with linear decay
# Upper bound on how many observed entries may combine to settle one expected
# (and vice versa). Keeps subset-sum tractable and matches reality: split
# settlements and batch credits are small.
_MAX_COMBINATION = 6
# ISO 20022 amount types allow at most 18 digits, so no real amount reaches
# 10**18. Larger values are refused as non-numeric rather than letting
# Decimal arithmetic overflow on them.
_AMOUNT_LIMIT = Decimal(10) ** 18


@dataclass(frozen=True)
class Options:
    """Reconciliation tunables. All fields have sensible finance defaults."""

    abs_tol: Decimal = _DEFAULT_ABS_TOL
    rel_tol: Decimal = _DEFAULT_REL_TOL
    date_window_days: int = _DEFAULT_DATE_WINDOW
    high_threshold: float = _DEFAULT_HIGH
    review_threshold: float = _DEFAULT_REVIEW
    currency_strict: bool = True
    enable_one_to_many: bool = True
    max_combination: int = _MAX_COMBINATION

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> Options:
        """Build Options from a loose dict, ignoring unknown keys.

        Numeric tolerances accept int/float/str and are coerced to Decimal so
        callers (and JSON) never introduce binary-float rounding.
        """
        data = data or {}
        opts = cls()
        return cls(
            abs_tol=_to_decimal(data.get("abs_tol", opts.abs_tol))
            or Decimal(0),
            rel_tol=_to_decimal(data.get("rel_tol", opts.rel_tol))
            or Decimal(0),
            date_window_days=_option(
                data, "date_window_days", opts.date_window_days, int
            ),
            high_threshold=_option(
                data, "high_threshold", opts.high_threshold, float
            ),
            review_threshold=_option(
                data, "review_threshold", opts.review_threshold, float
            ),
            currency_strict=bool(
                data.get("currency_strict", opts.currency_strict)
            ),
            enable_one_to_many=bool(
                data.get("enable_one_to_many", opts.enable_one_to_many)
            ),
            max_combination=_option(
                data, "max_combination", opts.max_combination, int
            ),
        )


@dataclass(frozen=True)
class Item:
    """A canonical cash record -- either an expected payment or an entry.

    Only ``id`` and ``amount`` are truly required; the rest sharpen matching
    when present and are simply treated as "unknown" (neutral) when absent.
    """

    id: str
    amount: Decimal
    currency: str = ""
    value_date: date | None = None
    counterparty: str = ""
    reference: str = ""
    account: str = ""


@dataclass
class Candidate:
    """A scored expected<->observed pairing considered during assignment."""

    expected: Item
    observed: Item
    score: float
    reasons: list[str] = field(default_factory=list)
    amount_delta: Decimal = Decimal(0)


# --- Coercion helpers -------------------------------------------------------


def _option(data: dict[str, Any], name: str, default: Any, kind: Any) -> Any:
    """Read one numeric option as ``kind``; ValueError if it is not one."""
    value = data.get(name, default)
    try:
        return kind(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"option {name!r} must be a number") from exc


def _to_decimal(value: Any) -> Decimal | None:
    """Coerce int/float/str/Decimal to Decimal; return None if not a number.

    Floats are routed through ``str`` so ``0.1`` becomes ``Decimal("0.1")``
    rather than the binary-expansion noise of ``Decimal(0.1)``. NaN,
    infinities and magnitudes of ``_AMOUNT_LIMIT`` or more are not amounts,
    so they come back as None too.
    """
    if value is None or value == "":
        return None
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    # copy_abs, not abs: abs() rounds to the context, which traps Overflow
    # on an exponent past Emax (1e1000000) before the limit can refuse it.
    if not number.is_finite() or number.copy_abs() >= _AMOUNT_LIMIT:
        return None
    return number


def _to_date(value: Any) -> date | None:
    """Parse an ISO-8601 date (or datetime prefix) to a date; None on failure."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def to_item(raw: dict[str, Any]) -> Item:
    """Build an :class:`Item` from a loose dict.

    Raises :class:`ValueError` if ``id`` or a parseable ``amount`` is missing --
    those two are the minimum needed to reconcile anything.
    """
    ident = raw.get("id")
    if ident in (None, ""):
        raise ValueError("each record needs a non-empty 'id'")
    amount = _to_decimal(raw.get("amount"))
    if amount is None:
        raise ValueError(
            f"record {ident!r} has a missing or non-numeric 'amount'"
        )
    return Item(
        id=str(ident),
        amount=amount,
        currency=str(raw.get("currency", "") or "").upper(),
        value_date=_to_date(raw.get("date") or raw.get("value_date")),
        counterparty=str(raw.get("counterparty", "") or ""),
        reference=str(raw.get("reference", "") or ""),
        account=str(
            raw.get("account", "") or raw.get("counterparty_account", "")
        ),
    )
