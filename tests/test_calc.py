"""Property and boundary tests for `attendguard.calc`."""

from __future__ import annotations

from fractions import Fraction

import pytest

from attendguard.calc import (
    bunks_remaining,
    classes_to_recover,
    overall_pct,
    overall_tier,
    pct_attended,
    pct_display,
    tier_from_pct,
)


# ──────────────────────────────────────────────────────────────────────
# pct_attended
# ──────────────────────────────────────────────────────────────────────


def test_pct_basic():
    assert pct_attended(3, 4) == Fraction(3, 4)


def test_pct_zero_attended():
    assert pct_attended(0, 10) == Fraction(0, 10)


def test_pct_total_zero():
    """T=0 → return Fraction(0,1) — never divide by zero."""
    assert pct_attended(0, 0) == Fraction(0, 1)


# ──────────────────────────────────────────────────────────────────────
# tier_from_pct
# ──────────────────────────────────────────────────────────────────────


def test_tier_safe_75():
    assert tier_from_pct(Fraction(3, 4)) == "SAFE"


def test_tier_warning_65():
    assert tier_from_pct(Fraction(13, 20)) == "WARNING"  # exactly 65%


def test_tier_critical_below_65():
    assert tier_from_pct(Fraction(11, 20)) == "CRITICAL"  # 55%


def test_tier_above_75():
    assert tier_from_pct(Fraction(4, 3)) == "SAFE"  # impossible but exact


def test_tier_below_65():
    assert tier_from_pct(Fraction(1, 2)) == "CRITICAL"  # 50%


# ──────────────────────────────────────────────────────────────────────
# bunks_remaining
# ──────────────────────────────────────────────────────────────────────


def test_bunks_exact_75():
    assert bunks_remaining(3, 4) == 0  # exactly 75%


def test_bunks_below_75():
    assert bunks_remaining(2, 4) == 0  # 50% already below threshold


def test_bunks_zero_total():
    assert bunks_remaining(0, 0) == 0


def test_bunks_general():
    # 1 attended out of 10 = 10% already below threshold → 0 safe bunks
    assert bunks_remaining(1, 10) == 0


# ──────────────────────────────────────────────────────────────────────
# classes_to_recover
# ──────────────────────────────────────────────────────────────────────


def test_recovery_exact_75():
    assert classes_to_recover(3, 4) == 0  # exactly at threshold


def test_recovery_below_75():
    assert classes_to_recover(2, 4) == 4  # 50%, need 4 more: (2+4)/(4+4)=6/8=75%


def test_recovery_0_percent():
    assert classes_to_recover(0, 4) == 12  # 0%, need 12 more: (0+12)/(4+12)=12/16=75%


# ──────────────────────────────────────────────────────────────────────
# overall_pct
# ──────────────────────────────────────────────────────────────────────


def test_overall_weighted():
    """Overall = ΣA/ΣT, not mean of subject percentages.

    Two subjects: 3/4 and 5/6.
    Mean of percentages: (75% + 83.33%)/2 ≈ 79.17%
    Weighted: (3+5)/(4+6) = 8/10 = 80%
    """
    result = overall_pct([(3, 4), (5, 6)])
    assert result == Fraction(8, 10)


def test_overall_empty():
    assert overall_pct([]) == Fraction(0, 1)


# ──────────────────────────────────────────────────────────────────────
# overall_tier
# ──────────────────────────────────────────────────────────────────────


def test_overall_tier_worse_subject():
    """Overall SAFE but subject CRITICAL → overall becomes CRITICAL."""
    # overall = 80% → SAFE; subject = CRITICAL → overall becomes CRITICAL
    tier, worst = overall_tier(Fraction(4, 5), ["CRITICAL"])
    assert tier == "CRITICAL"


def test_overall_tier_better_than_subjects():
    """Overall CRITICAL but all subjects SAFE → remains CRITICAL."""
    tier, worst = overall_tier(Fraction(1, 10), ["SAFE", "SAFE"])
    assert tier == "CRITICAL"


def test_overall_tier_matches_own():
    """Overall tier matches its own percentage when no subject info."""
    tier, worst = overall_tier(Fraction(2, 5), [])  # 40% → CRITICAL
    assert tier == "CRITICAL"
    assert worst == []


def test_overall_tier_warning_from_subject():
    """Overall 75% SAFE, subject WARNING → overall becomes WARNING (worst of both)."""
    tier, worst = overall_tier(Fraction(3, 4), ["WARNING"])
    assert tier == "WARNING"
    assert worst == ["WARNING"]


# ──────────────────────────────────────────────────────────────────────
# Property tests (monotonicity)
# ──────────────────────────────────────────────────────────────────────


def test_bunks_monotonic_attend_more():
    """Attending one more class never decreases bunks remaining."""
    # Test a range of values — with more attendance, you can skip more
    # and still stay above threshold, so bunks_remaining should not decrease.
    for attended in range(0, 10):
        for total in range(attended, 40):
            assert attended <= total, f"attended ({attended}) > total ({total})"
            b1 = bunks_remaining(attended, total)
            b2 = bunks_remaining(attended + 1, total)
            assert b2 >= b1, (
                f"Monotonicity violated: A={attended}, T={total}, "
                f"bunks({attended}, {total})={b1}, bunks({attended+1},{total})={b2}"
            )


def test_recovery_monotonic_skip():
    """Skipping one class never decreases classes-to-recover."""
    for attended in range(1, 10):
        for total in range(attended + 1, 40):
            r1 = classes_to_recover(attended, total)
            r2 = classes_to_recover(attended - 1, total)
            assert r2 >= r1, (
                f"Recovery monotonicity violated: A={attended}, T={total}, "
                f"recovery({attended},{total})={r1}, recovery({attended-1},{total})={r2}"
            )