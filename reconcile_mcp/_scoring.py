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

"""Per-signal scoring of one expected<->observed pair.

Reference, amount, date and counterparty signals, each in ``[0, 1]``, and
their weighted sum in :func:`score_pair`. Pure functions of two
:class:`~reconcile_mcp._records.Item` values and the
:class:`~reconcile_mcp._records.Options`.
"""

from __future__ import annotations

import re
from decimal import Decimal

from reconcile_mcp._records import Candidate, Item, Options

# Signal weights for the one-to-one score. They sum to 1.0 so a perfect match
# on every present signal scores 1.0.
_W_REFERENCE = Decimal("0.45")
_W_AMOUNT = Decimal("0.35")
_W_DATE = Decimal("0.10")
_W_NAME = Decimal("0.10")

# --- Signal scoring ---------------------------------------------------------

_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def _normalize_ref(text: str) -> str:
    """Uppercase-fold a reference to bare alphanumerics for robust equality."""
    return _NON_ALNUM.sub("", text.lower())


def _tokenize(text: str) -> set[str]:
    """Split a name into a set of lowercased alphanumeric tokens."""
    return {t for t in _NON_ALNUM.sub(" ", text.lower()).split() if t}


def reference_similarity(expected: Item, observed: Item) -> float:
    """Score reference/id agreement between two records in ``[0, 1]``.

    Considers each side's explicit ``reference`` and its ``id`` (an end-to-end
    id often appears verbatim inside the statement entry's remittance text).
    """
    left = {_normalize_ref(expected.reference), _normalize_ref(expected.id)}
    right = {_normalize_ref(observed.reference), _normalize_ref(observed.id)}
    left.discard("")
    right.discard("")
    if not left or not right:
        return 0.0
    if left & right:
        return 1.0
    # Containment (one reference embedded in the other's free-text), but only
    # for tokens long enough that the overlap is meaningful, not incidental.
    for a in left:
        for b in right:
            if len(a) >= 6 and len(b) >= 6 and (a in b or b in a):
                return 0.8
    return 0.0


def amount_similarity(
    expected: Item, observed: Item, opts: Options
) -> tuple[float, Decimal, bool]:
    """Return ``(signal, delta, within_tolerance)`` for two amounts.

    ``delta`` is ``observed - expected`` (positive = overpaid). ``signal`` is
    1.0 when within tolerance and decays linearly to 0 across one further
    expected-magnitude of difference.
    """
    delta = observed.amount - expected.amount
    magnitude = abs(delta)
    tol = max(opts.abs_tol, (opts.rel_tol * abs(expected.amount)))
    if magnitude <= tol:
        return 1.0, delta, True
    # Linear decay: at |delta| == |expected| (a 100% miss) the signal is 0.
    ref = abs(expected.amount)
    if ref == 0:
        return 0.0, delta, False
    signal = 1.0 - float(magnitude / ref)
    return (signal if signal > 0 else 0.0), delta, False


def date_similarity(expected: Item, observed: Item, opts: Options) -> float:
    """Score date proximity in ``[0, 1]``; neutral 0.5 if either is unknown."""
    if expected.value_date is None or observed.value_date is None:
        return 0.5
    distance = abs((observed.value_date - expected.value_date).days)
    if opts.date_window_days <= 0:
        return 1.0 if distance == 0 else 0.0
    if distance > opts.date_window_days:
        return 0.0
    return 1.0 - (distance / opts.date_window_days)


def name_similarity(expected: Item, observed: Item) -> float:
    """Jaccard token overlap of counterparty names; 0.5 if either is unknown."""
    left = _tokenize(expected.counterparty)
    right = _tokenize(observed.counterparty)
    if not left or not right:
        return 0.5
    return len(left & right) / len(left | right)


def score_pair(
    expected: Item, observed: Item, opts: Options
) -> Candidate | None:
    """Score one expected<->observed pair.

    Returns a :class:`Candidate`, or ``None`` when the pair is disqualified
    outright (currency clash under strict mode) so it never competes for
    assignment.
    """
    if (
        opts.currency_strict
        and expected.currency
        and observed.currency
        and expected.currency != observed.currency
    ):
        return None

    ref = reference_similarity(expected, observed)
    amt, delta, within = amount_similarity(expected, observed, opts)
    dat = date_similarity(expected, observed, opts)
    nam = name_similarity(expected, observed)

    reasons = _signal_reasons(ref, amt, delta, within)
    reasons += _record_reasons(expected, observed, nam)

    score = float(
        _W_REFERENCE * Decimal(str(ref))
        + _W_AMOUNT * Decimal(str(amt))
        + _W_DATE * Decimal(str(dat))
        + _W_NAME * Decimal(str(nam))
    )
    return Candidate(
        expected=expected,
        observed=observed,
        score=round(score, 4),
        reasons=reasons,
        amount_delta=delta,
    )


def _signal_reasons(
    ref: float, amt: float, delta: Decimal, within: bool
) -> list[str]:
    """The reference and amount reasons behind a pair's score."""
    reasons: list[str] = []
    if ref >= 1.0:
        reasons.append("reference exact")
    elif ref > 0:
        reasons.append("reference partial")
    if within:
        reasons.append("amount exact")
    elif amt > 0:
        reasons.append(f"amount close (delta {delta})")
    return reasons


def _record_reasons(expected: Item, observed: Item, nam: float) -> list[str]:
    """The date and counterparty reasons behind a pair's score."""
    reasons: list[str] = []
    if expected.value_date and observed.value_date:
        distance = abs((observed.value_date - expected.value_date).days)
        reasons.append(f"date +/-{distance}d")
    if nam >= 1.0:
        reasons.append("counterparty exact")
    elif _tokenize(expected.counterparty) & _tokenize(observed.counterparty):
        reasons.append("counterparty partial")
    return reasons


def _confidence(score: float, opts: Options) -> str:
    """Bucket a score into high/medium/low for human-facing display."""
    if score >= opts.high_threshold:
        return "high"
    if score >= opts.review_threshold:
        return "medium"
    return "low"
