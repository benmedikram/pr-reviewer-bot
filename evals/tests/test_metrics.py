import pytest

from evals.metrics import (Counts, cost_usd, f1, is_noise, mean_and_spread,
                           precision, recall, total)


def test_toy_case_precision_and_recall():
    # 3 posted, 2 correct, 2 of 4 known issues found
    c = Counts(posted=3, correct=2, known=4, found=2)
    assert precision(c) == pytest.approx(2 / 3)  # 0.67
    assert recall(c) == pytest.approx(0.50)


def test_f1_matches_hand_computation():
    c = Counts(posted=3, correct=2, known=4, found=2)
    # 2 * (2/3) * (1/2) / (2/3 + 1/2) = (2/3) / (7/6) = 4/7
    assert f1(c) == pytest.approx(4 / 7)


def test_no_posted_findings_gives_zero_precision():
    c = Counts(posted=0, correct=0, known=3, found=0)
    assert precision(c) == 0.0 and recall(c) == 0.0 and f1(c) == 0.0


def test_no_known_issues_gives_zero_recall():
    c = Counts(posted=2, correct=0, known=0, found=0)
    assert recall(c) == 0.0 and precision(c) == 0.0


def test_micro_aggregation_sums_counts_instead_of_averaging():
    a = Counts(posted=3, correct=2, known=4, found=2)
    b = Counts(posted=1, correct=1, known=1, found=1)
    t = total([a, b])
    assert t == Counts(4, 3, 5, 3)
    assert precision(t) == pytest.approx(0.75)  # an average of per-PR precisions would give 0.83
    assert recall(t) == pytest.approx(0.60)


def test_impossible_counts_are_rejected():
    with pytest.raises(ValueError):
        Counts(posted=1, correct=2, known=1, found=0)
    with pytest.raises(ValueError):
        Counts(posted=1, correct=1, known=1, found=2)


def test_cost_usd():
    assert cost_usd(1_000_000, 1_000_000) == pytest.approx(0.75)
    assert cost_usd(200_000, 10_000) == pytest.approx(0.036)


def test_mean_and_spread():
    mean, spread = mean_and_spread([0.40, 0.44, 0.42])
    assert mean == pytest.approx(0.42) and spread == pytest.approx(0.04)


def test_small_difference_is_noise():
    assert is_noise([0.40, 0.44, 0.42], [0.43, 0.45, 0.44])  # means differ by 0.02, spread 0.04


def test_large_difference_is_not_noise():
    assert not is_noise([0.40, 0.44, 0.42], [0.60, 0.62, 0.61])  # means differ by 0.19