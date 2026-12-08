// The AI report (overview, section 4.4). Build: python src/report_build.py  (or make report)
// Counts come from results/ (written by src/ai_log_check.py); what a log entry says is quoted from the
// log itself, never retyped.
#import "lib.typ": *

#let final = sys.inputs.at("final", default: none)
#assert(final != none, message: "build with python src/report_build.py, which passes the hash of tag final")

#let use = rows("/results/ai_use_by_member.csv")
#let wrong = rows("/results/ai_mistakes_by_member.csv")
#let check = "/results/ai_log_check.txt"
#let members = ("Ayla", "Abdelrahman", "Ali", "Jacques", "Yomna")

// The rows of a log: the cells of every table line that starts with an entry id.
#let log(path) = read(path).split("\n").filter(l => l.match(regex("^\\| [A-Z][A-Z0-9]*-M?\\d+ \\|")) != none).map(l => l.trim().trim("|").split(" | ").map(c => c.trim()))
#let use-log = log("/ai/use_log.md")
#let mistakes-log = log("/ai/mistakes_log.md")
#let entry(table, id) = {
  let r = table.find(r => r.at(0) == id)
  assert(r != none, message: "no log entry " + id)
  r
}
// Log text as it is written, with `code` set as code.
#let md(s) = s.split("`").enumerate().map(((i, part)) => if calc.odd(i) { raw(part) } else { part }).join()
#let use-cell(id, col) = entry(use-log, id).at(col)
#let quote-use(id, col) = md(use-cell(id, col))
#let n-use(who) = use.filter(r => r.who == who).map(r => int(r.entries)).sum(default: 0)
#let n-wrong(who, col) = int(row(wrong, "who", who).at(col))
#let total(col) = wrong.map(r => int(r.at(col))).sum()

#show: setup.with(title: "py-logic2cell · AI report")
#set heading(supplement: [section])

#align(center)[
  #text(size: 9pt, fill: luma(80))[CSCE 3304 Digital Design II · Fall 2026 · Project 1 · Group GC1 · Option 3]
  #v(0.2em)
  #text(size: 18pt, weight: "bold")[py-logic2cell: AI report]
  #v(0.1em)
  Yomna Othman · Jacques Elia · Ayla Saleh · Ali Khattab · Abdelrahman Eid
]
#v(0.2em)
#pending([What this document is.], [It is assembled from the two logs the project kept,
  #f("ai/use_log.md") (#grab(check, "use log: (\\d+) entries") entries) and #f("ai/mistakes_log.md")
  (#grab(check, "mistakes log: (\\d+) entries") entries), and from the checks on them in #f("results/"). Everything
  the logs record is reported here as the logs state it. Four things the handout asks for are not in any
  log and only the members can write them: what the tools cost, where time was saved and lost overall, the
  decision the group would never hand to an AI, and what it would do next time. Each has a marked place
  below, with what the logs do show.])

= What the AI did and what we did, part by part <parts>

AI was used as a development aid. No model runs when the tool runs, so the same input always gives the
same output (#f("AGENTS.md")). Assistants wrote code, explained code and tool output, and proposed commands;
members set the task, chose between alternatives, ran the checks and decided what was kept.

#data-table(
  columns: (17%, 1fr, 1fr),
  header: ([Part, member, \ log entries], [What the assistant wrote], [What the member did, as the log records it]),
  [*Option 1 generator* \ Ayla \ AS-001 to AS-014],
  [Series-order variants of a network; the split into stages; Euler orders with diffusion breaks; the
    layout router (outer lanes, jogs, met1 bridges only where li1 is full); the middle-band placer; the
    Table 6 comparison; the Liberty writer and the design-level flow.],
  [Reviewed the placer's plan against the handout before any code (AS-006); asked for diagrams of a
    routing idea first (AS-008); worked the truth tables of the test cells by hand (AS-009); ran DRC, LVS,
    RC-LVS, abutment and simulation on every cell; rebuilt the six reference cells after each change to
    see that they had not moved; reverted one experiment in full (AS-014).],
  [*Characterization* \ Abdelrahman \ A-001 to A-007],
  [The characterizer and its validation against the HD Liberty; SA and SB from the layout; the test
    cells' Liberty files; Table 6 timing; SPM mapped onto HD plus our cells.],
  [Checked the first version step by step (A-001: #md(use-cell("A-001", 6).split(";").slice(0, 2).join(";"))); chose
    the grid source of each cell that has no HD cell (A-005); ran every flow himself. Tests the assistant
    wrote went to #f("ai/drafts/") for a member to review and move, because an assistant may not edit
    #f("tests/").],
  [*Option 2 analysis* \ Ali \ M2-001 to M2-013],
  [The Liberty parser, the redundancy classes, the cost function, cut classes, the area model, the
    ranking, the request and Liberty writers, the real-cell intake, the 30% experiment, the demo.],
  [Was interviewed on his plan first and agreed every design choice before code (M2-003:
    #quote-use("M2-003", 5)); had a first draft rewritten until he could explain it (M2-009); compared the
    cost function with Option 1's on every non-constant four-input function (M2-003).],
  [*Option 2 mapping* \ Jacques \ J-001 to J-011],
  [The Table 1 flow and the extended-library mapper; Table 5; the greedy selection, the curve and the
    best-of-both report; gate-level simulation with three broken cases.],
  [Corrected generated shell syntax before keeping it (J-002); restored a runner the assistant had changed
    when the fault was a local link (J-004); refused a fast path that checked one design only (J-004 in
    the mistakes log); reproduced Table 1 as the test of the flow.],
  [*Integration* \ Yomna \ Y-001 to Y-010],
  [`make all` from a clean checkout; met1 routing and stack sizing for the candidate cells; Option 2's
    intake of the delivered cells; power; PPA and the design loop; the cellweaver comparison.],
  [Ran the whole flow from a fresh clone of `final` (Y-008); kept the swap search beside the greedy and
    not in its place (Y-003); kept an unfinished attempt on a branch and did not merge it (Y-009); read
    every number of the slides back from its file (Y-010).],
  [*Review after `final`* \ instructor \ MS-001 to MS-007],
  [A real equivalence check; an LVS verdict that reads the pin table; round-trip reporting; the
    reproducibility checks; a checker for these logs; the two report sources.],
  [Set each task from a written issue; compared every changed check with the committed results before
    keeping it; had the assistant edit #f("tests/") and said so in each change, which the project's own rule
    forbids an assistant to do unasked.],
)

#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right),
    header: ([Member], [Use-log \ entries], [Mistakes \ logged], [A weaker check would have missed it: yes],
      [no (it failed loudly)], [other]),
    ..(..members, "Shalan").map(m => (if m == "Shalan" [instructor (review)] else [#m], str(n-use(m)),
      str(n-wrong(m, "mistakes")), str(n-wrong(m, "weaker_yes")), str(n-wrong(m, "weaker_no")),
      str(n-wrong(m, "weaker_other")))).flatten(),
    table.hline(stroke: 0.4pt),
    [all], str(use.map(r => int(r.entries)).sum()), str(total("mistakes")), str(total("weaker_yes")),
    str(total("weaker_no")), str(total("weaker_other")),
  ),
  caption: [The two logs by member (#f("results/ai_use_by_member.csv"), #f("results/ai_mistakes_by_member.csv")).
    The last three columns split the mistakes by the log's own answer to "would a weaker check have missed
    it?".],
) <bymember>

= Tools, models and cost

#figure(
  data-table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, left, right, left, left),
    header: ([Tool and model, as logged], [Member], [Entries], [First], [Last]),
    ..use.sorted(key: r => r.first).map(r => (r.tool, if r.who == "Shalan" [instructor] else [#r.who], r.entries, r.first, r.last)).flatten(),
  ),
  caption: [Every tool and model in the use log (#f("results/ai_use_by_member.csv")).],
) <tools>

#let by-tool(name) = use.filter(r => r.tool.contains(name)).map(r => int(r.entries)).sum(default: 0)
Claude Code with Claude Opus 5.5 carries #by-tool("Claude Opus 5.5") of the
#use.map(r => int(r.entries)).sum() entries, and with them the layout, the characterization and most of the
analysis code. Copilot in VS Code was used for the first Liberty parser, for diagnosing the container and
for the Table 5 flow; Gemini for the first mapping scripts; Claude Sonnet 5.5 for the mapping, selection
and gate-level simulation flow.

#pending([Cost: for the members to supply.], [Neither log records what a session cost: tokens, a
  subscription, or the share of the budget the instructor set. Each member should add the plan or budget
  used and an estimate per tool. The review after `final` was done in one Claude Code session and its cost
  is likewise not in a file of this repository.])

= How we described tasks, and how we checked the output

*How tasks were described.* The "What you asked" column shows three habits.
A task names the handout section and the deliverable it serves, not only the code wanted: for example
A-001, "#quote-use("A-001", 4)", and AS-010, "#quote-use("AS-010", 4)".
A plan comes before code where the design is open: M2-003 began as an interview, AS-006 as a plan reviewed
against the handout, AS-008 as diagrams.
And #f("AGENTS.md"), written before any code, gives the assistant the project's conventions, the list of
checks, and eleven things it must never do, so a task does not have to repeat them.

*How output was checked.* The "How you checked it" column never says that the code was read and looked
right. It names a run. Six kinds of check recur:

- *The real tool on the real case.* Every cell goes through Magic, Netgen and ngspice; every Liberty file
  through Yosys 0.33. M2-008: "#quote-use("M2-008", 6)".
- *Nothing else moved.* After a change to the router the six reference cells are rebuilt and compared byte
  for byte (AS-002); after new options were added to the writers the default runs reproduce the committed
  files (M2-010).
- *Every case, where every case is small enough.* M2-003: "#md(use-cell("M2-003", 6).split(";").first())".
- *A limit set before the run.* A-M01 was caught by a 0.5% limit on the change between two runs that was
  chosen before the faster run was made.
- *By hand, once.* The arcs of two cells (A-001) and the truth tables of four (AS-009).
- *From nothing.* The whole flow from a fresh clone of `final` (Y-008).

*What the mistakes log says about those checks.* Of the #total("mistakes") mistakes logged,
#total("weaker_yes") are marked as ones a weaker check would have missed, and #total("weaker_no") failed
loudly on their own (@bymember). The first group is the reason for the checks above: in most of them every
other check passed, and one specific check, usually DRC, a byte-for-byte comparison or a run on the full
library, showed the fault.

= How we applied the rules of section 4.3

#data-table(
  columns: (22%, 1fr, 1fr),
  header: ([Rule], [How it was applied], [Where it fell short]),
  [1. Pass or fail comes from check scripts],
  [`make check`, `make test` and the per-cell checks decide; a cell whose response is not "pass" is not
    used in a mapping (#f("src/hd/real_cells.py")).],
  [Two scripts could not fail in the way their names promised: the equivalence check compared a network
    with itself, and LVS accepted two exchanged input pins (MS-M01, MS-M04). Both said "pass" for a month or more.
    They were replaced after `final`, and every earlier result passed the replacements.],
  [2. Every number comes from a file the flow wrote],
  [Tables and logs are in #f("results/"); the README names the file behind each number; both reports are
    compiled from those files and hold no result typed by hand (#f("report/lib.typ")).],
  [The slides once said that every function tried builds; a sweep then showed that of
    #rows("/results/coverage.csv").len() classes only the
    #rows("/results/coverage.csv").filter(r => r.stages == "1" and r.status == "placed").len() that are one
    stage did (Y-M03). The claim was the assistant's summary and had no file behind it.],
  [3. Every check fails on a broken case],
  [Each check has a case built to break it (technical report, section 4.1); a broken case that does not
    fail is itself a test failure.],
  [The broken case of the equivalence check replaced the tool call by a function that returned a fixed
    answer, so it could not notice that the real tool was never asked the question (MS-M01). Broken cases
    now run the real tools.],
  [4. AI must not change checks, broken cases or the PDK],
  [#f("AGENTS.md") forbids it; the PDK and the given files are read-only links that are not committed;
    tests written by an assistant go to #f("ai/drafts/") and a member moves them.],
  [It is a rule the assistant is told, not one the system enforces: nothing mounts #f("tests/") read-only.
    One change shows the risk: an assistant edited the tool runner when the fault was a local link, and it
    was restored by hand (J-003 in the mistakes log). After `final` the reviewer had the assistant edit
    #f("tests/"), by decision and on record in each change.],
  [5. Every member can explain every part],
  [A draft the member could not explain was rewritten (M2-009); explanations were asked for before code
    (AS-008) and checked against traces when they sounded wrong (AS-M05, AS-M15).],
  [No file can show this; it is shown in the demo. The logs record that explanations given by the
    assistant were wrong several times while the code was right (AS-M05, AS-M15, AS-M16).],
)

*The logs themselves* are checked by #f("src/ai_log_check.py"), which `make test` runs. As of commit
#grab(check, "as of commit (\\w+)"): #grab(check, "broken references: (\\d+)") references in the logs point at
something the repository does not have (three use-log entries that were never written, and one branch
with its commit that was never pushed). They are listed in #f("ai/open_references.md") for their authors to
close:

#data-table(
  columns: (auto, 1fr),
  header: ([Reference], [What the check found]),
  ..grab-all(check, "(?m)^  open\\s+(\\S+): (.*)$").map(c => (raw(c.at(0)), md(c.at(1)))).flatten(),
)

Of #grab(check, "merges left out\\): (\\d+)") commits,
#grab(check, "with an AI trailer: (\\d+)") carry the trailer #raw("AI-assisted: <tool>/<model>"),
#grab(check, "cited by a use-log entry: (\\d+)") more are cited by a use-log entry, and
#grab(check, "neither: (\\d+)") have neither, so for those the record cannot say whether an assistant was
used (#f("results/ai_log_check.txt"), #f("results/ai_commit_audit.csv")).

= The five most instructive AI mistakes <five>

Chosen from the #total("mistakes") in the log for what each one says about checking. The first three columns
are the log's own words.

#let m(id, lesson) = {
  let r = entry(mistakes-log, id)
  ([*#r.at(0)* \ (#r.at(1))], md(r.at(2)), md(r.at(3)), md(r.at(4)), lesson)
}
#{
  set par(justify: false)
  show table: set text(size: 7.9pt)
  data-table(
    columns: (9%, 1.25fr, 1.1fr, 0.9fr, 1fr),
    header: ([Entry], [What was wrong], [How it was caught], [Would a weaker check have missed it?], [What it teaches]),
    ..m("MS-M01", [A check that cannot fail is worse than no check, and a broken case that does not run the
      real tool proves only that the test harness works. The fault lay in what the check asked, not in
      any line that looked wrong.]),
    table.hline(stroke: 0.3pt),
    ..m("AS-M12", [A plausible number is the dangerous one. "No change" was accepted because it was the
      hoped-for answer; a second quantity that should have moved with it, the slack, gave it away.]),
    table.hline(stroke: 0.3pt),
    ..m("A-M01", [Set the limit before the run. A speed-up is a change of method and needs its own
      comparison with the old result, entry by entry, not a check of the summary.]),
    table.hline(stroke: 0.3pt),
    ..m("AS-M03", [The assistant was wrong about the tool and the tool was wrong for the purpose. The
      observation was logged and the pass rule was left as it was; it became MS-M04. A logged oddity in a
      checker is a task, not a note.]),
    table.hline(stroke: 0.3pt),
    ..m("Y-M03", [An assistant's summary generalizes from the cases it was shown. A claim about "every"
      case needs a run over every case, and the sweep that settled it took one command.]),
  )
}

Two of the five were caught by something set up in advance, a limit and a sweep, and one by a second
number that disagreed with the first. The other two are about checks that could not fail. One of them was
noticed at the time and left as it was (AS-M03), and both were put right only when a person read the check
and broke a netlist by hand, a month later.

= One decision we would never hand to an AI

#pending([For the members to write.], [The handout asks for the group's own decision and the check that
  would catch an AI getting it wrong. The logs suggest a candidate, offered here as a draft and not as the
  group's position.])

*Candidate: what counts as a pass.* An assistant may write the code of a check; it should not decide what
the check accepts. Each time that decision was left to generated code or to the assistant's reading of a
tool, the result was a check that passed too easily: `cec` given one network (MS-M01), LVS accepted on
one line of Netgen's output (AS-M03, MS-M04), the round trip passed from a library cut down to one cell,
and a requirement the assistant read into Checkpoint 2 that the handout does not make (AS-M13).

*The check that catches it:* a broken case that runs the real tool end to end, written by a member, and
never a replacement of the tool by a function. If a nand is swapped for a nor in a mapped netlist and the
equivalence check still passes, the pass rule is wrong, whoever wrote it. The project's tests now hold
such a case for the equivalence check and for LVS (#f("tests/m2/test_table5.py"),
#f("tests/cell/test_layout_checks.py")).

= Where AI saved time and where it cost time

#pending([For the members to write.], [The logs record what was asked and how it was checked, not how
  long anything took or would have taken without an assistant. What they do record is below.])

*Cost, on record.*
J-001: "#md(entry(mistakes-log, "J-001").at(2))".
Y-M02: "#md(entry(mistakes-log, "Y-M02").at(2))".
J-003: an unrequested code change that had to be found and undone.
Y-M05: "#md(entry(mistakes-log, "Y-M05").at(2))".
And the largest: the equivalence check reported a pass on every mapping from early November until the
review in December, so every table that said "equivalence: pass" rested on nothing for that time. All the
mappings did turn out to be equivalent; that was luck in the sense that the check played no part in it.

*Saved, on record.* The logs do not measure it. They show where the assistant's work was kept almost as
written and the checks passed at once, which is mostly the code with a hard external judge: the layout
router under DRC and LVS (Ayla's entries, where a wrong rule shows up as counted errors), and the writers
whose output Yosys either imports or refuses. A-M01 also records a 5.8 times faster characterizer with
198 of 198 values unchanged, and Y-007 a cell that went from a 90-minute timeout to a 12-minute build.

= Agentic system (section 4.2)

Not applicable. The tool contains no model and makes no model call: Option 2's selection is a greedy
search and `make loop` is ordinary code (#f("src/hd/loop.py")), so there is no logged run of an agent to
explain. Every use of AI was a member working with an assistant, as recorded in the use log.

= What we would and would not hand to an AI next time

#pending([For the members to write.], [What follows is what the two logs support, as a starting point.])

*Would hand over again:* code whose result an external tool judges on every run. The generator has
#n-wrong("Ayla", "mistakes") logged mistakes, more than any other part, and those in the layout code were
stopped by DRC, RC extraction, a guard in the drawing code or a byte-for-byte comparison before anything
was delivered, with one exception that was found by reading the code (AS-M07). Also:
parsers and writers with a strict consumer (Yosys, OpenSTA), and the first diagnosis of a tool's error
message.

*Would not hand over:* the pass rule of a check (@five); statements about what has been verified, which
need a run and not a summary (Y-M03); explanations of why a number is what it is, which were wrong
several times while sounding right (AS-M05, AS-M15, AS-M16) and should be read off a trace; and any speed-up
of a measurement without a comparison against the slow version (A-M01).

*Would do differently:* give every log entry its commit when it is written.
#grab(check, "name no commit: (\\d+)") use-log entries name none, and three were never written, so part of
the record this report rests on cannot be traced to code.
