# Evaluation results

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

### Cases to review with the supervisor

| id | PR | Bot finding | Reference issue | Match | Verdict | Justification |
|---|---|---|---|---|---|---|
| 4 | 94376 | `factories.py:351` Bare except Exception hides errors; consider catching specific exceptions. | - | none | low-value | Test factory wraps a chained dict lookup in except Exception: pass; any lookup error silently yields None. True but harmless in test setup code; narrowing to AttributeError would be a nit. |
| 5 | 94376 | `factories.py:356` Bare except Exception hides errors; consider catching specific exceptions. | - | none | low-value | Test factory ignores any error from float(client_sample_rate), so an invalid test value is silently skipped. True, and could hide a test mistake, but limited to test setup code. |
| 8 | 93824 | `flusher.py:65` Potential division by zero: if max_processes is falsy, self.num_processes can be zero, causing i % self.num_processes to raise ZeroDivisionError. | - | none | incorrect | max_processes falls back to len(buffer.assigned_shards) when falsy (`self.max_processes = max_processes or len(buffer.assigned_shards)`), and the modulo only runs inside a loop over assigned_shards, so the claimed ZeroDivisionError cannot occur. |
| 10 | 93824 | `__init__.py:433` Documentation not updated for the new "--flusher-processes" option, which changes user-facing behavior. | - | none | incorrect | The option is documented only by its own help text, which this PR adds in the same code change; no separate documentation page for it exists in this repository (searched the repo for the option name), so the claim that documentation was not updated is false. |
| 23 | 95633 | `__init__.py:121` The addition of the 'thread-queue-parallel' mode changes the CLI's user-facing behavior but no documentation under docs/ appears to be updated. Add or update documentation accordingly. | - | none | low-value | No documentation page describing the consumer modes exists in this repository (searched for the existing mode 'batched-parallel': all 9 matching files are Python source); the PR adds the new choice value without describing it, and the existing help text is unchanged. True but minor, since consumer modes are not documented outside the code. |
| 26 | 95633 | `test_results_consumer.py:1780` Syntax error: function definition missing return type after '->' | - | none | incorrect | The real code has a return annotation after '->' in the PR diff, so the reported syntax error does not exist; possibly caused by a chunk truncated mid-line (to be confirmed in the failure analysis). |
| 27 | 80168 | `detector.py:49` Changed return type of public function process_detectors; confirm backward compatibility is handled and deprecation is documented. | 80168-R2 | ambiguous | low-value | Same code change as 80168-R2 (stale docstring) but the finding only asks to confirm compatibility; the PR already updates the callers, so the comment raises no concrete problem. |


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

## Known limitations
- Small set: 7 PRs and 22 reference issues. The reference comments are partial and have no line numbers, so matching is semantic. The set has duplicates (93824-R2 and R4) and at least one comment not tied to the final diff (94376-R2), so recall cannot reach 100%.
- One run per condition at temperature 0: the gaps between 6, 2 and 0 matches are indicative, not statistically tested. Outputs vary between runs.
- Labeling: experiment 0 (initial) was labeled by the team with a draft from an AI assistant and no second labeler. The rerun, experiment 1 and experiment 2 were pre-filled by an AI assistant and are to be reviewed by the team; the matches behind the headline figures should be re-read by a second person.
- Retries on free-tier rate limits are included in the token and cost figures (2 failed attempts in the rerun, 1 in experiment 1, 16 in experiment 2).
- The Sentry playbook comes from the current Sentry AGENTS.md files, which postdate some of the PRs; conventions that postdate a PR are judged low-value.
- Splitting by file can hide dependencies between files.
- The initial experiment 0 was assembled from several partial runs, the code changed between them, and the model saw only part of two large diffs (PR 95633: 44%, PR 80168: 46%). It is kept as a documented starting point and replaced by the rerun.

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
- With 30 pairs the agreement estimate is imprecise (roughly 78% to 99%).
- The judge is slightly lenient: it can credit a finding that targets the right code but a different defect, so absolute precision may be a little inflated. All configurations are judged by the same judge, so comparisons between them are less affected.
- The pairs come from word-overlap sampling, not from the natural distribution of findings.
- Spot check: of 12 random judged matches from the bare config, 10 were clearly the same defect, 1 was borderline and 1 was a false match, consistent with the 93% validation agreement. Absolute precision may be inflated by a few points; comparisons between configs are less affected because the same judge scores all of them.