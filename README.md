# Project 1, Option 3: py-logic2cell

## 1. Group

GC1 · Option 3 (Options 1 and 2) · AI used as a development aid

| Name             | Student ID |
| ---------------- | ---------- |
| Yomna Othman.    | 900231105  |
| Jacques Elia     | 900233349  |
| Ayla Saleh       | 900232897  |
| Ali Khattab      | 900231570  |
| Abdelrahman Eid  | 900223842  |


## 2. Quick start
Tools: Python 3.14.8 (gdsfactory 9.51.0, klayout 0.30.12), Magic 8.3.684, Netgen 1.5.133 (the git tag reports itself as 1.5.132), ngspice 47 with the BSIM4 fix (sha256 81a89914… as built on the machine of `results/ngspice_builds.txt`; the hash depends on where the image was built, so every Liberty file records its own), Yosys 0.33 and its ABC (in the `dd2-yosys` container), OpenSTA 3.1.0 (`dd2-opensta`, commit f2f431a), Icarus Verilog 13.0, Docker.

    make setup     # links pdk/ and given/, makes .venv, builds the two containers: ~20 min the first time, seconds after
    make check     # tool versions and the ngspice stress test: ~1 s
    make all       # the whole flow: hours (every cell built, characterized and checked); not yet timed end to end
    make test      # every test and broken case: ~75 s

The characterizer runs at most `CHAR_JOBS` ngspice containers at once (default 8; each holds a few hundred MB in Docker's VM, so lower it on a machine with less memory).

`make setup` expects the student pack next to this repo (`GIVEN=../DD2_Project1_student_pack/given`) and searches for the PDK under `~/.ciel`; override with `GIVEN=...`, `PDK_ROOT=...`, or `PDK=...`.

## 3. What the tool does

Option 2 finds small functions that designs compute again and again and checks which ones HD lacks; Option 1 turns a function into a verified HD-compatible cell. They meet in the cell request and response of Appendix A (`docs/interface/`).

Option 1, per request: read and check the request → find the smallest single static CMOS stage (≤ 3 transistors in series), or inverters around one stage, or for any other function a split into several stages (a Shannon split, `network.decompose`) → switch-level check → common Euler path → draw the cell in the HD frame → DRC (in a row with tap cells), LVS, RC-LVS, abutment, layer check → DC and transient simulation of the extracted netlist → compare with the installed HD cell → response.

Option 2: map the designs onto the usable and reduced HD libraries (Table 1) → write the AIGs before and after ABC → enumerate checked 4-input cuts with truth tables → classify them against the full HD library (Table 3 classes) → estimate area, rank candidates, write cell requests, and generate a Liberty extension.

## 4. Commands

| Command                                            | Input                                     | Output                                                                                  |
| -------------------------------------------------- | ----------------------------------------- | --------------------------------------------------------------------------------------- |
| `make demo IN=<request.json>`                      | a cell request                            | `cells/<name>/` (GDS, schematic, report, response), work files in `build/cells/<name>/` |
| `python -m src.cell.build <request> [--hd <cell>]` | a request, and an HD cell to compare with | same as above, plus `vs_hd.png`                                                         |
| `python -m src.common.request <request>`           | a request                                 | its truth table, or why it is refused                                                   |
| `python -m src.cell.network <request>`             | a request                                 | the networks, switch-level check, Euler order, schematic                                |
| `python -m src.cell.rules`                         | `src/cell/layout.py`, PDK DRC decks       | `results/design_rules.csv`                                                              |
| `python -m src.map_library.table1`                 | `given/designs`, `given/*.lib`            | `results/table1.csv`, `build/map/*.log`                                                 |
| `python -m src.map_library.map_extended`           | `build/libs/hd_reduced_ext.lib`           | `results/table1_extended.csv`, `build/map_extended/*.log`                               |
| `python -m src.aig.aigs`                           | `given/designs`                           | `build/aigs/`, `results/aig_sizes.csv`                                                  |
| `python -m src.cut_enum.write_cuts`                | `build/aigs/`                             | checked raw/ABC cut tables in `results/cuts/`                                           |
| `python -m src.hd.cut_classes`                     | `results/cuts/`                           | `results/hd/cut_classes.csv`, `results/hd/a_node.csv`                                   |
| `python -m src.hd.area_model`                      | cut classes and PDK cell data             | `results/hd/area_model.csv`                                                             |
| `python -m src.hd.rank`                            | cut classes and area estimates            | `results/hd/candidates.csv`, `results/hd/ranked.json`                                   |
| `python -m src.hd.request_writer [--limit N]`      | ranked candidates                         | `requests/candidates/`                                                                  |
| `python -m src.hd.liberty_writer [--limit N]`      | ranked candidates and HD Liberty data     | `libs/new_cells.lib`, `build/libs/hd_reduced_ext.lib`                                   |
| `python -m src.hd.classes`                         | HD Liberty                                | `results/hd/hd_classes.csv`                                                             |
| `python -m src.hd.table4`                          | HD Liberty                                | `results/table4.txt`                                                                    |
| `python -m src.map_library.table5`                | designs and reduced/extended Liberty      | `results/table5.csv`, `results/table5_cec.txt`, `build/equiv/*.log`, `build/equiv/*.cec.log` |
| `python src/ai_log_check.py` | `ai/use_log.md`, `ai/mistakes_log.md`, the git history | every entry, commit and branch the logs cite must exist, or be listed in `ai/open_references.md`: `results/ai_log_check.txt`; every commit with its AI trailer and the entries that cite it: `results/ai_commit_audit.csv`; entries and mistakes per member and tool, which the AI report reads: `results/ai_use_by_member.csv`, `results/ai_mistakes_by_member.csv` |
| `make report` (`python src/report_build.py`) | `report/report.typ`, `report/ai_report.typ`, `report/lib.typ` and the files in `results/` | `report/report.pdf` (at most 12 pages) and `report/ai_report.pdf` (4 to 8 pages), compiled with Typst. The sources hold no result typed by hand: a table is read from its CSV file and a number in a sentence is looked up in its file, so the build stops if a file no longer holds what a sentence quotes. `--check` compiles to a temporary file only |
| `python -m src.common.versions` | the containers and the host | the version of every tool the flow runs: `results/tool_versions.txt` (also run by `make check`) |
| `python -m src.cell.recheck [cell ...]` | the delivered cells in `cells/` | DRC, extraction, LVS and RC-LVS run again on each committed layout without building it: `results/recheck.csv`, netlists and logs in `build/recheck/` |
| `scripts/run_checks.sh`                            |                                           | frame, layer and front-end check logs in `results/`                                     |
| `make table5` | the six installed reference cells, HD TT Liberty | every row of Table 5 except the design level, in `results/` (~6 min) |
| `python -m src.cell.char_validate [--image dd2-ngspice-stock --tag _stock] [--full-ramp]` | installed HD cells | `results/char_validation<tag>.txt`, `_entries.csv`, `_caps.csv` |
| `python -m src.cell.liberty_write validation` | `build/char/*/..._timing.json` | `libs/char_validation.lib`, `build/sta/hd_tt_ours.lib` (HD with the six cells replaced) |
| `python -m src.cell.liberty_check <lib> ...` | Liberty files | `results/liberty_syntax.txt` (Yosys and OpenSTA) |
| `python -m src.cell.deliver <request> [--grid-from <HD cell>] [--grid N]` | a built cell | step 8: characterized on the grid of the HD cell with the same function (inv_1's for a new function); `cells/<name>/cell.lib` (one cell group, ngspice version and sha256 in its header), `cell.v`, and `liberty`, `verilog`, `ngspice_sha256` added to `response.json` |
| `python -m src.cell.model_check <request>` | a delivered cell | section 4.2 level 3 and the round trip of 3.3: Icarus on `cell.v` and the Liberty function, every input combination; the cell appended to `hd_reduced.lib`, a one-cell design mapped with scripts A and B and checked with ABC cec. The round trip passes when a script uses the cell from the full reduced library; a cell that ABC only uses when given nothing else is reported as "forced only", with what ABC used instead. `cells/<name>/model_check.json`, `checks.model`, `checks.round_trip` and `checks.round_trip_forced` in the response; `--summary` writes `results/round_trip.csv` |
| `python -m src.cell.char_tests [--only ...] [--redo]` | the reference and Table 6 requests | each cell characterized on its HD cell's grid, kept if the same ngspice made it. Not part of `make all` (it takes hours) and its run log, char_tests.txt, is not committed; what it produces per cell is the timing in `cells/<name>/cell.lib` |
| `python -m src.cell.table6_timing [--only ...] [--verify <cell>]` | characterized Table 6 cells | delay, slew and input capacitance at the point, HD measured by our flow at that point (`--verify` checks a one-point run against the full grid). Not part of `make all` and its tables are not committed; the committed Table 6 timing is `results/table6_timing_pins.csv`, written by `src.cell.table6` |
| `python -m src.cell.design_ours` | delivered cells, Tutorial 4's SPM | `results/design_ours.txt`: SPM mapped onto HD plus our cells and timed |
| `python -m src.cell.design_paths` | the netlists and library `design_ours` leaves in `build/spm/` | `results/design_ours_paths.txt`: SPM's worst path, its worst path from an input and its worst path between registers, on HD and on HD plus our cells, each split into the launch, the buffers ABC added, our cells and HD's other cells (exit 1 if the parts of a path do not add up to its arrival time) |
| `python -m src.cell.power_validate [cells] [--grid N] [--leakage-only]` | installed reference cells | `results/power_validation.txt`, `_entries.csv`: leakage and internal energy against the shipped Liberty. Leakage is measured twice: with the transistors' typical-leakage models (`tt_leak`, kind `leakage`) and with the `tt` models of the timing runs (kind `leakage_tt_models`). `--leakage-only` measures the leakage again and keeps the internal-power rows of the run before |
| `python -m src.cell.char_outliers` | `results/char_validation_entries.csv` | `results/char_validation_outliers.txt`: every timing entry more than 20% off, with its difference in ps and against the input transition; exit 1 if the largest is not a near-zero reference |
| `python -m src.hd.noise [--orders 10] [--redo]` | the reduced library and the library with the final set | `results/hd/mapper_noise.txt`, `.csv`: every required design mapped with scripts A and B on each library with its cell groups in 10 orders (order 0 is the file as it is, the seed is the order's number) and once more from the unchanged file; the spread of the totals against the saving of the final set, and each cell's step against the spread. Mapping logs are kept in `build/noise/`; exit 1 if a repeat of the same file differs |
| `python -m src.hd.sta [--libraries reduced extended real]` | the mapped netlists of Table 5 | `results/hd/sta.csv`: the worst path of every mapping (OpenSTA), with a driving cell (`inv_1`) on every data input, 33.44 fF on every output and a transition of 0.1 ns on the clock, as in Tutorial 4; where the path starts, how many of its cells are ours and their delay, and the worst path between registers. The run stops if the constraints OpenSTA writes back leave a port without them |
| `python -m src.hd.ppa [--period 10] [--activity 0.1]` | the required designs, reduced and real libraries | `results/hd/ppa.csv`, `.txt`: area, worst delay and power, before and after the final set; `results/hd/ppa_delay.txt`: each change in worst delay beside the change from script A to script B on the unchanged library, and whether a cell of ours is on the worst path |
| `python -m src.cell.differences` | reference cells' `report.json`, `results/timing_vs_hd.csv` | `results/differences_vs_hd.md` (Table 4) |
| `python -m src.cell.coverage --networks` | every non-constant function of four inputs (65,534 truth tables) | `results/networks.txt`, `results/networks.csv`: the stages each function gets and their size, each checked at switch level for all 16 input combinations; no layout (~1 min) |
| `python -m src.cell.coverage [--limit N] [--most T] [--budget S] [--jobs J] [--resume]` | one function per NPN class of 4-input functions | `results/coverage.csv`: which the generator can draw, placement only (no DRC or LVS). `--most T` tries only networks of at most T transistors, `--budget S` stops a class after S seconds, `--jobs J` places J classes at once, `--resume` keeps the rows that ended with a result. The committed file is `--most 22 --budget 1800 --jobs 4`: of the 208 classes, the 47 whose network has at most 22 transistors were tried (HD's largest cell of this kind, xor3, has 22): 36 are placed, 8 are refused because no order of their stages can be routed, 3 were stopped by the budget; the other 161 were not tried |
| `python -m src.cell.any_function [names]` | `requests/any/*.json` | functions that need several stages, built and checked in full as any request: `cells_any/<name>/`, `results/any_function.csv` (exit 1 if a cell that was drawn fails a check; a function that cannot be drawn is refused with the reason) |
| `python -m src.cell.wider` | `results/table6_vs_hd.csv`, our GDS and HD's | `results/wider_than_hd.txt`, `.csv`: both layouts of every Table 6 pair measured from their shapes (gate columns, span, bent gates, breaks, poly contacts and where they sit), and for each cell wider than HD's the differences that account for it (exit 1 if none does) |
| `python -m src.cell.table6` | built and delivered Table 6 cells | `results/table6_vs_hd.csv` (width, area, slowest delay and slew at the point nearest 100 ps / 10 fF, against HD characterized by our flow and the shipped value), `results/table6_timing_pins.csv` (every pin), `results/nor3_sizings.csv` (the two sizings of nor3) |
| `python -m src.cell.design_use <Tutorial 4 folder>` | delivered cells, Tutorial 4's SPM and testbench | step 9: SPM mapped onto HD plus our cells (free, and with HD's versions of our functions dont_use), gate-level simulation and OpenSTA; `results/design_use.txt` |
| `python -m src.cell.build <request> [--hd <HD cell>] [--search-limit S]` | a request | one cell: `cells/<name>/` with its layout, netlists, `build.log`, `response.json` and `report.json`. The report's key `build` holds the seconds each step took on that machine and what the search did: orders listed, tried and drawn, where the chosen order stood in the list and what placing it took. `--search-limit S` (or `CELL_SEARCH_S`) stops the search S seconds after the build began, whatever the cell, and builds the best layout found so far; with none found the request is refused and the reason says so. A batch of orders that is running is finished first. There is no limit by default, so that a result does not depend on the machine's speed |
| `python -m src.cell.build_times [--build] [--redo] [--only <name> ...]` | the 32 requests `make all` builds | `--build` builds each again into `build/times/` (nothing in `cells/` changes, about 27 min on 18 processors); `results/build_times.txt`, `.csv`: time per cell and per step, each search limit against what the chosen order of every cell needed, and whether the layout built again is the delivered one (exit 1 if a request is not timed or a layout differs) |
| `python -m src.cell.build <request> --style tuned` | a request | not required by the handout: searches inner-stage widths and series orders for the best width x delay; writes `cells_tuned/<name>/` |

## 5. Layout

- `src/common/`: request reader and response writer, smallest single stage for a truth table, Yosys runner
- `src/cell/`: Option 1 (network, layout, verify, abutment, simulate, compare, build, rules)
- `src/hd/`, `src/aig/`, `src/cut_enum/`, `src/map_library/`: Option 2
- `src/frame_check.py`, `src/layer_check.py`, `src/extract_cells.py`: HD frame and layer checks
- `requests/`: cell requests (`requests/any/`: functions that need several stages); `cells/`: generated cells; `cells_any/`: the cells of `requests/any/`, checked as the others but not part of the delivered library (no Liberty or Verilog view); `results/`: every table and log the reports use
- `tests/`: tests; `tests/broken/`: broken cases
- `docker/yosys/`: the Yosys 0.33 container; `docker/opensta/`: OpenSTA; `docker/ngspice-stock/`: stock ngspice 47, only for the Simulator row of Table 5
- `libs/`: Liberty files we write; `ai/`: AI logs; `report/`: reports

## 6. Results

- `cells/dd2_gc1__<name>/`: every reference cell, Table 6 cell and delivered Option 2 candidate, each with GDS (`cell.gds`), schematic (`cell.spice`), the two netlists Magic extracted from the layout (`cell_extracted.spice`: devices only, what LVS compares; `cell_extracted_rc.spice`: with the wiring's resistors and capacitors, what RC-LVS and the simulations read), `cell.lib`, `cell.v`, `report.json`, `response.json`, `model_check.json` and `build.log`. One cell is layout only: `dd2_gc1__f02ab_1`, built by `make loop`, has no `cell.lib`, `cell.v` or `model_check.json`, because it was never characterized on the ngspice build the other cells share (the flow refuses a library that mixes builds). All pass DRC (0 errors, in a row with tap cells), LVS, RC-LVS, abutment, the layer check, transistor-level simulation, the model check and the round trip.
- `results/networks.txt`: every one of the 65,534 non-constant functions of four inputs gets a network of at most 3 transistors in series that is right at switch level: 158 as one stage, 1,990 as inverters around one stage, 63,386 by a Shannon split (10 to 58 transistors, up to 12 stages).
- `results/any_function.csv`, `cells_any/`: seven functions the generator refused before, built in full. AND4, NAND4 and OR4 (12 transistors, 3 stages, 8 sites; HD's are 7, 5 and 6 sites) and (A ^ B) & C (18 transistors, 5 stages, 18 sites) pass DRC, LVS, RC-LVS, abutment, the layer check and simulation. XOR3, XOR4 and (A ^ B) | (C & D) get a correct network but no layout: none of the 400 orders tried can be routed between the rows, and each is refused with that reason.
- `results/coverage.csv`: the same question over one function per NPN class, placement only: of 208 classes, the 47 with a network of at most 22 transistors were tried and 36 are placed, from 6 to 22 sites (8 of 208 before); 8 are refused because no order of their stages can be routed between the rows, 3 were not finished within 1800 s, and the 161 larger ones were not tried. A placed class is not a checked cell: the sweep runs no DRC or LVS.
- `results/differences_vs_hd.md`: Table 4 for the six reference cells; every "must match" row matches. Widths equal HD's except o21ai_1 (+1 site: HD contacts one input beside the PMOS row and bends a gate; Table 2 wants every input pin in the npc band).
- `results/table6_vs_hd.csv`, `results/table6_timing_pins.csv`: Table 6 against HD: width, area, and delay and slew at the point nearest 100 ps / 10 fF (HD characterized by our flow, and the shipped value). 10 of 14 as wide as HD.
- `results/wider_than_hd.txt`, `.csv`: why the other four are wider, from both layouts' shapes. HD contacts an input outside the npc band (o21ai_1), bends gates between the rows so the two rows have different pitches (o22ai_1: 2 of 4 gates; all its contacts are in the band), joins the gates of one input in poly and contacts them once (maj3_1: 4 contacts for 7 gates, against our 6 for 6), or uses another network (xor2_1: 10 transistors against our 12, with one gate column and one break fewer). The generator does none of the first three: the first is against the handout's Table 2, the other two it cannot draw.
- `results/build_times.txt`, `.csv`: every request of `make all` built again, on 18 processors: 27.1 min for the 32 cells, half of it the search for an order and half the checks of the chosen layouts; the slowest is or_and_maj at 208 s, the median 30 s. The search limits that were set from single cells, against what the chosen orders needed: at most 12720 of 20000 tries (xor2_1), 306 of 400 layouts drawn (f17_1), place 35 of 420 in the list of orders. **21 of the 32 layouts built again are the delivered layout; 11 are not, and 4 of those have another width** (f0017_1, f011f_1 and f17ff_1 a site narrower, f2b_1 a site wider): the delivered ones were built by earlier versions of the generator and were not built again (upstream issue 29).
- `results/nor3_sizings.csv`: the two sizings of !(A | B | C) (hd 4 sites; stack 10 sites, folded as HD folds) and the cost of the high-Vt PMOS in rising delay.
- `results/design_use.txt`: step 9, SPM mapped onto HD plus our cells, Tutorial 4's gate-level testbench passing, timed with OpenSTA.
- `results/cellweaver_comparison.txt`: our widths against the public cellweaver generator on the same functions.
- `results/design_rules.csv`: the rule behind every number in the layout; gate pitch 0.42 µm = poly.1a + 2 licon.11 + licon.1.
- `results/frame_check.txt`, `results/layer_check_*.txt`: the HD frame and layer checks.
- `results/table1.csv`: Table 1 reproduced exactly with Yosys 0.33.
- `results/table1_extended.csv`: the required designs mapped with the generated extended reduced library.
- `build/map/*.log`: complete baseline mapping logs used to split combinational and sequential area during ranking.
- `build/map_extended/*.log`: complete extended-library mapping logs.
- `results/aig_sizes.csv`: AIG sizes match Table 2 exactly (with `write_aiger -zinit`); ABC restructuring shrinks every design.
- `results/cuts/<design>_{raw,abc}.csv`: every non-trivial cut of up to four leaves, with its truth table and cone size; each table is checked against an independent simulation before being written.
- `results/hd/hd_classes.csv`: the class table of HD.
- Table 5 (characterizer validation, six reference cells, 7x7, 2744 entries): fixed ngspice median |error| 3.40% (`results/char_validation.txt`), every input capacitance within +5.3%; stock ngspice 5.26%, over the 5% limit (`results/char_validation_stock.txt`); full-ramp broken case flagged (`results/char_validation_fullramp.txt`); our Liberty loads in Yosys and OpenSTA with no errors (`results/liberty_syntax.txt`); the stress test passes on the course image and fails on the stock one (`results/ngspice_builds.txt`).
- `results/hd/cut_classes.csv`, `results/hd/a_node.csv`: NPN-reduced cut classes, occurrences, and per-design AND-node weights.
- `results/hd/area_model.csv`: transistor-to-site area estimates calibrated from the PDK's x1 cells.
- `results/hd/candidates.csv`, `results/hd/ranked.json`: Table 3 classification, buildability, estimated area, and cross-design candidate ranking.
- `requests/candidates/`: the top-ranked candidate requests; `libs/new_cells.lib` contains the corresponding Liberty groups and `build/libs/hd_reduced_ext.lib` combines them with the reduced HD library.
- `results/table4.txt`: Table 4 reproduced (24 / 20 / 38 / 3822, 9 one-stage, 6 + 2 read-once), except one row: we find 6 new single-stage functions within 3 in series and 12 transistors, the handout says 5. All 6 are listed.
- `results/table5.csv`: baseline reduced-library area, extended-library area, area reduction, generated-cell instances, and equivalence for each design and mapping script. Equivalence is ABC's `cec` on two networks, the design before mapping and the mapped netlist, with the registers cut and matched by cell name (`src/map_library/equiv.py`); `results/table5_cec.txt` and `results/table5_real_cec.txt` hold the verdict line of each of the 24 runs.
- `results/mapped/`: the deliverable of the option 2 handout's section 9.2: every mapped netlist of Table 5 (`<design>_<library>_<script>.v`, library reduced, extended or real), its mapping log (`.log`, Yosys `stat`) and its equivalence log (`.cec.log`, what ABC printed).
- `results/table5_best_real.txt`, `results/hd/real_cells.csv`: Table 5 with Option 1's real cells: all six final-set cells delivered and accepted; 86245.216 -> 85971.2032 um2 (+0.32%) over the required designs, best of both, cec passing on every design. The curve and the 30% experiment with real areas: `results/hd/curve_real.*`, `results/hd/sensitivity_30_real.*`.
- `results/hd/mapper_noise.txt`, `.csv`: how much the mapper alone moves that total. The same file mapped twice gives the same area (12 of 12 mappings), but with only the order of the cell groups in the Liberty file changed, script A's area changes on 6 of 6 designs (by 0.96% to 8.33%) and script B's on none. Over 10 orders the best-of-both total spreads by 2277 um2 (2.66%) on the reduced library, against a saving of 274 um2; over all pairs of orders the saving runs from -1719 to 2530 um2 and is positive in 70 of 100. The saving is not larger than this variation, and all six cells' own steps are inside it (flagged, not dropped). Script B alone, which does not depend on the order, saves 1.57%.
- `results/hd/ppa.txt`: power, performance and area of every required design before and after the final set (OpenSTA, with a driving cell on the inputs and a load on the outputs): area -0.32%, power -0.18%, worst delay from -5.3% to +2.4%.
- `results/hd/ppa_delay.txt`: what those changes in delay mean. The scripts map for area, so the delay is whatever the chosen cells give: 4 of the 6 changes are smaller than the change from script A to script B on the unchanged library, and a cell of ours is on the worst path of 2 designs (dsp8, uart_apb). The largest change, -5.3% on risc8, has none of our cells on the path.
- `results/design_ours_paths.txt`: why SPM's worst path is 143 ps longer with our cells: it is another path, from an input, and the 3 buffers ABC put on that input take 0.69 ns of its 0.92 ns; the one cell of ours on it takes 0.16 ns. Between registers SPM times at 0.7601 ns with our cells against 0.7728 ns without.
- `results/power_validation.txt`: the characterizer's power against the shipped HD Liberty. Internal energy: 0.79% on inv_1, 15-19% on multi-input cells. Leakage: median |error| 2.27% with the transistors' typical-leakage models (`tt_leak`, which the PDK ships beside `tt`), largest -32.0% in one state of nand3_1; with the `tt` models of the timing runs it was 2-4x low (63.42%).
- `results/char_validation_outliers.txt`: the largest relative errors of the timing validation are small differences on delays near zero. 35 of 2744 entries are more than 20% off, all at a load under 1.5 fF; the largest, +379%, is 12.3 ps on an HD delay of 3.2 ps at a 1.5 ns input ramp. Over all delay entries the difference is 5.5 ps at the median, 30.1 ps at most.

## 7. Tests

`make test` runs pytest on `tests/` and the frame check. Each check and the broken case it must fail on:

| Check                      | Broken case                                                                                                                             |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| request reader             | wrong truth table, 5 inputs, 2 outputs, unknown input, Liberty syntax, swapped bit order, wrong group prefix (`tests/broken/requests/`) |
| switch-level network check | deleted pull-up, deleted pull-down, wrong table (`tests/broken/networks.json`)                                                          |
| design rule table          | contact 0.045 µm from the gate                                                                                                          |
| DRC                        | diffusion overlap of contact 0.03 µm (licon.5a)                                                                                         |
| LVS                        | 5 nm gap in the output wire                                                                                                             |
| abutment                   | n-well stopping short of the cell edge                                                                                                  |
| layer check                | hvtp removed (`tests/broken/make_no_hvtp.py`)                                                                                           |
| simulation                 | one pull-up deleted from the extracted netlist                                                                                          |
| frame check                | plan with the n-well moved up 0.1 µm                                                                                                    |
| Table 1, AIG sizes         | compared with the handout's numbers                                                                                                     |
| Table 5 CEC | a mapped netlist with one kind of cell swapped or deleted must be rejected by ABC itself, with no mocked tool output (`tests/m2/test_table5.py`) |
| cut enumerator             | corrupted truth table, merge ignoring inverted edges, dominated cuts kept                                                               |
| cut and Liberty writers    | corrupted cut output, missing request fields, unclosed Liberty cell; Yosys 0.33 import and mapping smoke tests                          |
| redundancy checker         | every HD cell must come out Exists; Table 4 counts                                                                                      |
| model level (Verilog, Liberty) | one wrong truth-table row in `cell.v`, and in the Liberty function (`tests/cell/test_model_check.py`)                              |
| round trip (section 3.3)   | a Liberty function that is not the request's: no map is our cell alone                                                                  |
| stage split fallback       | a split whose last stage takes the wrong net must fail the switch-level check (`tests/cell/test_operand_split.py`)                     |
| any function as stages (Shannon split) | a network whose last stage takes its two halves the wrong way round must fail the switch-level check; an order with a transistor left out or moved (`tests/cell/test_decompose.py`) |
| transient rule             | a pulse where one input changes must fail, a wrong settled value must fail at every step; a pulse where several inputs change at once is listed as a hazard (`tests/cell/test_transient_rule.py`) |
| contacts in the middle band | the rule that kept distances only between different nets puts two contacts of one net 0.26 µm apart (`tests/cell/test_band.py`) |
| leakage models, timing outliers | a PDK without a leakage model keeps `tt` and says which is missing; a library from a run with the `tt` models keeps the warning on its leakage; a large error on a delay that is not near zero is not explained away (`tests/cell/test_leakage_models.py`) |
| mapper's variation         | a saving inside the spread is flagged and not counted; a run that differs from its repeat fails (`tests/m2/test_noise.py`) |
| timing surroundings        | a run with ideal inputs and no loads has three problems in the constraints OpenSTA writes back; a path's cells do not count the endpoint's pin; parts of a path that do not add up (`tests/m2/test_sta_setup.py`) |
| build record, search limit | a search that runs out of its limit is refused with the reason, and a limit that is not reached changes nothing; a report without times is not counted as measured; a rebuilt layout that differs fails. One test is an expected failure: every delivered layout is what the generator builds now (`tests/cell/test_build_times.py`) |
| wider than HD              | two layouts that do not differ in any measure have no cause, and a difference in HD's disfavour is not one (`tests/cell/test_wider.py`) |
| functions built in full    | a row with any failed check does not count as built (`tests/cell/test_any_function.py`) |
| stack sizing, unequal folding | rows with an input missing from one row have no common path (`tests/cell/test_stack_sizing.py`)                                    |

## 8. AI use

AGENTS.md · ai/use_log.md · ai/mistakes_log.md · report/ai_report.pdf

The AI report is built from the two logs (`make report`). It reports what the logs record, and marks the four things the handout asks for that no log holds and only the members can write: cost, time saved and lost, the decision never handed to an AI, and what to do next time. The Contributions section of `report/report.pdf` is likewise a draft from the logs until every member has agreed to it.

## 9. Limitations

- Some Option 2 candidates cannot be drawn on li alone (12 transistors in one stage, too dense for one li track between the rows); the generator then uses met1 where li cannot route, and as a last resort splits the function into stages. Five of the ten candidates are delivered (`results/hd/real_cells.csv`); the rest are listed with their reasons in `report/option1.md`.
- Any function of up to four inputs gets a network, but not every network gets a layout. A network of more than three stages is laid out stage by stage in one row, and the wires that join the stages must fit between the rows on one li track (with met1 across it): for XOR3, XOR4 and most classes of that size no order of the stages fits (`results/any_function.csv`, `results/coverage.csv`). A cell built this way is also wider than HD's (AND4 8 sites against 7, NAND4 8 against 5): HD draws NAND4 as one stage of four transistors in series, which the handout's limit of three rules out here. Option 2's `buildable` column and area model were not run again and still describe the builder that knew one stage with input inverters.
- The transient check fails a cell whose output crosses VDD/2 when it should hold and one input changed; a pulse when several inputs change at once is a property of a multi-stage network, and is listed as a hazard in the cell's report (NAND4: 1).
- met1 is used inside a cell only where li cannot route: multi-stage cells, and along a row in a folded (stack-sized) cell or a split network. The handout allows met1 inside multi-stage cells only; HD's own folded nor3_4 uses it too.
- 11 of the 32 delivered layouts that `make all` builds are not what the generator builds now: they were built by earlier versions and not built again, and 4 would have another width (`results/build_times.txt`; upstream issue 29). Every delivered layout passes its checks, and every area and timing in the results is that of the delivered layouts.
- The search for a layout has no time limit by default. `--search-limit` gives one that does not depend on the cell, but a result found under it can depend on the machine's speed. The limits on tries, layouts and orders that were set from single cells are unchanged; they are held against the whole cell set in `results/build_times.txt`, not tuned again.
- TT corner only; no state-dependent (`when`) arcs, no LEF view or placement test. Power is measured and written into the Liberty of every cell characterized since, with a note on its accuracy: against HD the internal energy is 0.8% off on inv_1 and 15 to 19% on the multi-input cells, which is not explained. Leakage is 2.3% off (median) when measured with the `tt_leak` models, as the characterizer does now; the delivered cells' Liberty files were written before, with the `tt` models, and their leakage is 2 to 4x low (`results/power_validation.txt`). They were not characterized again: that needs the ngspice build they were made with.

## 10. Third-party files

| File                                                                                                            | Source                                                                      | Licence                                          |
| --------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------ |
| `src/cell/verify.py` (Magic scripts, RC collapse), `src/cell/abutment.py` (placement idea), `src/cell/tools.py` | adapted from the course's Tutorial 3 code                                   | course material                                  |
| `docker/yosys/Dockerfile`                                                                                       | Ubuntu 24.04 `yosys` package                                                | ISC (Yosys)                                      |
| `given/` (designs, libraries, plan), `pdk/`                                                                     | student pack and SkyWater SKY130 PDK; linked by `make setup`, not committed | each design keeps its own notice; PDK Apache-2.0 |
