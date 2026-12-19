import pytest

from evals.judge import agreement, build_prompt, cohen_kappa, parse_judgement


def test_prompt_lists_issues_by_letter_and_findings_by_number():
    p = build_prompt(["first bug", "second bug"], [{"file": "a.py", "line": 3, "message": "oops"}])
    assert "A. first bug" in p and "B. second bug" in p and "1. [a.py:3] oops" in p


def test_parse_judgement_reads_letters_and_ignores_unknown_ones():
    text = '{"matches": [{"finding": 1, "known": ["A", "c", "Z"]}, {"finding": 2, "known": []}]}'
    assert parse_judgement(text, 2, 3) == [{0, 2}, set()]  # "Z" is out of range, "c" is accepted


def test_parse_judgement_missing_finding_means_no_match_and_bad_json_is_none():
    assert parse_judgement('{"matches": [{"finding": 1, "known": ["A"]}]}', 2, 1) == [{0}, set()]
    assert parse_judgement("not json", 2, 1) is None
    assert parse_judgement('{"other": 1}', 2, 1) is None


def test_agreement_and_kappa_on_a_case_computed_by_hand():
    pairs = [(True, True), (False, False), (True, False), (False, False)]
    assert agreement(pairs) == pytest.approx(0.75)
    assert cohen_kappa(pairs) == pytest.approx(0.5)  # po=.75, pe=.5*.25+.5*.75=.5 -> (.75-.5)/.5