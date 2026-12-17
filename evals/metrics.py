"""Metrics for the PR-review eval. Pure functions, no I/O, so they can be checked by hand."""
from dataclasses import dataclass

PRICE_IN_PER_M = 0.15   # USD per million input tokens (Groq, openai/gpt-oss-120b)
PRICE_OUT_PER_M = 0.60  # USD per million output tokens


@dataclass(frozen=True)
class Counts:
    posted: int   # findings the bot posted
    correct: int  # posted findings the judge matched to a known issue
    known: int    # reference issues of the PR
    found: int    # reference issues matched by at least one finding

    def __post_init__(self):
        if min(self.posted, self.correct, self.known, self.found) < 0:
            raise ValueError("counts cannot be negative")
        if self.correct > self.posted:
            raise ValueError("correct cannot exceed posted")
        if self.found > self.known:
            raise ValueError("found cannot exceed known")

    def __add__(self, other):
        return Counts(self.posted + other.posted, self.correct + other.correct,
                      self.known + other.known, self.found + other.found)


def total(counts):
    """Micro aggregation: sum the counts of all PRs, then divide."""
    result = Counts(0, 0, 0, 0)
    for c in counts:
        result = result + c
    return result


def precision(c):
    return c.correct / c.posted if c.posted else 0.0


def recall(c):
    return c.found / c.known if c.known else 0.0


def f1(c):
    p, r = precision(c), recall(c)
    return 2 * p * r / (p + r) if p + r else 0.0


def cost_usd(tokens_in, tokens_out):
    return tokens_in / 1e6 * PRICE_IN_PER_M + tokens_out / 1e6 * PRICE_OUT_PER_M


def mean_and_spread(values):
    """Mean and run-to-run spread (max - min) of one metric over several runs."""
    return sum(values) / len(values), max(values) - min(values)


def is_noise(runs_a, runs_b):
    """True when two configs differ by no more than the larger run-to-run spread."""
    (mean_a, spread_a), (mean_b, spread_b) = mean_and_spread(runs_a), mean_and_spread(runs_b)
    return abs(mean_a - mean_b) <= max(spread_a, spread_b)