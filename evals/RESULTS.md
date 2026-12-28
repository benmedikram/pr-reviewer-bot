# Evaluation results

# Week 3 results (47 Martian PRs + 5 seeded PRs, Gemini 3.5 Flash Lite)

## Overview
One command scores a bot configuration on a fixed set of pull requests with known issues: the runner
(`evals/run.py`) reviews each PR three times, an LLM judge matches findings to known issues, and
`evals/score_runs.py` reports precision, recall, F1 and cost with mean and spread over runs.
Key result so far: **the first version of the team playbook (AGENTS.md) and of the Skills did not improve
the reviews; they cut recall by 10 to 13 points without changing precision** (table below).

## Dataset
- **47 usable PRs, 159 known issues** from the Martian Code Review Bench (sentry 7 PRs / 22 issues,
  grafana 10 / 25, calcom 10 / 41, discourse 10 / 41, keycloak 10 / 30). 3 of the 50 Sentry-file entries
  are excluded (two have no real PR, one has mis-attributed comments; see `EXCLUSIONS.md`). Discourse
  entries are commits. All 47 diffs were fetched (0 failures).
- **5 seeded PRs** on the sandbox fork (benmedikram/click #13 to #17), each with one known defect written
  before the PRs existed (`evals/seeded/known.json`). Total: **52 PRs, not the 55 of the guide**, because of the exclusions.
- **Split (seed 2026, `evals/split.json`):** 37 dev PRs (128 issues), **10 held-out PRs (31 issues), sealed until
  week 7** and never used for tuning or analysis, and an **ablation set of 30 dev PRs** (111 issues; calcom 7,
  discourse 8, grafana 7, keycloak 4, sentry 4) with at most 800 changed lines.
- 4 PRs have more than 800 changed lines; the bot posts a summary only for them (no findings by design). They hold
  11 of the 159 issues (7%) and are not in the ablation set. Recall on the full set is therefore capped at about 93%.

## Method
- **Reviewer model:** `gemini-3.5-flash-lite` (free tier, about 500 requests per day), temperature 0.
  The production bot uses `gpt-oss-120b` on Groq, whose free tier (100 requests per day) would have made the
  4-config ablation take about 47 days. The ablation therefore measures the effect of context **on Gemini**,
  not on the production model. Costs are computed from the measured tokens at the production reference price
  ($0.15 / $0.60 per million input / output tokens).
- **Pipeline:** same as the bot: lock files dropped, PRs above 800 changed lines skipped, chunks of at most 6000
  characters, one call per chunk, findings filtered to changed lines, then the guards (confidence at least 0.7,
  at most 5 findings per PR).
- **Configs:** `bare` (generic prompt), `agents` (+ general playbook `evals/playbooks/general_AGENTS.md`), `skills`
  (+ the bot's Skills), `full` (+ the `read_file` tool, using the bot's own tool loop), and `agents_v2`
  (playbook after the error analysis).
- **Runs:** 3 per config. Even at temperature 0 the three runs differ (for example 5, 5, 4 posted findings on one PR),
  so a run-to-run spread exists.
- **Metrics (`evals/metrics.py`):** micro-aggregated over PRs. Precision = findings matched to at least one known
  issue / findings posted. Recall = distinct known issues matched / known issues. Spread = maximum minus minimum over runs.
- **Noise rule:** a difference between two configs smaller than the larger of their two spreads is called noise.
- **Judge:** see the section "LLM judge" below.

## Ablation (30 PRs, 3 runs per config)
| Config | Precision | Recall | F1 | Cost per PR |
|---|---|---|---|---|
| bare | 0.660 (±0.020) | 0.321 (±0.009) | 0.432 (±0.012) | $0.00184 |
| agents | 0.656 (±0.024) | 0.216 (±0.036) | 0.325 (±0.038) | $0.00214 |
| skills | 0.675 (±0.053) | 0.195 (±0.027) | 0.303 (±0.032) | $0.00223 |
| full | 0.721 (±0.027) | 0.219 (±0.018) | 0.336 (±0.024) | $0.00253 |
| agents_v2 (tuned on these PRs, 2 runs) | 0.642 (±0.034) | 0.243 (±0.000) | 0.353 (±0.005) | $0.00232 |

Spread is shown as ± (maximum minus minimum over the 3 runs).

Reading (differences against `bare` unless stated):
- `agents` and `skills`: precision is noise (-0.004 and +0.015); recall falls by 0.105 and 0.126, far above the
  spreads; cost rises 16% and 21%.
- `skills` against `agents`: precision +0.019, recall -0.021, F1 -0.022, all inside the spreads, so **noise**:
  the Skills add nothing measurable to the playbook alone.
- `bare` often reaches the cap of 5 findings per PR (11 findings dropped in run 1), which slightly holds its recall
  back; the real gap to `agents` is therefore a little larger.
- `full` against `bare`: precision +0.061 (real), recall -0.102 (real), F1 -0.096 (real); cost +37%. 
`full` against `agents`: precision +0.065 (real), recall +0.003 and F1 +0.011 (noise). 
`full` against `skills`: precision +0.046 and recall +0.024 are noise; F1 +0.033 is at the edge of the spread (0.032), so we do not count it as demonstrated. Tools raise precision a little but do not bring the recall lost to the playbook back.
- Tool use in `full`: the model rarely used the file-reading tool. Over 3 runs x 30 PRs (90 PR-runs) it made 17 reads in total, in 11 PR-runs (12%); no read was refused; 4 diff chunks fell back to the plain (no-tool) path because the tool loop gave no usable answer; 537 model calls (about 6 per PR-run). With so few reads, the precision gain of `full` cannot be attributed to file reading: it may come from the combination of playbook, Skills and a different number of findings, which this ablation does not separate.
- `agents_v2` (2 runs only, so its spreads are underestimated; it was tuned on the error analysis of these same
  30 PRs, so its row is optimistic): against `bare`, precision -0.018 (noise), recall -0.078 and F1 -0.079 (real);
  against `agents`, precision -0.014, recall +0.027 and F1 +0.028, all noise. The playbook v2 did not recover the
  recall lost to the playbook v1, even though it makes the model post more findings (44 against 36 in run 1).
  The effect of "prefer fewer findings" in the v1 is therefore not confirmed as the main cause; what costs recall
  was not isolated. A check on dev PRs outside the ablation set was not done.

## Error analysis
Details, tag definitions and before/after counts: `error_analysis.md`. Before (playbook v1): wrong findings were mostly
`speculative` (19 of 50); missed issues were `silent` (9) and `subtle` (9) out of 30. The playbook v1 told the model to
prefer fewer findings and to lower its confidence, and the model produced 37 raw findings against 72 for `bare`.
After (playbook v2, 2 runs): `agents_v2` finds 2 of the 30 missed issues (silent 0 of 9, subtle 1 of 9,
cross_file 0 of 6, suppressed 1 of 6), against 4 for `bare` and 0 for `agents`. This is no evidence that the v2 fixed the misses.

## Seeded PRs
Configs `bare_seeded`, `agents_seeded` and `agents_v2_seeded` (same model and settings as the ablation, 3 runs each, scored with `python evals/score_runs.py bare_seeded agents_seeded agents_v2_seeded --runs 3 --expect 5`).

| Config | Precision | Recall | F1 | Cost per PR |
|---|---|---|---|---|
| bare_seeded | 1.000 (±0.000) | 1.000 (±0.000) | 1.000 (±0.000) | $0.00013 |
| agents_seeded | 1.000 (±0.000) | 1.000 (±0.000) | 1.000 (±0.000) | $0.00020 |
| agents_v2_seeded | 1.000 (±0.000) | 1.000 (±0.000) | 1.000 (±0.000) | $0.00023 |

Every config found all 5 seeded defects in all 3 runs, with one finding per PR and identical file and line in every
run. We checked the 5 findings of `bare_seeded` run 1 by hand against `evals/seeded/known.json`: all 5 describe the
planted defect. This set is **not discriminating**: each PR is one small file with one textbook defect (inverted
branches, unclosed file, `shell=True`, a test that mocks the function under test), so every configuration reaches
the ceiling, and 5 PRs would move recall in steps of 20 points anyway. What it does show: the pipeline works end to
end on PRs that are not in the public benchmark (so the model cannot have memorised them), and the playbooks do not
make the model miss obvious defects. It says nothing about subtle defects, which is where the ablation shows the
differences.

## Reproduce one row
Two levels of reproduction.

**A. Score a row from the committed outputs (no API key, no quota).** The run outputs and the judge's
verdicts are committed under `evals/out/<config>/`, so a row can be recomputed from a clean checkout:

```
git clone https://github.com/benmedikram/pr-reviewer-bot.git
cd pr-reviewer-bot
python -m venv venv
venv\Scripts\activate              # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python evals/score_runs.py bare --runs 3
```

Expected output (checked on a fresh clone without `.env` or cache):

```
bare     P 0.660 (±0.020) | R 0.321 (±0.009) | F1 0.432 (±0.012) | cost/PR $0.00184 (±0.00000)
```

Several configs can be given in one command (`python evals/score_runs.py bare agents skills --runs 3`);
every config after the first is compared with the first and labelled `noise` or `real`.

**B. Re-run a configuration from the model (needs keys and free-tier quota).**
Set `GEMINI_API_KEY` (reviewer and judge) and `GITHUB_PERSONAL_ACCESS_TOKEN` (read-only, public repositories; used to download diffs and, for the `full` config, to read files at the PR head commit) in `.env` or the environment.
The eval code imports the bot's prompt module, which creates a Groq client at import time: set `GROQ_API_KEY` to
any value (for example `unused-for-evals`; no call is made to Groq). Langfuse prints an authentication warning
and disables itself; this is harmless.

```
python evals/fetch_diffs.py                       # diffs of all 52 PRs go to evals/diffs (not committed)
python evals/run.py --config configs/bare.yaml --runs 3 --daily-limit 490
python evals/score_runs.py bare --runs 3
```

A configuration needs about 520 model requests (3 runs, 30 PRs), roughly one day of the free tier
(about 500 requests per day per model). `run.py` stops cleanly at the daily limit and resumes with the
same command; finished PRs are skipped and answered requests are served from `evals/cache`.
To redo a configuration from scratch, delete `evals/out/<config>` (and `evals/cache` to avoid cached answers).
A re-run is not byte-identical, because the model varies between runs even at temperature 0.

**Reproduction test (28 December 2026).** Fresh clone of `main`, empty cache, `bare` re-run for 1 run (183 model
requests, none cached) and re-judged from scratch: P 0.650, R 0.288, F1 0.399. The 3 original runs gave P 0.652 to
0.672, R 0.315 to 0.324 and F1 0.426 to 0.437. Precision is inside the reported spread (0.660 +/- 0.020), but
recall and F1 are 0.027 below the lowest original run (32 known issues found instead of 35 or 36 of 111). The
criterion "a re-run lands within the reported spread" is therefore **not met** for recall and F1. A spread
estimated from 3 runs underestimates the real run-to-run variation (the reviewer and the judge are not
deterministic; we did not check whether the hosted model changed between the two dates). With the re-run as a
fourth observation the spread of `bare` is 0.036 for recall and 0.038 for F1. Every difference called "real" in
the ablation table stays larger than that (the smallest is `agents_v2`, recall -0.078 against `bare`), and the
differences called noise stay noise, so the conclusions hold. The reported spreads are lower bounds.

Tests: `pytest -q` (all tests) and `pytest evals/tests/test_metrics.py -q` (toy case: 3 posted, 2 correct, 2 of 4 known found gives precision 0.67 and recall 0.50).

## Limitations (week 3)
- The ablation uses Gemini 3.5 Flash Lite; the production model is gpt-oss-120b. Conclusions about context may not transfer.
- 30 PRs, 111 known issues, 3 runs: spreads are estimated from three values.
- The judge is slightly lenient and its 30 validation labels are not independent of an LLM (see below). The error-analysis
  causes were also drafted by an AI assistant.
- The known-issue lists are partial: some plausible defects reported by the bot count as wrong (`valid_extra`, 14 of 50
  wrong findings in the sample), so measured precision is a lower bound.
- The 4 PRs over 800 changed lines are excluded from the ablation; recall on the full set is capped at about 93%.
- The held-out set was not used.
- The spread over 3 runs is a lower bound: a re-run of `bare` from a clean checkout fell below the range of the original runs on recall and F1 (see "Reproduce one row").

## LLM judge

**Role.** Each review finding is matched to the known issues of its pull request by a second model call
("same defect?"). One call per PR: the judge receives all known issues (A, B, C...) and all findings
(1, 2, 3...) and returns, for each finding, the known issues it describes. A finding counts as correct
if it matches at least one known issue; a known issue counts as found if at least one finding matches it.
Precision, recall and F1 are computed from these counts (`evals/metrics.py`, tested on a toy case).

**Setup.** Judge model: `gemini-3.1-flash-lite`, temperature 0, JSON output. It is not the model that
writes the reviews (`gemini-3.5-flash-lite`). Prompt: `evals/judge.py`. A finding matches only if it points
to the same defect (same root cause); the same code with a different defect, or a vague comment, does not match.

**Validation.** 30 (finding, known issue) pairs drawn from the bare-prompt runs (10 close, 10 medium, 10 distant
by word overlap), 15 labelled "same" and 15 "different".
- Agreement with the labels: **93.3%** (28/30), Cohen's kappa **0.87** (bar: 85%).
- Both disagreements are false matches (judge says "same", label says "different"): P06 and P28.
  The judge never rejected a pair that the labels accepted.

**Limitations.**
- The 30 validation labels were pre-labelled by an AI assistant (Claude) and checked by the authors.
- With 30 pairs the agreement estimate is imprecise (roughly 78% to 99%).
- The judge is slightly lenient: it can credit a finding that targets the right code but a different defect, so absolute precision may be a little inflated. All configurations are judged by the same judge, so comparisons between them are less affected.
- The pairs come from word-overlap sampling, not from the natural distribution of findings.
- Spot check: of 12 random judged matches from the bare config, 10 were clearly the same defect, 1 was borderline and 1 was a false match, consistent with the 93% validation agreement.

# Week 1 results (Sentry only, gpt-oss-120b)

## Summary

Same model, same 7 Sentry PRs (22 reference issues), same chunking, same pipeline code; only the prompt changes. Scoring rules: `SCORING.md`. Strict matches are the headline figures; lenient = strict + ambiguous.

| Exp. | Condition | Findings | Precision (strict) | Recall (strict) | Precision (lenient) | Recall (lenient) | Cost per PR |
|---|---|---|---|---|---|---|---|
| 0 (rerun) | Click playbook | 45 | 2/45 = 4.4% | 2/22 = 9.1% | 3/45 = 6.7% | 3/22 = 13.6% | $0.0062 |
| 1 | Generic prompt, no playbook | 104 | 6/104 = 5.8% | 6/22 = 27.3% | 9/104 = 8.7% | 8/22 = 36.4% | $0.0044 |
| 2 | Sentry playbook | 28 | 0/28 = 0.0% | 0/22 = 0.0% | 0/28 = 0.0% | 0/22 = 0.0% | $0.0046 |
| 0 (initial, superseded) | Click playbook, partial runs, 2 PRs truncated | 28 | 0/28 = 0.0% | 0/22 = 0.0% | 1/28 = 3.6% | 1/22 = 4.5% | $0.0051 |

| Exp. | actionable | low-value | incorrect | Share incorrect | Tokens in / out | Model calls | Run date (UTC) | Bot commit |
|---|---|---|---|---|---|---|---|---|
| 0 (rerun) | 2 | 10 | 33 | 73% | 133,945 / 38,703 | 46 | 2026-12-12 | a6bfe7f |
| 1 | 6 | 22 | 76 | 73% | 68,763 / 33,562 | 46 | 2026-11-16 | d94eaf1 |
| 2 | 0 | 11 | 17 | 61% | 106,805 / 26,762 | 46 | 2026-11-29 | 4ebae9a |

Run records: `runs/exp0_click_run2.json`, `runs/exp1_generic_run1.json`, `runs/exp2_sentry_run1.json`. Scoring sheets: `scoring/exp0_click_run2.csv`, `scoring/exp1_generic_run1.csv`, `scoring/exp2_sentry_run1.csv`. Failure analysis: `FAILURE_ANALYSIS.md`.

### Setup common to the three runs
Model `openai/gpt-oss-120b` (Groq free tier), temperature 0, one run per condition. Every PR got the same diff and the same chunks in each run (checked with `evals/check_run.py`), chunks of at most 6000 characters, no truncation. The pipeline code is identical between the three commits (`git diff` on `reviewer/` and `evals/run_experiment.py` is empty). Playbooks: Click's AGENTS.md (27 rules) and a Sentry playbook built from Sentry's own AGENTS.md files (SHA-256 in the run record). Anti-leakage rule: no rule was written because of a reference comment. Per-call latency was not compared for these runs.

### Findings
1. A generic prompt beats both playbooks on recall: 6 of 22 reference issues, against 2 and 0. All six actionable findings of experiment 1 are benchmark matches.
2. Precision is low in every condition (6% or below); about three findings in four are wrong or do not apply, whatever the prompt.
3. Playbook rules crowd out bug-finding. Playbook findings are mostly rule applications (changelog entries, imports inside functions, test factories, style). The Click rule on CHANGES.md produced 8 of the 45 findings of the rerun, all incorrect because Sentry has no CHANGES.md (its CHANGES file is generated at release).
4. Rules fire mechanically: a polling-loop exit judged as branching logic in a test, placeholder e-mails on example.com judged as customer identifiers, `builtins.type` judged as a typing mistake.
5. Cost is not a differentiator: $0.004 to $0.006 per PR on the free-tier model.
6. 15 of the 16 reference issues missed by every run are visible in the code the model received; half are low-severity nits. See `FAILURE_ANALYSIS.md`.

### Method notes
- Matching is manual, by description, because the reference comments have no line numbers.
- Verdicts were assigned to every emitted finding in the three runs (the sampling rule of 2026-11-28 was not applied; see `SCORING.md`).
- Labeling of the rerun, experiment 1 and experiment 2: the sheets were pre-filled by an AI assistant that read the files at the head of each PR and checked repository conventions (Python version, changelog, test factories), then reviewed by the team.


## Experiment 0, initial run (superseded by the rerun above)

Setup: model openai/gpt-oss-120b (Groq free tier, temperature not set), playbook = AGENTS.md of benmedikram/click (27 rules), 7 scored Sentry PRs from the Martian Code Review Bench (MIT), 22 reference issues, 28 findings. Run date: 2026-10-05; assembled from several partial runs because of rate limits. Run record: `runs/exp0_click_playbook.md`. Labeled sheet: `scoring/exp0_click_playbook.csv`. All 28 rows: `scoring/exp0_click_playbook_table.md`.

### Scored set and exclusions
The official Sentry file has 10 entries; 7 are scored. Full record: `EXCLUSIONS.md`.

| Entry | Reason excluded |
|---|---|
| #1 "Enhanced Pagination Performance for High-Volume Audit Logs" | No real PR behind it (mirror repo, no `original_url`, reviewed commit not in the repo). |
| #5 "Replays Self-Serve Bulk Delete System" | Dataset note: no such PR, a mix of many PRs. |
| getsentry/sentry#92393 "Evict spans during insert" | Reference comments are about `OptimizedCursorPaginator`. The diff touches only spans code (Lua script, `spans/buffer.py`, consumers, span tests) and does not contain "Paginator". The comments repeat those of entry #1, so they appear mis-attributed. |

Effect: PRs 8 to 7, reference issues 26 to 22, findings 32 to 28. A heuristic check (`evals/check_labels.py`) and manual confirmation of the four flagged comments found no other PR whose reference comments describe different code.

### Benchmark scores (against the reference issues)

| Matching | Precision | Recall |
|---|---|---|
| Strict (same underlying defect) | 0/28 = 0.0% | 0/22 = 0.0% |
| Lenient (strict + ambiguous) | 1/28 = 3.6% | 1/22 = 4.5% |

The only ambiguous pair is the finding on PR 80168 about the changed return type of `process_detectors` (a compatibility question) and reference 80168-R2 (the docstring says it returns a list, but it returns a dict). Both start from the same code change but describe different issues, so it is not a strict match.

### Manual assessment of each finding (independent of the benchmark)

| Verdict | Findings |
|---|---|
| actionable | 0 |
| low-value (true but trivial, or a question without a concrete problem) | 13 |
| incorrect (false claim, or a rule that does not apply to Sentry) | 15 |
| unsure | 0 |

| Category | incorrect | low-value | actionable |
|---|---|---|---|
| changelog | 9 | 0 | 0 |
| signature-compat | 0 | 8 | 0 |
| bare-except | 1 | 2 | 0 |
| docs | 1 | 1 | 0 |
| type-hint | 0 | 2 | 0 |
| other | 2 | 0 | 0 |
| secret | 1 | 0 | 0 |
| syntax-error | 1 | 0 | 0 |
| **Total** | **15** | **13** | **0** |

An unmatched finding is not automatically wrong: the reference set is partial.

### Observations (preliminary; the full failure analysis follows separately)
- 17 of 28 findings (61%) come from two Click-specific rules: a CHANGES.md entry per change (9) and a compatibility question on signature changes (8). Sentry has no CHANGES.md; its root CHANGES file appears to be generated from PR titles. A third Click rule (documentation updates) produced 2 more.
- Seven of the eight signature findings ask the same question about newly added parameters; none raised a concrete problem.
- In PR 94376 the bot flagged two `except Exception: pass` blocks (rows 4 and 5, judged low-value, test setup code) in the same code block as the `if client_sample_rate:` check described by reference 94376-R1, and did not report that defect.
- Some incorrect findings are reasoning errors despite available context: the claimed ZeroDivisionError in PR 93824 (row 8) ignores `max_processes or len(buffer.assigned_shards)`, defined a few lines above in the same diff; the "hard-coded secret" in PR 67876 (row 7) is a placeholder value in a mocked response.
- The "syntax error" on PR 95633 (row 26) is incorrect; a chunking artifact is suspected (files were truncated at 6000 characters) and is to be confirmed.

### Cost and reproducibility
Model calls for the 7 scored PRs: 42 attempts (33 succeeded, 9 failed on rate limits); 107,539 input and 33,140 output tokens. Costs are computed from token counts at $0.15 / $0.60 per million input / output tokens, without a caching discount; the free tier was used, so nothing was billed. Failed attempts carry no cost.

| PR | Cost |
|---|---|
| 94376 | $0.005783 |
| 67876 | $0.002318 |
| 93824 | $0.008988 |
| 77754 | $0.002570 |
| 80528 | $0.003157 |
| 95633 | $0.009204 |
| 80168 | $0.003993 |
| **Total** | **$0.036013** |
| **Average** | **$0.005145** |

PRs 93824 and 95633 cost more because they needed retries and several calls (large diffs split by file).

Diffs are cached byte-for-byte (`evals/diffs/`, not committed) with SHA-256 hashes in `evals/diff_hashes.txt`. Latency per model call (successful calls): median 14.1 s, mean 17.8 s, max 58.2 s.

### Earlier superseded reading
The first report counted 1 match out of 32 findings and 26 reference issues (3.1% precision, 3.8% recall) on 8 PRs, at $0.006956 per PR. It was revised because: PR 92393 was excluded; the match on PR 80168 is no longer counted as strict; and the match definition was made stricter. The earlier cost figure also included the 39 traces of a first run with the wrong playbook (superseded) and PR 92393. That first report also stated that 31 of 32 findings came from two rules; the labeled data gives 17 of 28.

## Known limitations (week 1)
- Small set: 7 PRs and 22 reference issues. The reference comments are partial and have no line numbers, so matching is semantic. The set has duplicates (93824-R2 and R4) and at least one comment not tied to the final diff (94376-R2), so recall cannot reach 100%.
- One run per condition at temperature 0: the gaps between 6, 2 and 0 matches are indicative, not statistically tested. Outputs vary between runs.
- Labeling: experiment 0 (initial) was labeled by the team with a draft from an AI assistant and no second labeler. The rerun, experiment 1 and experiment 2 were pre-filled by an AI assistant and are to be reviewed by the team.
- Retries on free-tier rate limits are included in the token and cost figures (2 failed attempts in the rerun, 1 in experiment 1, 16 in experiment 2).
- The Sentry playbook comes from the current Sentry AGENTS.md files, which postdate some of the PRs; conventions that postdate a PR are judged low-value.
- Splitting by file can hide dependencies between files.
- The initial experiment 0 was assembled from several partial runs, the code changed between them, and the model saw only part of two large diffs (PR 95633: 44%, PR 80168: 46%). It is kept as a documented starting point and replaced by the rerun.
