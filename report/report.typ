// Technical report (overview, section 5.3). Build: python src/report_build.py  (or make report)
// No result is typed here: see report/lib.typ.
#import "lib.typ": *

#let final = sys.inputs.at("final", default: none)
#assert(final != none, message: "build with python src/report_build.py, which passes the hash of tag final")

// ---- the files the report reads ---------------------------------------------------------------
#let recheck = rows("/results/recheck.csv")
#let rt = rows("/results/round_trip.csv")
#let t6 = rows("/results/table6_vs_hd.csv")
#let t5 = rows("/results/table5_real.csv")
#let best = rows("/results/table5_best_real.csv")
#let total = row(best, "design", "total")
#let curve = rows("/results/hd/curve_real.csv")
#let classes = rows("/results/hd/cut_classes.csv")
#let aigs = rows("/results/aig_sizes.csv")
#let anode = rows("/results/hd/a_node.csv")
#let cands = rows("/results/hd/candidates.csv")
#let real = rows("/results/hd/real_cells.csv")
#let freq = rows("/results/hd/frequency_vs_saving.csv")
#let greedy = rows("/results/hd/greedy.csv")
#let nor3 = rows("/results/nor3_sizings.csv")
#let cover = rows("/results/coverage.csv")
#let rules = rows("/results/design_rules.csv")
#let model = json("/results/hd/area_model.json")
#let use = rows("/results/ai_use_by_member.csv")

#let passed = rt.filter(r => r.round_trip == "pass")
#let forced = rt.filter(r => r.round_trip == "forced only")
#let placed = cover.filter(r => r.status == "placed")
// the sweep places the classes whose network is small enough and records the others as not tried
#let tried = cover.filter(r => r.status != "not tried")
#let tried-most = calc.max(..tried.map(r => int(r.transistors)))
#let nets = "/results/networks.txt"
#let all-abc = classes.find(r => r.design == "all" and r.aig == "abc")
#let all-raw = classes.find(r => r.design == "all" and r.aig == "raw")
#let pitch = row(rules, "what", "gate pitch over a contacted column")
#let pitch-shared = row(rules, "what", "gate pitch over shared diffusion")
// both layouts of every Table 6 pair, measured from their shapes (src/cell/wider.py)
#let shapes = rows("/results/wider_than_hd.csv")
#let shape(cell, layout) = shapes.filter(r => r.cell == "dd2_gc1__" + cell and r.layout == layout).first()
#let hd-shapes = shapes.filter(r => r.layout == "hd")
#let cec-lines = (read("/results/table5_cec.txt") + read("/results/table5_real_cec.txt")).split("\n").filter(l => l != "")
#let um2 = [µm²]

#show: setup.with(title: "py-logic2cell · technical report")
#set heading(supplement: [section])

// ---- 1. title ----------------------------------------------------------------------------------
#align(center)[
  #text(size: 9pt, fill: luma(80))[CSCE 3304 Digital Design II · Fall 2026 · Project 1]
  #v(0.2em)
  #text(size: 19pt, weight: "bold")[py-logic2cell]
  #v(-0.3em)
  #text(size: 12pt)[From a Boolean function to an HD cell, and the cells worth adding]
  #v(0.1em)
  Group GC1 · Option 3 (Option 1 and Option 2, joined by the cell request and response of Appendix A)
  #v(0.1em)
  Yomna Othman · Jacques Elia · Ayla Saleh · Ali Khattab · Abdelrahman Eid
]
#v(0.3em)
#data-table(
  columns: (auto, 1fr),
  header: ([], []),
  [Use of AI], [As a development aid only. Assistants wrote and explained code under the rules of #f("AGENTS.md").
    No model runs when the tool runs, so the same input always gives the same output. Tools, as logged in
    #f("ai/use_log.md"): #use.map(r => r.tool).dedup().sorted().join("; "). The AI report is #f("report/ai_report.pdf").],
  [Tag `final`], [Commit #raw(final). This report describes the repository at the commit that holds it, which is
    `final`, the group's later commits on `main` (the frequency and per-design analysis redone on the final
    set, the AI logs, a one-command runner) and the review changes of @review. After `final` no layout, no
    Liberty file and no mapped area changed. Two checks were replaced by stricter ones, and every earlier
    result passed them.],
  [Status], [Sections 2 to 7 and the appendix are built from the files in #f("results/"). Section 8
    (Contributions) is a draft from the logs that the members have not yet agreed.],
)

#counter(heading).update(1)

= Introduction

A standard-cell library decides what a synthesis tool can build with. The sky130 high-density library (HD)
has #grab("/results/table4.txt", "exists: (\\d+)") of the
#grab("/results/table4.txt", "all 4 inputs used: (\\d+)") classes of functions that use four inputs, and
a designer who wants one more cell needs two things: a reason to believe the cell will be used, and a
layout that the rest of the flow accepts. This project builds both, and connects them.

*Option 1* turns a cell request (a Boolean function of up to four inputs) into a verified HD-compatible
cell: a static CMOS network, a transistor order along a common Euler path, a layout drawn with GDSfactory
inside HD's frame, Magic DRC, Netgen LVS on the plain and the RC-extracted netlist, abutment, a
transistor-level simulation, and a characterized Liberty cell and Verilog model.
*Option 2* looks for the cells worth asking for: it extracts and-inverter graphs from six designs,
enumerates every cut of up to four inputs with its truth table, groups the functions into classes, removes
those HD already covers, estimates what each remaining class would save, and measures the saving by
mapping the designs again with the new cells.
The two meet in the request and response of Appendix A: Option 2 writes requests, Option 1 answers each
with a cell or a reason, and Option 2 takes the delivered cells back in with their real areas.

What was built: #recheck.len() delivered layouts, all clean in DRC and matching in LVS and RC-LVS
(#f("results/recheck.csv")); #rt.len() of them with Liberty and Verilog views, of which ABC picks
#passed.len() freely from the whole reduced library (#f("results/round_trip.csv")); and a final set of
#real.len() new cells with which the six required designs map to
#total.new_best_um2 #um2 instead of #total.baseline_best_um2 #um2, #total.reduction_percent% smaller, every
mapping proven equivalent by ABC (#f("results/table5_best_real.csv")).
The saving is small and smaller than what the order of the cells in the library file moves the total
by; @area explains both. The generator gives every function of up to four inputs a
network (#f("results/networks.txt")), but of the #cover.len() classes of four-input functions it draws
#placed.len() of the #tried.len() it was tried on (#f("results/coverage.csv")), which is the main limit of
the work.

= Method

== Option 1: one request, one cell

One command per cell (`make demo IN=<request>`). The steps follow section 4 of the Option 1 handout.

+ *Request* (#f("src/common/request.py")). The expression is parsed and its truth table computed (bit _i_ is
  the output when input _k_ equals bit _k_ of _i_; input A is bit 0). A request whose table disagrees, or
  that has more than four inputs or more than one output, is refused.
+ *Network* (#f("src/cell/network.py")). If the function is negative unate in every input and has a factored
  form with at most three transistors in series, it is one stage: pull-down from the function (AND in
  series, OR in parallel), pull-up as its dual. Otherwise it is split into input inverters, one complex
  stage and an output inverter, whichever split has the fewest transistors. Every series order is kept as a
  variant, and every variant is checked at switch level for all input combinations, including that VPWR
  never reaches VGND.
+ *Sizing.* `hd`: every NMOS 0.65 µm and every PMOS 1.00 µm (for a reference cell, the widths of the
  installed cell). `stack`: each transistor of the output stage is multiplied by the depth of its series
  stack and folded to fit its row.
+ *Ordering.* Every common Euler path of the two rows (Uehara and vanCleemput), fewest diffusion contacts
  first; where none exists, up to three diffusion breaks, cut only in the row whose net changes.
+ *Drawing* (#f("src/cell/layout.py")). Inside the frame of #f("given/plan_hd.json"): rails, n-well and
  implants are never moved. The gate pitch is #pitch.value µm over a contacted column, set by
  #pitch.rule, and #pitch-shared.value µm over shared diffusion, set by #pitch-shared.rule.
  The table #f("results/design_rules.csv") names the rule behind each of its #rules.len() dimensions and compares it with
  the PDK deck. Wiring is on li1; met1 is used inside a cell only where li1 cannot route, and a plan on li1
  alone wins over a met1 plan of equal or smaller width.
+ *Verification* (#f("src/cell/verify.py"), #f("abutment.py")): Magic DRC in a row with tap cells, Netgen LVS
  and RC-LVS, abutment with tap, `inv_1` and fill (side by side, mirrored, flipped), and the layer check.
+ *Simulation* of the RC-extracted netlist in ngspice: every input combination, and every input toggled
  from every state.
+ *Characterization and views* (#f("src/cell/deliver.py")): SA and SB of every finger from the layout, every
  table on the grid of the HD cell with the same function (`inv_1`'s for a new function), then the Liberty
  cell, the Verilog model and the response.
+ *Use* (#f("src/cell/model_check.py")): the round trip of section 3.3. The cell's own function is mapped
  onto the reduced library plus the cell, with scripts A and B, and the result is compared with the
  function by ABC.

Choices. (a) Orders are tried narrowest lower bound first, in parallel, and an order whose bound is wider
than a plan already found is skipped. (b) All input pins stay in the npc band, as Table 2 of the handout
requires, even where HD itself does not; @cmp shows what that costs. (c) A net is moved to met1 only
after every order has failed on li1, so a cell that draws on li1 never changes when the met1 router does.

== Option 2: which cells to ask for

+ *Mapping baseline* (#f("src/map_library/table1.py")): the six required designs on the usable and the
  reduced HD library, with script A (`amap`, which matches structure) and script B (`&nf`, which matches the
  function of each cut), in Yosys 0.33.
+ *AIGs* (#f("src/aig/aigs.py")): each design as an and-inverter graph, as Yosys writes it (raw) and after
  ABC's `strash; dch; strash`.
+ *Cuts* (#f("src/cut_enum/")): every non-trivial cut of up to four leaves with its truth table and cone
  size. Each table is checked against an independent simulation before it is written.
+ *Classes* (#f("src/hd/cut_classes.py")): two cuts are one class when their tables are equal up to input
  order and output inversion; NPN classes are counted beside them. One occurrence is counted per root node.
+ *Redundancy* (#f("src/hd/redundancy.py")): each class against the full HD library, as Table 3 of the handout
  defines Exists, Exists with an inverter, Contained and New. Cell functions and areas are parsed from the
  Liberty file at run time.
+ *Cost and area* (#f("src/hd/cost.py"), #f("area_model.py")): the transistor count of the network Option 1
  would build, or of a Shannon split where Option 1's structure cannot build the class; then
  sites = ⌈#model.a + #model.b × transistors⌉, a line fitted to HD's own ×1 cells
  (#f("results/hd/area_model.json")).
+ *Ranking* (#f("src/hd/rank.py")): estimated saving per design = (AND nodes the occurrences cover) ×
  (the design's combinational area per AND node) − occurrences × (area of the new cell).
+ *Requests and Liberty* (#f("src/hd/request_writer.py"), #f("liberty_writer.py")): one request per candidate, and
  `hd_reduced.lib` with the new cells added. Until a cell is delivered its timing is a placeholder scaled
  from `inv_1`.
+ *Selection* (#f("src/hd/greedy.py")): candidates are tried in ranking order; one is kept only if the total
  over the six designs of the smaller of scripts A and B drops when the designs are mapped again.
+ *Real cells* (#f("src/hd/real_cells.py")): a delivered cell replaces its estimate only if its response says
  pass and its Liberty group has the requested name, pins and truth table. Then Table 5, the best of both
  scripts, the cell-by-cell curve, the 30% experiment, timing and power are measured again.

Choices. (a) The selection measures the best of both scripts, the area a designer would get, and not
either script alone. (b) The ranking is treated as a guess, because cuts overlap and share logic; only a
new mapping decides. (c) Expected values (Tables 1, 2 and 4 of the handout) appear only in tests, never in
the tool.

= Verification

== Every check and its broken case

Pass or fail comes from a script, and each check is shown to fail on a case built to break it
(#f("tests/"), run by `make test`).

#data-table(
  columns: (25%, 1fr),
  header: ([Check], [Broken case it must fail on]),
  [Request reader], [wrong truth table; five inputs; two outputs; unknown input; swapped bit order; wrong group prefix],
  [Switch-level network], [a deleted pull-up; a deleted pull-down; a wrong table],
  [Design-rule table], [a contact 0.045 µm from the gate],
  [DRC], [a diffusion overlap of contact of 0.03 µm (licon.5a)],
  [LVS], [a 5 nm gap in the output wire; two inputs attached to each other's transistors],
  [Abutment], [an n-well that stops short of the cell edge],
  [Layer check], [hvtp removed from the installed `nand2_1`],
  [Frame check], [a plan with the n-well moved up 0.1 µm],
  [Transistor-level simulation], [one pull-up deleted from the extracted netlist],
  [Characterizer], [tables indexed by the full ramp instead of the slew window: flagged; the stock ngspice: over the limit],
  [Model level (Verilog, Liberty)], [one wrong truth-table row in `cell.v`, and in the Liberty function],
  [Round trip], [a Liberty function that is not the request's: no map is the cell alone],
  [Tables 1, 2 and 4], [compared with the handout's numbers, which are held only in the tests],
  [Cut enumerator], [a corrupted truth table; a merge that ignores inverted edges; dominated cuts kept],
  [Redundancy checker], [every combinational HD cell, fed in as a candidate, must come out Exists],
  [Liberty writer], [a cell group left unclosed: Yosys 0.33 must refuse the file],
  [Equivalence of a mapping], [one kind of cell swapped, or deleted, in a mapped netlist: ABC itself must reject it],
  [Gate-level simulation], [a swapped cell in a netlist; an inverted cell model; a complemented Liberty function],
  [AI logs], [a mistake citing a missing entry; a commit that does not exist; a duplicate id],
)

== Two checks that were weaker than they read <review>

A review after `final` found two checks that could not fail in the way their names promised.
Both were replaced, and every earlier result was run through the replacement.

*Equivalence.* The mapping flow called ABC's `cec` on one network. With no second network `cec` compares
the network with itself, so every netlist was reported equivalent, and the broken case replaced the tool
call by a function that returned a fixed string. The check now writes two networks, the design before
mapping and the mapped netlist, cuts the registers and matches them by cell name, and runs `cec` on the
pair (#f("src/map_library/equiv.py")); its broken cases run the real tools. The mapping commands were not
touched, so every area is the one reported at `final`. Result: #cec-lines.filter(l => l.contains("PASS")).len()
of #cec-lines.len() mappings are equivalent (#f("results/table5_cec.txt"), #f("results/table5_real_cec.txt")).

*LVS.* Netgen prints "Circuits match uniquely." even when two input pins are attached to each other's
transistors; only its pin table marks the rows. The verdict now reads the pin table
(#f("src/cell/verify.py")). Every committed layout was checked again without rebuilding it:
#recheck.filter(r => r.same == "True").len() of #recheck.len() give the verdicts they were committed with
(#f("results/recheck.csv")).

The round trip was also relaxed: a cell passed if ABC used it from a library cut down to that cell. It is
now reported as the handout defines it, and the cut-down run is kept as its own column, "forced only"
(@rt).

= Results

== Option 1

// the table of results/differences_vs_hd.md: one row per reference cell
#let ref-cells = read("/results/differences_vs_hd.md").split("\n").filter(l => l.starts-with("| ") and not l.starts-with("| Cell")).map(l => l.trim("|").split("|").map(c => c.trim()))
#let pair(text) = text.split(" / ")
#figure(
  data-table(
    columns: (auto, auto, auto, auto, 1fr, auto, auto, auto),
    align: (left, left, left, center, left, left, left, left),
    header: ([Cell], [Frame], [Transistors], [Sites \ ours / HD], [Gate order, NMOS row \ ours / HD],
      [Gate pitch, µm \ ours / HD], [HD pins outside \ the npc band], [Slowest arc, ns \ ours / HD]),
    ..ref-cells.map(r => (raw(r.at(0)), r.at(1).replace("(0)", "").replace("(widths differ)", ""), r.at(2), r.at(5),
      r.at(6), r.at(7), pair(r.at(3)).at(1).replace("all in the npc band", "none").replace(" in a row band", ""),
      r.at(9))).flatten(),
  ),
  caption: [The six reference cells against the installed HD cells (#f("results/differences_vs_hd.md"), written
    from each cell's #f("report.json") and #f("results/timing_vs_hd.csv")). All of our input pins are on li1 in
    the npc band, and all wiring inside a cell is on li1. Timing is at the HD table point nearest 100 ps
    and 10 fF, both cells characterized by the same flow.],
) <ref>

#figure(
  data-table(
    columns: (1.55fr, 0.9fr, auto, auto, auto, auto, auto, auto),
    align: (left, left, center, center, center, center, right, right),
    header: ([Function], [Cell], [Sites \ ours / HD], [Breaks \ ours / HD], [met1 \ inside], [LVS \ vs HD],
      [Delay \ vs HD], [Slew \ vs HD]),
    ..t6.map(r => (
      raw(r.function), raw(short(r.cell)),
      if r.extra_sites == "0" [#r.sites_ours / #r.sites_hd] else [*#r.sites_ours / #r.sites_hd*],
      [#r.breaks_ours / #r.breaks_hd], r.met1_inside, r.lvs_vs_hd,
      [#signed(r.delay_diff_pct, 1)%], [#signed(r.slew_diff_pct, 1)%],
    )).flatten(),
  ),
  caption: [The #t6.len() test functions that have an HD cell (#f("results/table6_vs_hd.csv")). Delay and slew
    are the slowest arc at the HD table point nearest 100 ps and 10 fF, against the HD cell characterized
    by the same flow. Every frame matches HD's. LVS against HD fails only where our network differs from
    HD's by design (inner stages sized ×1, or another split into stages).],
) <t6>

#let wider = t6.filter(r => r.extra_sites != "0")
Of the #t6.len() functions, #(t6.len() - wider.len()) are as wide as HD and #wider.len() are wider
(#wider.map(r => raw(short(r.cell))).join(", ")). All #recheck.len() delivered cells have zero DRC errors and
match in LVS and RC-LVS.

#figure(
  data-table(
    columns: (auto, auto, 1fr, auto),
    align: (left, right, left, right),
    header: ([Cell], [Area, #um2], [What ABC uses instead], [Its area, #um2]),
    ..forced.map(r => (raw(short(r.cell)), r.our_area_um2, raw(r.abc_uses_instead), r.instead_area_um2)).flatten(),
  ),
  caption: [Round trip (#f("results/round_trip.csv")): #passed.len() of #rt.len() cells are chosen by ABC from the
    whole reduced library. These #forced.len() are correct and usable, but HD covers each more cheaply.],
) <rt>

#let cv = grab-all("/results/char_validation.txt",
  "(?m)^(\\w+)\\s+(\\d+)\\s+([\\d.]+)%\\s+([\\d.]+)%\\s+([\\d.]+)%\\s+[-+]?[\\d.]+%\\s+([-+][\\d.]+)% at (\\S+) (\\w+) slew ([\\d.]+) load ([\\d.]+)")
#let pw = grab-all("/results/power_validation.txt", "(?m)^\\s+(\\w+)\\s+internal median\\s+([\\d.]+)%\\s+leakage median\\s+([\\d.]+)%")
#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, 1fr, auto, auto),
    align: (left, right, right, right, right, left, right, right),
    header: ([Cell], [Entries], [Delay], [Transition], [Largest], [where], [Internal \ power], [Leakage]),
    ..cv.map(c => {
      let p = pw.find(p => p.at(0) == c.at(0))
      (raw(c.at(0)), c.at(1), c.at(2) + "%", c.at(3) + "%", c.at(5) + "%",
        [#c.at(6) #raw(c.at(7)), slew #c.at(8) ns, load #c.at(9) pF], p.at(1) + "%", p.at(2) + "%")
    }).flatten(),
  ),
  caption: [The characterizer against the shipped HD Liberty, median |error| per cell
    (#f("results/char_validation.txt"), #f("results/power_validation.txt")).],
) <cv>

Over all #grab("/results/char_validation.txt", "over (\\d+) entries") delay and transition entries the
median |error| is #grab("/results/char_validation.txt", "median \\|error\\| ([\\d.]+)% over")% against a limit
of #grab("/results/char_validation.txt", "\\(limit ([\\d.]+)%\\): PASS")%; with the stock ngspice it is
#grab("/results/char_validation_stock.txt", "median \\|error\\| ([\\d.]+)% over")% and fails.
#let out = "/results/char_validation_outliers.txt"
#let top = grab-all(out, "(?m)^\\w+\\s+\\w+\\s+cell_\\w+\\s+([\\d.]+)\\s+[\\d.]+\\s+([\\d.]+)\\s+([\\d.]+)\\s+\\+([\\d.]+)%\\s+\\+([\\d.]+)").first()
The largest errors in @cv are small differences on delays near zero:
#grab(out, "entries\\.csv\\): (\\d+ of \\d+)") entries are off by more than 20%, all at a load under 1.5 fF,
and the largest, +#top.at(3)%, is #top.at(4) ps on an HD delay of #top.at(2) ps at an input ramp of
#fix(top.at(0), 1) ns. Over all delay entries the difference is
#grab(out, "delay entries: median ([\\d.]+) ps") ps at the median and
#grab(out, "delay entries: median [\\d.]+ ps, largest ([\\d.]+) ps") ps at most (#f("results/char_validation_outliers.txt")).
Tutorial 4's SPM, mapped onto HD plus our cells, uses
#grab("/results/design_use.txt", "free: (\\d+) instances") of them and passes its testbench
(#f("results/design_use.txt")).

== Option 2 <res2>

#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right, right, right, right),
    header: ([Design], [ANDs \ raw], [ANDs \ ABC], [Cuts], [Classes], [of 4 \ inputs], [NPN], [NPN of 4 \ inputs],
      [Sequential \ area]),
    ..aigs.map(a => {
      let c = classes.find(r => r.design == a.design and r.aig == "abc")
      let n = row(anode, "design", a.design)
      (raw(a.design), a.ands_raw, a.ands_abc, c.cuts, c.classes, c.classes_4, c.npn_classes, c.npn_classes_4,
        [#fix(float(n.sequential_um2) / float(n.area_um2) * 100, 0)%])
    }).flatten(),
    table.hline(stroke: 0.4pt),
    [all six], [], [], all-abc.cuts, all-abc.classes, all-abc.classes_4, all-abc.npn_classes, all-abc.npn_classes_4, [],
  ),
  caption: [The required designs: AIG sizes (#f("results/aig_sizes.csv")), and the cuts and classes of the
    ABC-restructured AIGs (#f("results/hd/cut_classes.csv")). "Classes" are up to input order and output
    inversion. The last column is the share of the script A baseline that is flip-flops
    (#f("results/hd/a_node.csv")).],
) <designs>

#let t3(name) = {
  let of = cands.filter(r => r.table3 == name)
  let top = of.sorted(key: r => -int(r.occurrences)).first()
  (of: of, dropped: of.filter(r => r.decision == "drop"), top: top)
}
#let t3-row(label, name) = {
  let c = t3(name)
  let e = c.top
  (label, str(c.of.len()), str(c.of.map(r => int(r.occurrences)).sum()), str(c.dropped.len()),
    str(c.of.len() - c.dropped.len()),
    [#raw(e.truth_table) (#e.inputs inputs), #e.occurrences occurrences#if e.hd_cell != "" [: HD's #raw(e.hd_cell)]])
}
#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, 1fr),
    align: (left, right, right, right, right, left),
    header: ([Table 3 class], [Classes], [Occurrences], [Dropped], [Kept], [Most frequent example]),
    ..t3-row([Exists], "exists"),
    ..t3-row([Exists with an inverter], "exists_inv"),
    ..t3-row([Contained], "contained"),
    ..t3-row([New], "new"),
  ),
  caption: [Redundancy of the #cands.len() candidate classes against the full HD library
    (#f("results/hd/candidates.csv")).],
) <t3>

#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right, right, right, right, right),
    header: ([Design], [A: HD], [A: + new], [A], [B: HD], [B: + new], [B], [Best: HD], [Best: + new], [Best]),
    ..best.filter(r => r.design != "total").map(b => {
      let a = t5.find(r => r.design == b.design and r.script == "A")
      let s = t5.find(r => r.design == b.design and r.script == "B")
      (raw(b.design), fix(a.baseline_um2, 1), fix(a.new_cells_um2, 1), a.reduction_percent + "%",
        fix(s.baseline_um2, 1), fix(s.new_cells_um2, 1), s.reduction_percent + "%",
        [#fix(b.baseline_best_um2, 1) (#b.baseline_script)], [#fix(b.new_best_um2, 1) (#b.new_script)],
        strong(b.reduction_percent + "%"))
    }).flatten(),
    table.hline(stroke: 0.4pt),
    [total], [], [], [], [], [], [], fix(total.baseline_best_um2, 1), fix(total.new_best_um2, 1),
    strong(total.reduction_percent + "%"),
  ),
  caption: [Table 5 with the real areas of the six delivered cells, in #um2, and the reduction of each script
    and of the best of both (#f("results/table5_real.csv"), #f("results/table5_best_real.csv")). Every one of
    these mappings is equivalent to its design.],
) <t5>

#figure(
  data-table(
    columns: (auto, 1fr, auto, auto, auto, auto, auto, auto),
    align: (left, left, right, right, right, right, right, right),
    header: ([Cell], [Function], [Occurrences], [Estimated \ saving, #um2], [Sites \ est. / real], [Used],
      [Total after, #um2], [Reduction]),
    ..curve.filter(c => c.step != "0").map(c => {
      let q = row(freq, "cell", c.cell)
      let a = row(real, "cell", c.cell)
      (raw(short(c.cell)), raw(q.expression), q.occurrences, fix(q.estimated_saving_um2, 0),
        [#a.estimated_sites / #a.real_sites], q.instances, fix(c.total_best_um2, 1), fix(c.reduction_percent, 3) + "%")
    }).flatten(),
  ),
  caption: [The final set in the order the tool chose it, and the total best-of-both area after each cell is
    added, with real areas (#f("results/hd/curve_real.csv"), #f("results/hd/frequency_vs_saving.csv"),
    #f("results/hd/real_cells.csv")). "Used" counts instances over all designs and both scripts.],
) <final>

#figure(
  image("/results/hd/curve_real.png", width: 62%),
  caption: [The cell-by-cell curve of @final (#f("results/hd/curve_real.png")).],
) <curve>

#let est = row(rows("/results/table5_best.csv"), "design", "total")
With the areas estimated before any cell was built, the same six cells gave #est.new_best_um2 #um2
(#est.reduction_percent%, #f("results/table5_best.csv")): the estimates were wrong for four of the six cells
(@final) but the errors nearly cancel in the total. The selection itself is in #f("results/hd/greedy.csv"):
#greedy.len() candidates tried, #greedy.filter(r => r.decision == "kept").len() kept. A search that swaps one
chosen cell for one rejected cell after the greedy reaches
#grab("/results/hd/greedy_swap.txt", "swaps ([\\d.]+) um2") #um2 with estimated areas
(#f("results/hd/greedy_swap.txt")); it is reported beside the greedy and does not replace it.
Table 1 of the handout is reproduced exactly, and the test that holds its numbers passes
(#f("results/table1.csv")).

#let ppa = grab-all("/results/hd/ppa.txt",
  "(?m)^(\\w+)\\s+[\\d.]+ -> [\\d.]+ \\(([-+][\\d.]+)%\\)\\s+([\\d.]+) ->\\s+([\\d.]+) \\(([-+][\\d.]+)%\\)\\s+([\\d.]+) ->\\s+([\\d.]+) \\(([-+][\\d.]+)%\\)")
#let ppa-t = rows("/results/hd/ppa.csv")
#figure(
  data-table(
    columns: (auto, auto, auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right, right, right),
    header: ([Design], [Delay, ns \ HD], [Delay, ns \ + new], [Delay], [Power, mW \ HD], [Power, mW \ + new], [Power],
      [New cells' \ instances]),
    ..ppa.map(p => (raw(p.at(0)), p.at(2), p.at(3), p.at(4) + "%", p.at(5), p.at(6), p.at(7) + "%",
      ppa-t.filter(r => r.design == p.at(0) and r.library == "real").sorted(key: r => float(r.area_um2)).first().ours_instances)).flatten(),
  ),
  caption: [Worst path and power before and after the final set, by OpenSTA on the smaller of the two
    mappings of each design (#f("results/hd/ppa.txt"), #f("results/hd/ppa.csv")). Every data input has a driving
    cell (#raw(grab("/results/hd/ppa.txt", "driving cell sky130_fd_sc_hd__(\\w+),"))), every output
    #grab("/results/hd/ppa.txt", "output load ([\\d.]+) fF") fF and the clock a transition of
    #grab("/results/hd/ppa.txt", "and transition ([\\d.]+) ns") ns, as in Tutorial 4. Power is at a 10 ns clock
    and an activity of 0.1 on every net.],
) <ppa>

Total power changes by #grab("/results/hd/ppa.txt", "mW \\(([-+][\\d.]+)%\\)")%. Worst delay rises on
#ppa.filter(p => float(p.at(4)) > 0).len() of the #ppa.len() designs and falls on the others. Both scripts
map for area, so the worst delay is whatever the chosen cells give, and a change is the new cells' timing
only where they are on the path: a cell of ours is on the worst path of
#grab("/results/hd/ppa_delay.txt", "cell of ours on the worst path of the real library: (\\d+ of \\d+)")
designs, and on #grab("/results/hd/ppa_delay.txt", "within the scripts' change: (\\d+ of \\d+)") the change
is smaller than the change from script A to script B on the unchanged library
(#f("results/hd/ppa_delay.txt")). The largest, #ppa.filter(p => p.at(0) == "risc8").first().at(4)% on
#raw("risc8"), has none of our cells on either worst path: it is a different mapping.
Gate-level simulation of SPM and of Tutorial 2's multiplier on their mapped netlists:
#grab("/results/gls/gls.txt", "(\\d+ of \\d+) netlist/testbench runs PASS") runs pass, and each of the three
broken cases fails as it must (#f("results/gls/gls.txt")).

= Discussion

== Ordering (Option 1) <ordering>

#let breaks = t6.filter(r => r.breaks_ours != "0")
Every single-stage test function has a common Euler path, so no cell of one stage needed a diffusion
break. HD's own `a22oi_1` uses #row(t6, "cell", "dd2_gc1__a22oi_1").breaks_hd; ours uses none at the same
#row(t6, "cell", "dd2_gc1__a22oi_1").sites_ours sites. The breaks are all in multi-stage cells, where two
stages share no diffusion node to run on:
#breaks.map(r => [#raw(short(r.cell)) has #r.breaks_ours (HD #r.breaks_hd)]).join(", ").
At a break the diffusion ends half a contact and licon.5a past its last contact and starts again
diff/tap.3 later, so two contact centres sit where shared diffusion would have one, which is a little more
than one site per break. That accounts for `xor2_1`'s extra width
(#row(t6, "cell", "dd2_gc1__xor2_1").sites_ours sites against #row(t6, "cell", "dd2_gc1__xor2_1").sites_hd,
with one break and one gate column more than HD); `mux2_1` absorbs its two breaks and stays at HD's width.

== Comparison with HD (Option 1) <cmp>

#grid(
  columns: (1fr, 38%),
  gutter: 1.2em,
  [
    #let reordered = ref-cells.filter(r => pair(r.at(6)).at(0) != pair(r.at(6)).at(1))
    The six reference cells match HD's transistors, including every W and L, and its frame (@ref); the rows
    the handout marks "must match" all match. The differences are these.
    *Gate order* differs in #reordered.map(r => raw(r.at(0))).join(", "): another Euler path of the same
    network, which costs no width. *Pin position:* HD contacts an input of `o21ai_1` beside the PMOS row,
    and ours are all in the npc band. *Gate pitch* follows from that. *Capacitance on
    Y and on the inputs* differs by a few percent with the wiring. Of these, only the pin position costs
    area, and only in `o21ai_1`; none costs delay beyond the characterizer's own error (@cv).
    Among all the test cells of @t6, two kinds of difference cost something.

    *Area.* Four cells are wider than HD's. Both layouts of each were measured from their shapes
    (#f("results/wider_than_hd.txt")), and HD does three things the generator does not.
    It contacts an input outside the npc band, where Table 2 of the handout requires input pins: in
    #hd-shapes.filter(r => int(r.contacts_outside_band) > 0).len() of the #hd-shapes.len() cells, one of
    them `o21ai_1` (the figure: its third input is contacted beside the PMOS row).
    It bends gates between the rows, so that the two rows have different pitches and a contact fits
    where one row is tight: in #hd-shapes.filter(r => int(r.bent_gates) > 0).len() cells, among them
    `o22ai_1` (#shape("o22ai_1", "hd").bent_gates of its #shape("o22ai_1", "hd").columns gates), whose
    contacts are all in the band. Ours are straight, with one pitch for both rows.
    And it joins the gates of one input in poly and contacts them once: `maj3_1` has
    #shape("maj3_1", "hd").poly_contacts contacts for #shape("maj3_1", "hd").columns gates, where ours
    contacts each of its #shape("maj3_1", "ours").columns gates and every column is wider than
    #pitch.value µm, so HD's #shape("maj3_1", "hd").transistors transistors take less room than our
    #shape("maj3_1", "ours").transistors. `xor2_1` is another network:
    #shape("xor2_1", "ours").transistors transistors against HD's #shape("xor2_1", "hd").transistors, with one
    gate column and one diffusion break more (@ordering).

    *Delay.* Where a cell is as wide as HD its slowest arc is within
    #fix(calc.max(..t6.filter(r => r.extra_sites == "0" and r.lvs_vs_hd == "match").map(r => calc.abs(float(r.delay_diff_pct)))), 1)%
    of HD's when the networks are the same. Three multi-stage cells are faster,
    #t6.filter(r => float(r.delay_diff_pct) < -5).map(r => [#raw(short(r.cell)) #signed(r.delay_diff_pct, 1)%]).join(", "):
    their inner stages are ×1 where HD's are minimum width, so they drive the output stage harder at the
    price of more input capacitance. The wider cells are slower, by
    #wider.filter(r => float(r.delay_diff_pct) > 0).map(r => [#signed(r.delay_diff_pct, 1)% (#raw(short(r.cell)))]).join(", ").
  ],
  figure(
    image("/cells/dd2_gc1__o21ai_1/vs_hd.png", width: 100%),
    caption: [`o21ai_1`: ours (left, #row(t6, "cell", "dd2_gc1__o21ai_1").sites_ours sites) and HD's (right,
      #row(t6, "cell", "dd2_gc1__o21ai_1").sites_hd sites) (#f("cells/dd2_gc1__o21ai_1/vs_hd.png")).],
  ),
)

*Use.* The #forced.len() cells of @rt are the same finding seen from the mapper: where HD has a smaller
cell for the function, or covers it with two or three cells, ABC does not choose ours. That includes
`f0eef`, a cell of Option 2's own final set (@freq).
#let spm = "/results/design_ours_paths.txt"
Mapped onto HD plus our cells, SPM times at
#grab("/results/design_use.txt", "worst path ([\\d.]+) ns") ns against
#grab("/results/spm_design_level.txt", "(?m)^hd\\s+worst path ([\\d.]+) ns") ns on HD alone, but it is
not the same path: with our cells the worst path starts at an input, and the
#grab(spm, "buffers on it: (\\d+)") buffers ABC put on that input take
#grab(spm, "buffers on it: \\d+ \\(([\\d.]+) ns") ns of it, the one cell of ours on it
#grab(spm, "(?m)^worst\\s+hd_plus_ours(?:\\s+[\\d.]+){3}\\s+([\\d.]+)") ns. Between registers the design
times at #grab(spm, "(?m)^register to register\\s+hd_plus_ours\\s+([\\d.]+)") ns with our cells against
#grab(spm, "(?m)^register to register\\s+hd\\s+([\\d.]+)") ns without (#f("results/design_ours_paths.txt")).
The slower worst path is the buffering of one input in a different mapping, not the delay of our cells.

== Sizing (Option 1)

#let n3(sizing, pin, col) = float(nor3.find(r => r.sizing == sizing and r.view == "extracted" and r.pin == pin).at(col))
#let n3d(pin, col) = [#signed(change(n3("hd", pin, col), n3("stack", pin, col)), 1)%]
#let sch(view, pin, col) = float(nor3.find(r => r.sizing == "hd" and r.view == view and r.pin == pin).at(col))
#let hvt(pin, col) = change(sch("schematic, standard-Vt PMOS", pin, col), sch("schematic", pin, col))
#let n3hd = nor3.find(r => r.sizing == "hd" and r.view == "extracted")
#let n3st = nor3.find(r => r.sizing == "stack" and r.view == "extracted")
#grid(
  columns: (1fr, auto),
  gutter: 1.2em,
  [
    The two sizings of `!(A | B | C)`, both extracted and characterized on `nor3_1`'s grid, at the point
    nearest 100 ps and 10 fF. The stack sizing triples the width of the three PMOS in series, so the rise is
    a third to almost half faster. The NMOS do not change, so the fall is slower by the drain capacitance
    of nine PMOS fingers on Y. It costs #n3st.sites sites against #n3hd.sites
    (#n3st.area_um2 against #n3hd.area_um2 #um2) and doubles every input's capacitance, which slows whatever
    drives it.
  ],
  figure(
    data-table(
      columns: (auto, auto, auto, auto),
      align: (left, right, right, right),
      header: ([stack vs hd], [A], [B], [C]),
      [`cell_rise`], n3d("A", "cell_rise"), n3d("B", "cell_rise"), n3d("C", "cell_rise"),
      [`cell_fall`], n3d("A", "cell_fall"), n3d("B", "cell_fall"), n3d("C", "cell_fall"),
      [`rise_transition`], n3d("A", "rise_transition"), n3d("B", "rise_transition"), n3d("C", "rise_transition"),
      [input capacitance], n3d("A", "capacitance_pf"), n3d("B", "capacitance_pf"), n3d("C", "capacitance_pf"),
    ),
    caption: [#f("results/nor3_sizings.csv")],
  ),
)
*The one for a library* is the hd sizing, as the ×1 cell. At the same load the stack cell is a different
drive strength: #fix(float(n3st.area_um2) / float(n3hd.area_um2), 1) times the area for a rise that is still slower than its fall. A library
gets that from a larger drive and keeps its ×1 cell small, as HD does: its `nor3_1` is the hd sizing,
transistor for transistor.
*High-Vt PMOS.* On the hd sizing's schematic, with `pfet_01v8_hvt` and again with `pfet_01v8`, `cell_rise`
is #fix(hvt("A", "cell_rise"), 1)% (A), #fix(hvt("B", "cell_rise"), 1)% (B) and #fix(hvt("C", "cell_rise"), 1)%
(C) slower with the high-Vt device, and `cell_fall` moves by at most
#fix(calc.max(..("A", "B", "C").map(p => calc.abs(hvt(p, "cell_fall")))), 1)%. A rising nor3 output goes
through three high-Vt PMOS in series, which is where the high Vt costs most.

== Characterization (Option 1)

The largest error in @cv,
#grab("/results/char_validation.txt", "largest: ([-+][\\d.]+)% at")%, and the largest of every other cell, is
a `cell_fall` at the slowest input slew into the smallest load. There the output switches while the input
is still moving, so the delay is a small difference of two large times and a small shift is a large
percentage. Every input capacitance is within
+#fix(calc.max(..grab-all("/results/char_validation.txt", "(?m)^capacitance .*pF\\s+([-+][\\d.]+)% \\(limit").map(c => float(c.at(0)))), 1)%.
*Stock against fixed ngspice.* The stock BSIM4 code discards the effect of SA and SB (the distance from a
gate to the edge of its diffusion) on mobility. In the stress test the current ratio of a stressed to an
unstressed transistor is
#grab("/results/ngspice_builds.txt", "(?s)== dd2-layout-tools\\n.*?unstressed: ([\\d.]+)") with the fixed
build and #grab("/results/ngspice_builds.txt", "(?s)== dd2-ngspice-stock\\n.*?unstressed: ([\\d.]+)") with the
stock one (#f("results/ngspice_builds.txt")), and the median error moves across the limit.
*Design level.* With HD's six reference cells replaced by our characterization, SPM's worst path changes
by #grab("/results/spm_design_level.txt", "(?m)^ours\\s+worst path [\\d.]+ ns \\(([-+][\\d.]+)% against hd\\)")%
(#f("results/spm_design_level.txt")).
#let pv = "/results/power_validation.txt"
*Power* is measured and written into the Liberty files. Leakage was two to four times lower than HD's in
every state (median |error|
#grab(pv, "(?m)^leakage_tt_models\\s+\\d+ entries\\s+median \\|error\\|\\s+([\\d.]+)%")%) while it was
measured with the `tt` transistor models of the timing runs. The PDK ships typical-leakage models
(`tt_leak`) beside them, and with those the median |error| is
#grab(pv, "(?m)^leakage\\s+\\d+ entries\\s+median \\|error\\|\\s+([\\d.]+)%")%, the largest
#grab(pv, "(?m)^leakage\\s+\\d+ entries.*largest ([-+][\\d.]+)%")% in one state of
#raw(grab(pv, "(?m)^leakage\\s+\\d+ entries.*largest [-+][\\d.]+% at (\\w+)")) (@cv,
#f("results/power_validation.txt")). The characterizer uses them from now on; the delivered Liberty
files that hold power were written before and still hold the lower leakage, with a note that says so. The
internal energy of the multi-input cells is still off by a fixed amount at the smallest loads (@cv),
and its cause was not found.

== Function (Option 1)

Every delivered cell is simulated at switch level, at transistor level on its RC-extracted netlist, and
at model level. The transient visits every input combination and toggles each input from every state;
the output must come within 10% of the right rail before the next edge and must never cross half the
supply when it should hold. No cell failed, so the transient found no charge sharing large enough to
matter at that load, and nothing was changed for it. The cells with three transistors in series are
where it would show first.

== Classes (Option 2)

The ABC-restructured AIGs of the six designs hold #all-abc.cuts cuts in #all-abc.classes classes up to
input order and output inversion, #all-abc.classes_4 of them of four inputs. Counted as NPN classes, the
same cuts make #all-abc.npn_classes classes, #all-abc.npn_classes_4 of four inputs. The raw AIGs give
#all-raw.classes_4 and #all-raw.npn_classes_4 (@designs).
The first count is the one that matters for CMOS because NPN treats an inverter on an input as free, and
in a static CMOS cell it is not: `!(A & B)` is four transistors and `!(!A & B)` is six, in a wider cell with
one more stage of delay on that input, yet both are one NPN class. Reordering inputs is free, since any
pin can be wired to any signal. Inverting the output costs one inverter, and the tool keeps the two
polarities in one class and ranks the one that can be built, or the cheaper. An NPN class is therefore not one cell but several
cells of different cost: counted by NPN, the #all-abc.classes_4 four-input classes found here would look like
#all-abc.npn_classes_4.

== Redundancy (Option 2)

#let ex = t3("exists")
#let ei = t3("exists_inv")
#let co = t3("contained")
#let kept = cands.filter(r => r.decision == "keep")
@t3 gives the counts. *Exists* removes #ex.dropped.len() classes that carry the most occurrences of all:
the most frequent is `nor2_1` itself. *Exists with an inverter* removes #ei.dropped.len() of #ei.of.len():
a class is dropped only when its estimated area is not below the HD cell plus an inverter, as for
#raw(ei.dropped.first().truth_table) (HD's #raw(ei.dropped.first().hd_cell), #ei.dropped.first().hd_area_um2 #um2,
against an estimate of #ei.dropped.first().est_area_um2). *Contained* removes #co.dropped.len() of #co.of.len():
#raw(co.dropped.first().truth_table) is HD's #raw(co.dropped.first().hd_cell) with inputs tied and is not smaller,
while #raw(co.top.truth_table) is kept because a cell of its own is estimated at #co.top.est_area_um2 #um2
against #co.top.hd_area_um2 for #raw(co.top.hd_cell). That leaves #kept.len() classes, of which only
#kept.filter(r => float(r.saving_um2) > 0).len() have a positive estimated saving, and
#cands.filter(r => r.buildable == "yes").len() of the #cands.len() can be built by Option 1's structure.
The checker itself reproduces Table 4 of the handout except in one row: it finds
#grab("/results/table4.txt", "at most 3 in series and 12 transistors: (\\d+)") new single-stage functions
within three in series and twelve transistors where the handout gives five; all are listed in
#f("results/table4.txt"), and the difference is reported, not adjusted.

== Area (Option 2) <area>

@t5 is Table 5. The best-of-both total drops by #total.reduction_percent%. Three things explain why the
saving is small and differs so much between designs.

*The baseline that counts is the better script, and it rarely uses the new cells.* On `fir10` script B
saves #t5.find(r => r.design == "fir10" and r.script == "B").reduction_percent% with
#t5.find(r => r.design == "fir10" and r.script == "B").new_cell_instances instances of the new cells, but
script A's baseline is already smaller than anything script B reaches, and script A places only
#t5.find(r => r.design == "fir10" and r.script == "A").new_cell_instances. Script A matches by structure and
seldom finds a cell whose function uses an input twice, which is what every new one-stage cell must do. A saving measured with script B alone would have been several times larger and would not
have been real.

*Where the logic is.* #raw("dsp8") gains most: it is arithmetic (a product and a multiply-accumulate), and
the final set is made of carry-like functions, the complement of a majority among them. #raw("uart_apb") and
#raw("cpu8") gain nothing: flip-flops, which no new cell touches, are a large share of #raw("uart_apb")
(@designs), and ranked on #raw("uart_apb") alone the best candidate has a negative estimated saving
(#grab("/results/hd/per_design.txt", "uart_apb: \\S+ \\((-[\\d.]+)\\)") #um2), while the best on #raw("cpu8") is
estimated at #grab("/results/hd/per_design.txt", "cpu8: \\S+ \\(([\\d.]+)\\)") #um2, about two sites
(#f("results/hd/per_design.txt")).

*Cuts overlap.* The estimate counts every occurrence, but one mapped cell covers logic that several cuts
share. Of the #row(freq, "cell", "dd2_gc1__f07ff_1").occurrences occurrences of `f07ff`,
#row(freq, "cell", "dd2_gc1__f07ff_1").shared_occurrences share inner logic with something else. The curve
shows the same: `f011f`, first in the ranking, was rejected by the selection because the total did not
move (#f("results/hd/greedy.csv")), and
#greedy.filter(r => r.decision == "kept").len() of #greedy.len() candidates were kept.

*One instruction set.* `risc8`, `pic16` and `p16c5x` do not favour the same cells. Ranked on each design
alone, `risc8` and `pic16` share
#grab("/results/hd/per_design.txt", "risc8 and pic16: (\\d+) of their best 10"), `risc8` and `p16c5x`
#grab("/results/hd/per_design.txt", "risc8 and p16c5x: (\\d+) of their best 10"), `pic16` and `p16c5x`
#grab("/results/hd/per_design.txt", "pic16 and p16c5x: (\\d+) of their best 10"), and only
#grab("/results/hd/per_design.txt", "in all three: (\\d+)") cell, `f011f`, is in all three lists
(#f("results/hd/per_design.txt")). The functions a design repeats come from how it was written and
synthesized, not from the instruction set it implements.

#let noise = "/results/hd/mapper_noise.txt"
*How firm the number is.* The total moves by
#fix(float(total.baseline_best_um2) - float(total.new_best_um2), 1) #um2, about
#fix((float(total.baseline_best_um2) - float(total.new_best_um2)) / float(real.at(0).real_um2), 0) cells of
eight sites. The mapper moves it by more. Mapped twice from the same file a design has the same area
(#grab(noise, "identical in (\\d+ of \\d+) mappings") mappings), but when only the order of the cell
groups in the Liberty file changes, and no cell does, script A's area changes on
#grab(noise, "depends on the order: script A (\\d+ of \\d+)") designs and script B's on
#grab(noise, "depends on the order: script A \\d+ of \\d+, script B (\\d+ of \\d+)"). Over
#grab(noise, "changes: (\\d+) orders") orders the best-of-both total spreads by
#fix(grab(noise, "(?m)^\\s+reduced\\s.*spread ([\\d.]+) um2"), 1) #um2
(#grab(noise, "(?m)^\\s+reduced\\s.*spread [\\d.]+ um2 \\(([\\d.]+)%\\)")%) on the reduced library and by
#fix(grab(noise, "(?m)^\\s+real\\s.*spread ([\\d.]+) um2"), 1) #um2 with the final set. Over every pair of
orders the saving runs from #fix(grab(noise, "pairs of orders: (-?[\\d.]+) to"), 0) to
#fix(grab(noise, "pairs of orders: -?[\\d.]+ to (-?[\\d.]+) um2"), 0) #um2 and is positive in
#grab(noise, "positive in (\\d+ of \\d+)") (#f("results/hd/mapper_noise.txt")). The saving of Table 5
is therefore not larger than the variation the cell order alone causes, and on the handout's metric
neither its size nor its sign is established. Each cell's own step (@final) is inside the spread as well:
#grab(noise, "cells flagged: (\\d+ of \\d+)") are flagged, and none is dropped, because the same runs
cannot show a cell useless either. Script B does not depend on the order, and alone it saves
#grab(noise, "script B alone.*\\(([\\d.]+)%\\)")%: the one comparison here that this variation does not
touch, and not the handout's metric. The 30% experiment agrees that the total is insensitive: making `f2b`
30% smaller raises its use from
#grab("/results/hd/sensitivity_30_real.txt", "used (\\d+) times before") to
#grab("/results/hd/sensitivity_30_real.txt", "(\\d+) times after") instances and lowers the total by only
#fix(float(grab("/results/hd/sensitivity_30_real.txt", "with the new cells ([\\d.]+)")) - float(grab("/results/hd/sensitivity_30_real.txt", "30% smaller ([\\d.]+)")), 1)
#um2 (#f("results/hd/sensitivity_30_real.txt")).

== Frequency against saving (Option 2) <freq>

#let fe = row(freq, "cell", "dd2_gc1__f0eef_1")
#let fer = row(real, "cell", "dd2_gc1__f0eef_1")
#let fert = row(rt, "cell", "dd2_gc1__f0eef_1")
`f0eef`, #raw(fe.expression), occurs #fe.occurrences times, was estimated to save #fix(fe.estimated_saving_um2, 0)
#um2, was kept by the selection, and is used #fe.instances times in the final mappings (@final).
Two reasons. Its function needs two inverted inputs, so it is three stages and #fer.real_transistors
transistors; the area model put it at #fer.estimated_sites sites and the real cell is #fer.real_sites
(#fer.real_um2 #um2). And HD already covers the function with #raw(fert.abc_uses_instead) in
#fert.instead_area_um2 #um2 (@rt), less than the cell that was meant to replace them.
A frequent function saves area only if one cell is smaller than the HD cells that cover it now, and for a
function with inverted inputs that is seldom true.
The most frequent classes of all are the plainest case: #ex.top.occurrences occurrences of
#raw(ex.top.truth_table) save nothing because the cell is #raw(ex.top.hd_cell).

= Limitations

*The generator.* Every one of the #grab(nets, "constants left out: (\\d+)") functions of four inputs gets a
network that is right at switch level (#f("results/networks.txt")), in up to
#grab(nets, "Shannon split: .* at most (\\d+) stages") stages. A layout is another matter. Of the
#cover.len() classes of four-input functions, the #tried.len() whose network has at most #tried-most
transistors were tried and #placed.len() were placed (#f("results/coverage.csv"), placement only, no DRC
or LVS); #tried.filter(r => r.reason.starts-with("no layout within")).len() were stopped by the sweep's time
limit and the rest were refused: a network of more than
three stages is laid out stage by stage in one row, and most orders of its stages leave no room between
the rows for the wires that join them. When the candidates were chosen the builder knew only input
inverters around one stage, which is why
#cands.filter(r => r.buildable == "no").len() of the #cands.len() candidate classes could only be estimated
and never measured; that filter and the area model have not been run again. It cannot draw rows with different gate orders, double-height cells, or a stage too
dense for one li1 track in the middle band. Four cells are wider than HD's (@cmp), and one
candidate, `f02ab`, has a verified layout but no Liberty view.

*A production cell needs more than these checks cover:* corners other than TT, and state-dependent
(`when`) timing arcs, since the side input is always at its slowest setting; accurate power (@cv); a LEF
view, router pin access and a placement test; electromigration and IR drop on the rails; antenna rules; a
second simulator on a few points; and a Liberty file that is reproducible byte for byte, where only the
hash of the ngspice build is recorded today.

*The area model* is one line through transistor count: its mean error on HD's single-stage ×1 cells is
#model.error.single.mean_abs_sites sites and its largest #model.error.single.max_abs_sites
(#f("results/hd/area_model.json")), and on the six delivered cells it was off by
#real.map(r => calc.abs(int(r.real_sites) - int(r.estimated_sites))).sorted().last() sites at worst (@final). It
knows nothing of diffusion breaks, met1 or the middle band, which is where real cells grow.
*The Liberty file* gives an undelivered cell a delay scaled from `inv_1`, so a selection made before
delivery is by area alone; no cell has more than one drive strength.
*The two scripts* map for area with a relaxed delay target: the worst delay is whatever the chosen
cells give (@ppa), and nothing in the selection would stop a cell that saves area and costs timing.
*The mappings* were compared on six designs and the saving is inside the variation that the order of
the cells in the library file causes with script A (@area). The selection was not run again on more
designs or with a metric free of that variation, so the final set is the set the handout's method gives,
not a set shown to save area.

*The environment.* The version stamps in the appendix are those of the machine that built this report.
Its ngspice binary is not the one that characterized the committed Liberty files, so those files were
checked again but not regenerated.

#let bt = "/results/build_times.txt"
*The delivered layouts.* Built again from their requests with the generator as it is now,
#grab(bt, "shape for shape: (\\d+ of \\d+)") requests give the delivered layout shape for shape; the others
give another layout, #grab(bt, "with another width: (\\d+)") of them with another width
(#f("results/build_times.txt")). The delivered cells were built by earlier versions of the generator.
They pass every check, and the areas and timing in this report are theirs, but they are not what the
committed code builds, and they were not built again. All #grab(bt, "(\\d+) requests,") build in
#grab(bt, "all cells: ([\\d.]+) min") min on #grab(bt, "on (\\d+) processors") processors.

= Contributions

#pending([Draft, not yet agreed by the members.], [The handout asks for a statement every member agrees
  to. This table is assembled from the "Who" column of #f("ai/use_log.md") and from commit authors, which
  record AI-assisted work only; work done without an assistant is not in it. The members should correct it
  and sign it off.])

#block(breakable: false, data-table(
  columns: (auto, 1fr),
  header: ([Member], [Work recorded in the logs]),
  [Ayla Saleh], [Option 1 generator: network variants and the split into stages, Euler orders with diffusion
    breaks, the layout (outer lanes, multi-stage cells, met1 only where li1 is full, the middle-band placer),
    the test cells of Table 6 and their comparison with HD, the Liberty writer and the design-level flow.],
  [Abdelrahman Eid], [Characterization: the characterizer and its validation against the HD Liberty, SA and
    SB from the layout, the test cells' Liberty files, Table 6 timing, SPM mapped onto HD plus our cells.],
  [Ali Khattab], [Option 2 analysis: Liberty parser, redundancy classes, cost function, cut classes, area
    model, ranking, request and Liberty writers, real-cell intake, the 30% experiment, timing, the one-design
    demo and the per-design analysis.],
  [Jacques Elia], [Option 2 mapping: Table 1 and the extended-library mapper, Table 5, the greedy selection,
    the cell-by-cell curve and the best-of-both report, gate-level simulation and its broken cases.],
  [Yomna Othman], [Integration: `make all` from a clean checkout, met1 routing and stack sizing for the
    candidate cells, the link between the two options, power, PPA and the design loop, the comparison with
    cellweaver, the fresh-clone run and the coverage sweep.],
  [After `final`], [Review by the instructor with an assistant, logged as MS-001 to MS-007: the equivalence
    and LVS checks of @review, round-trip reporting, reproducibility, the committed evidence, the log
    check, and the assembly of this report from #f("results/").],
))

#heading(numbering: none)[Appendix: tool versions]

Written by `make check` (#f("src/common/versions.py")) on the machine that built this report:

#block(inset: (left: 0.6em), text(size: 7.6pt, raw(read("/results/tool_versions.txt").trim())))

The committed cells and Liberty files were made at `final` with the versions in #f("results/check.txt"):
ngspice-47 with the BSIM4 fix, sha256
#raw(grab("/results/check.txt", "sha256 ([0-9a-f]{12})") + "…"), and
#grab("/results/check.txt", "(Python [\\d.]+)").
