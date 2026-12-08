# Open references in the AI logs

References in `ai/use_log.md` and `ai/mistakes_log.md` that point at something this repository does not
have, and that only their author can supply. `src/ai_log_check.py` passes when every broken reference is
listed here, and fails when one listed here is no longer broken: remove the row when you close it.

| Reference | Cited by | What is missing | Who can close it |
|---|---|---|---|
| `AS-013` | AS-M12, AS-M13 (mistakes log) | No entry AS-013 in the use log. The two mistakes are about `design_level.py` reading the OpenSTA report and about which Table 4 rows Checkpoint 2 requires, so the entry is the session that wrote the design-level flow. The use log goes from AS-012 to AS-014 | The author of the AS entries: write the entry (date, tool and model, what was asked, what was kept, how it was checked, commit) |
| `AS-016` | AS-M14 (mistakes log) | No entry AS-016 in the use log. The mistake is the sizing name `"t3"` where Appendix A says `"stack"`, so the entry is the session that added Tutorial 3 sizing. The use log stops at AS-014 | The same author |
| `AS-020` | AS-M15, AS-M16 (mistakes log) | No entry AS-020 in the use log. The two mistakes are about a21oi's pull-up order and about where HD puts o22ai_1's and maj3_1's input contacts, so the entry is a session comparing our layouts with HD's | The same author |
| `5f103ba` | Y-009 (use log) | The commit is not in this repository: not on any branch here or on the remote | The author of Y-009: push the commit, or say in the entry that the work was discarded |
| `any-function-wip` | Y-009 (use log) | The branch that holds 5f103ba was never pushed. It is the attempt to build any 4-input function in several stages, which issue #2 asks for again | The author of Y-009: push the branch |

Not broken, but worth knowing: use-log entries that name no commit are counted in
`results/ai_log_check.txt`. Some are right to have none (Y-008 and Y-010 kept no code). The others should
name the commit that holds what was kept.

## Commits without an AI trailer

`AGENTS.md` asks for the trailer `AI-assisted: <tool>/<model>` on every AI-assisted commit. History is
not rewritten to add it. `results/ai_commit_audit.csv` lists every commit with its trailer, if any, and
the use-log entries that cite it; `results/ai_log_check.txt` gives the totals. A commit without a
trailer that a use-log entry cites is accounted for by that entry. A commit with neither is either work
done without AI, or AI-assisted work that is on record nowhere: only its author can say which.
