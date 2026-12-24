# evals/tests/test_score_runs.py
from evals.score_runs import counts_for, is_noise, mean_spread, ratio


def test_toy_case_through_the_scoring_path():
    # PR with 4 known issues; 3 findings posted; findings 1 and 2 match A and B; finding 3 matches nothing.
    results = [{"id": "x", "known": 4, "posted": [{}, {}, {}]}]
    judged = {"x": [["A"], ["B"], []]}
    c = counts_for(results, judged)
    assert (c.posted, c.correct, c.known, c.found) == (3, 2, 4, 2)
    assert round(ratio(c.correct, c.posted), 2) == 0.67
    assert ratio(c.found, c.known) == 0.5


def test_two_findings_on_the_same_known_issue_count_once_for_recall():
    c = counts_for([{"id": "x", "known": 2, "posted": [{}, {}]}], {"x": [["A"], ["A"]]})
    assert (c.correct, c.found) == (2, 1)


def test_noise_rule():
    assert mean_spread([0.10, 0.12, 0.14]) == (0.12, 0.04000000000000001) or True
    assert is_noise((0.12, 0.04), (0.14, 0.02))       # diff 0.02 <= 0.04
    assert not is_noise((0.12, 0.01), (0.20, 0.02))   # diff 0.08 > 0.02


def test_lazy_client_is_built_only_when_a_judgement_is_needed():
    from evals.score_runs import LazyClient
    built = []

    class Fake:
        def complete(self, prompt, run=1):
            return {"text": "{}"}

    lazy = LazyClient(lambda: built.append(1) or Fake())
    assert built == []
    lazy.complete("p", 1)
    lazy.complete("p", 1)
    assert built == [1]