"""
Red Line Attendance Calculator — pure Fraction math.

All percentage computations use `fractions.Fraction` or integer math.
Never use floats for tier or boundary decisions. Round only for display.
"""

from __future__ import annotations

from fractions import Fraction
from math import floor
from typing import Literal

Tier = Literal["SAFE", "WARNING", "CRITICAL"]


# ──────────────────────────────────────────────────────────────────────
# Percentage computation
# ──────────────────────────────────────────────────────────────────────


def pct_attended(attended: int, total: int) -> Fraction:
    """
    Return attended/total as a Fraction.

    If total == 0 return Fraction(0, 1) — never divide by zero.
    The caller must check total == 0 and treat status as NO_DATA.

    >>> pct_attended(3, 4)
    Fraction(3, 4)
    >>> pct_attended(0, 0)
    Fraction(0, 1)
    """
    if total == 0:
        return Fraction(0, 1)
    return Fraction(attended, total)


def pct_display(pct: Fraction) -> str:
    """Display a Fraction as a percentage string with 1 decimal place.

    >>> pct_display(Fraction(3, 4))
    '75.0%'
    >>> pct_display(Fraction(1, 2))
    '50.0%'
    """
    return f"{float(pct):.1f}%"


# ──────────────────────────────────────────────────────────────────────
# Tier determination (SAFE ≥ 75%, WARNING ≥ 65% and < 75%, CRITICAL < 65%)
# ──────────────────────────────────────────────────────────────────────


def tier_from_pct(pct: Fraction) -> Tier:
    """
    Determine risk tier from a Fraction percentage.

    Comparisons are exact — no floats.

    >>> tier_from_pct(Fraction(3, 4))   # 75%
    'SAFE'
    >>> tier_from_pct(Fraction(13, 20))  # 65%
    'WARNING'
    >>> tier_from_pct(Fraction(11, 20))  # 55%
    'CRITICAL'
    """
    if pct >= Fraction(3, 4):
        return "SAFE"
    if pct >= Fraction(13, 20):
        return "WARNING"
    return "CRITICAL"


# ──────────────────────────────────────────────────────────────────────
# Safe bunks remaining
#  formula: max(0, floor(A/p − T))   at 75%: floor((4A−3T)/3)
#  where p = threshold Fraction (default Fraction(3, 4))
# ──────────────────────────────────────────────────────────────────────


def bunks_remaining(
    attended: int, total: int, threshold: Fraction | None = None
) -> int:
    """
    Calculate safe bunk(s) remaining before dropping below threshold.

    Formula: max(0, floor(A/p − T))

    At default 75% (p = 3/4): floor((4A - 3T) / 3)

    >>> bunks_remaining(3, 4)   # exactly 75%, 0 bunks can be skipped
    0
    >>> bunks_remaining(2, 4)   # 50% already below threshold
    0
    >>> bunks_remaining(0, 4)   # 0% already below threshold
    0
    """
    if threshold is None:
        threshold = Fraction(3, 4)

    if total == 0:
        return 0

    # Compute A/p - T using Fraction arithmetic, then floor to integer
    num = threshold.numerator
    den = threshold.denominator

    # A/p = attended * den / num
    a_over_p = Fraction(attended * den, num)
    value = a_over_p - total  # A/p - T as exact Fraction
    bunks = max(0, floor(value))
    return bunks


# ──────────────────────────────────────────────────────────────────────
# Classes to recover (consecutive attended needed)
#  formula: 0 if A/T >= p else ceil((pT - A)/(1-p))
#  at 75%: 3T - 4A
#  ──────────────────────────────────────────────────────────────────────


def classes_to_recover(
    attended: int, total: int, threshold: Fraction | None = None
) -> int:
    """
    Calculate how many additional consecutive attended classes are needed
    to reach the passing threshold.

    At 75%: 3T - 4A  (if A/T < 75%); 0 if A/T >= 75%.

    >>> classes_to_recover(3, 4)   # exactly 75%
    0
    >>> classes_to_recover(2, 4)   # 50%, need 4 more to reach 75%: (2+4)/(4+4)=6/8=75%
    4
    >>> classes_to_recover(0, 4)   # 0%, need 12 more: (0+12)/(4+12)=12/16=75%
    12
    """
    if threshold is None:
        threshold = Fraction(3, 4)

    if total == 0:
        return 0

    # If already at or above threshold, no recovery needed.
    if pct_attended(attended, total) >= threshold:
        return 0

    # Need: ceil((pT - A) / (1-p))
    p = threshold
    one_minus_p = Fraction(1, 1) - p

    # Compute (pT - A) / (1-p) as exact Fraction
    # pT as Fraction: p * total/1 = Fraction(p.numerator * total, p.denominator)
    pT = p * Fraction(total, 1)
    pt_minus_a = pT - Fraction(attended, 1)

    # Ratio = (pT - A) / (1-p)
    ratio = pt_minus_a / one_minus_p

    if ratio <= 0:
        return 0

    # ceil(numerator / denominator) for positive Fraction
    numerator = ratio.numerator
    denominator = ratio.denominator

    # Ensure denominator is positive
    if denominator < 0:
        numerator = -numerator
        denominator = -denominator

    # ceil divide: (n + d - 1) // d for positive d
    recovery = (numerator + denominator - 1) // denominator
    return recovery


# ──────────────────────────────────────────────────────────────────────
# Overall percentage (weighted across subjects)
# ──────────────────────────────────────────────────────────────────────


def overall_pct(subject_stats: list[tuple[int, int]]) -> Fraction:
    """
    Compute overall percentage across subjects as weighted mean:

        overall = Σ(attended) / Σ(total) across all subjects

    NOT the mean of subject percentages.

    >>> overall_pct([(3, 4), (5, 6)])  # (3+5)/(4+6) = 8/10
    Fraction(4, 5)
    >>> overall_pct([])  # no data
    Fraction(0, 1)
    """
    total_attended = sum(a for a, _ in subject_stats)
    total_held = sum(t for _, t in subject_stats)
    return pct_attended(total_attended, total_held)


# ──────────────────────────────────────────────────────────────────────
# Overall risk tier = worst of overall tier and every subject tier
# ──────────────────────────────────────────────────────────────────────


def overall_tier(
    overall: Fraction, subject_tiers: list[Tier]
) -> tuple[Tier, list[Tier]]:
    """
    Determine the student's overall risk tier.

    The overall tier is the worst of:
    - The overall percentage's tier
    - Every subject's tier

    Returns (overall_tier, list_of_subject_tiers_that_are_worst).

    >>> overall_tier(Fraction(3, 4), ["WARNING"])  # overall SAFE, subject WARNING
    ('WARNING', ['WARNING'])
    >>> overall_tier(Fraction(3, 4), ["SAFE"])  # overall SAFE, subject SAFE
    ('SAFE', [])
    >>> overall_tier(Fraction(5, 8), ["SAFE"])  # overall WARNING, subject SAFE
    ('WARNING', [])
    """
    own = tier_from_pct(overall)

    # Tier order: SAFE < WARNING < CRITICAL
    tier_order: dict[str, int] = {"SAFE": 0, "WARNING": 1, "CRITICAL": 2}
    own_rank = tier_order[own]

    # Collect subject tiers that are worse (higher rank number) than our own
    worst_subject_tiers: list[Tier] = []
    for st in subject_tiers:
        if tier_order[st] > own_rank:
            worst_subject_tiers.append(st)

    # If any subject tier is worse, the overall tier becomes the worst subject tier
    if worst_subject_tiers:
        worst = min(worst_subject_tiers, key=lambda t: tier_order[t])
        return (worst, worst_subject_tiers)

    return (own, [])


# ──────────────────────────────────────────────────────────────────────
# Property-test helpers (for use in pytest property tests)
# ──────────────────────────────────────────────────────────────────────


def test_bunks_monotonic(attended: int, total: int) -> bool:
    """
    Property: attending one more class never increases bunks remaining.

    Returns True if the property holds for the given (A, T).
    """
    b1 = bunks_remaining(attended, total)
    b2 = bunks_remaining(attended + 1, total)
    return b2 <= b1


def test_recovery_monotonic(attended: int, total: int) -> bool:
    """
    Property: skipping one class (reducing attended) never decreases
    classes-to-recover.

    Returns True if the property holds for the given (A, T).
    """
    r1 = classes_to_recover(attended, total)
    r2 = classes_to_recover(attended - 1, total) if attended > 0 else 999
    return r2 >= r1