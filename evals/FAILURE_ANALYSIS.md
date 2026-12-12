# Failure analysis: reference issues missed by all runs

Scope: the 22 reference issues of the 7 scored Sentry PRs. Across the three comparable runs (experiment 0 rerun with the Click playbook, experiment 1 generic, experiment 2 Sentry playbook), 6 reference issues are matched strictly by at least one run and **16 are missed by every run**. The 6 found: 94376-R1, 77754-R1, 93824-R2, 80528-R1, 80168-R1, 80168-R3 (all found by the generic prompt; the Click playbook found 2 of them, the Sentry playbook none).

Labeling: causes were drafted by an AI assistant after reading the code at the head of each PR, and are to be reviewed by the team. "Visible" means the defect is in the final PR code the model received; chunk boundaries were not checked per issue.

## Causes (16 issues)

| Cause | Count | Issues |
|---|---|---|
| Style, naming or documentation nit | 5 | 77754-R2, 77754-R3, 95633-R1, 95633-R2, 80168-R2 |
| Subtle logic (control flow, which variable is passed) | 3 | 94376-R3, 67876-R1, 93824-R5 |
| Reasoning across distant lines or files | 3 | 67876-R3, 77754-R4, 80528-R2 |
| Domain knowledge (OAuth, multiprocessing internals) | 2 | 67876-R2, 93824-R3 |
| Plain visible inconsistency, simply not reported | 1 | 93824-R1 |
| Duplicate of another reference (one finding matches one reference) | 1 | 93824-R4 |
| Not in the final diff (comment targets an earlier commit) | 1 | 94376-R2 |

By severity: High 2 (67876-R3, 93824-R3), Medium 7, Low 7.

## What this says

1. **The model is not blind: 15 of 16 misses are visible in the code it received.** Only 94376-R2 cannot be found from the final PR (no `hash()` or cache key exists at its head), which is a dataset limitation to report, not a bot failure.
2. **Half of the misses are low-severity nits** (naming, typos, magic numbers, docstrings). A reviewer that targets bugs will not report them and arguably should not; recall on this subset is partly a matter of the benchmark's scope.
3. **The two High-severity misses need knowledge or distance:** `multiprocessing` process classes (93824-R3) and a conditionally set key read 130 lines later (67876-R3). These are the cases where surrounding-code access (Week 2) and security-review Skills could help, and where the playbook alone cannot.
4. **One miss is a plain failure:** 93824-R1 (`shard` vs `shards` tags, 15 lines apart in one function). It shows run-to-run variance and the limit of one pass at temperature 0.
5. **Playbooks did not help recall.** The generic prompt found 6 issues, the Click playbook 2 and the Sentry playbook 0, because the playbook rules (changelog, imports, test style) crowd out bug-finding. Precision stays at 6% or below in all conditions, so the finding is that rules written for style produce style findings.

## Caveats

- One run per condition at temperature 0, 22 reference issues: the differences between 6, 2 and 0 are indicative, not statistically tested.
- The reference set contains duplicates (93824-R2 and R4) and at least one comment not tied to the final diff (94376-R2); recall is therefore capped below 100%.
- The 6 versus 2 versus 0 comparison uses one labeler's decisions (AI-drafted, to be reviewed).
