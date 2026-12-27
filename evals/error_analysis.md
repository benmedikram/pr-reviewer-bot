# Error analysis (before / after)

Sample: wrong findings of agents, skills and bare (3 runs each, de-duplicated by PR, file and line),
50 drawn at random; known issues that `agents` never found in 3 runs, 30 drawn at random. Ablation PRs only.

## Tag definitions

Each wrong finding and each missed issue gets exactly one tag.

### Wrong findings (posted, but not a known issue)
| Tag | Meaning |
|---|---|
| speculative | The finding says "might / could / may" and depends on code that is not visible in the diff (for example a hypothetical null, a provider that may be missing, an assumed caller). |
| misread | The finding describes the code incorrectly: the function exists, the test is intentionally written that way, the value is not user input, and so on. |
| valid_extra | A plausible real defect that is not in the reference list. It is a gap in the reference set, not a mistake of the bot, so it makes measured precision a little too low. |
| style | A remark about form or convention (naming, hardcoded string, React key, redundant code) rather than a bug. |
| duplicate | The same defect pattern already reported in another finding of the sample. |

### Missed known issues (never found by `agents` in 3 runs)
| Tag | Meaning |
|---|---|
| silent | `agents` posted no finding at all on that PR in any run (column `agents_findings_on_pr_3runs` = 0). The model said nothing. |
| subtle | `agents` posted other findings on the PR, but missed this fine-grained defect that is visible in the diff (arithmetic, race condition, stale value, wrong comparison). |
| cross_file | Seeing the defect requires code outside the diff (a base class, a function signature, a route file, framework behavior). |
| suppressed | A style, naming, message-wording or convention remark that the playbook tells the model not to report. The miss is expected, not a failure. |

Note: when `agents` posted nothing on a PR, `silent` was chosen over `subtle`, even if the defect is also subtle.


## Before (playbook v1)
Wrong findings (50): speculative 19, valid_extra 14, misread 10, style 5, duplicate 2.
Missed known issues (30): silent 9, subtle 9, cross_file 6, suppressed 6.

## Fixes (playbook v2)
1. speculative: report a defect only with a concrete trigger visible in the diff.
2. silent and subtle: review hunk by hunk, include non-source files, check unintended value changes.
Not fixed on purpose: suppressed (style remarks stay excluded) and valid_extra (a gap of the reference set).
Also removed from v1: "prefer fewer findings" and "lower your confidence", which made the model hold back.

## After (playbook v2)
Method (short version, chosen for lack of time): we count how many of the same 30 missed issues the config `agents_v2` finds, with `python evals/after_misses.py agents_v2 --runs N` (judged matches, same judge as the ablation). The wrong findings of `agents_v2` were **not** re-tagged.

How to read the number: the 30 issues were selected because `agents` never found them, so any other configuration will find a few by run-to-run variation alone. For reference, `bare` (no playbook) finds 4 of the 30 (3, 4 and 2 per run). `agents` finds 0 of 30 by construction (checked: the script gives 0). Only a clear gap above the `bare` figure would count as an effect of the playbook v2. The playbook v2 was written from the analysis of these same PRs, so the result is optimistic.

Result (2 runs): `agents_v2` finds 2 of the 30 missed issues (run 1: 2, run 2: 1): silent 0 of 9, subtle 1 of 9, cross_file 0 of 6, suppressed 1 of 6. This is below the 4 of 30 found by `bare` and far from the target (the 9 silent misses are unchanged), so the fixes of the playbook v2 are **not shown to work**. The wrong findings were
not re-tagged (see the method above).
