// Shared by report.typ and ai_report.typ. Compile from the repository root (report/build.py does):
//     typst compile --root . report/report.typ
// so that a path starting with "/" is a path in the repository.
//
// Overview, section 4.3, rule 2: every number in a report comes from a file the flow wrote in results/.
// The reports therefore hold no result typed by hand: a table is read from its CSV file, and a number in
// a sentence is taken from its file with `grab` (a pattern in a text file) or from a CSV row. If a file
// changes, the PDF changes with it; if a file no longer holds what a sentence quotes, the build stops.

// The first capture group of `pattern` in a text file, or stop the build.
#let grab(path, pattern) = {
  let m = read(path).match(regex(pattern))
  assert(m != none, message: path + " no longer contains: " + pattern)
  m.captures.at(0)
}

// Every match of `pattern` in a text file, as arrays of capture groups.
#let grab-all(path, pattern) = {
  let found = read(path).matches(regex(pattern))
  assert(found.len() > 0, message: path + " no longer contains: " + pattern)
  found.map(m => m.captures)
}

// A CSV file as a list of dictionaries, one per row, keyed by the header.
#let rows(path) = csv(path, row-type: dictionary)

// The one row of a table whose column `key` equals `value`, or stop the build.
#let row(table, key, value) = {
  let r = table.find(r => r.at(key) == value)
  assert(r != none, message: "no row with " + key + " = " + value)
  r
}

// A number with exactly `d` decimals and a real minus sign.
#let fix(x, d) = {
  let v = calc.round(float(x), digits: d)
  let s = str(calc.abs(v))
  if d > 0 {
    if not s.contains(".") { s += "." }
    s += "0" * (d - s.split(".").at(1).len())
  }
  if v < 0 { "−" + s } else { s }
}

// The same with an explicit sign, for differences.
#let signed(x, d) = if float(x) > 0 { "+" + fix(x, d) } else { fix(x, d) }

// (b - a) / a in percent.
#let change(a, b) = (float(b) - float(a)) / float(a) * 100

// A cell name without the group or library prefix.
#let short(name) = name.replace("dd2_gc1__", "").replace("sky130_fd_sc_hd__", "")

// A file of the repository, named where a number or a claim comes from.
#let f(path) = text(size: 0.88em, raw(path))

// A table with rules above, below and under its header only.
#let data-table(columns: (), align: left, header: (), ..cells) = table(
  columns: columns,
  align: align,
  stroke: none,
  inset: (x: 4pt, y: 2.6pt),
  table.hline(stroke: 0.7pt),
  table.header(..header.map(h => strong(h))),
  table.hline(stroke: 0.4pt),
  ..cells,
  table.hline(stroke: 0.7pt),
)

// A note that something is not final, or is for the members to write.
#let pending(title, body) = block(
  width: 100%,
  inset: 7pt,
  stroke: (left: 2pt + rgb("#b45309")),
  fill: rgb("#fff7ed"),
  [*#title* #body],
)

// Page, fonts and headings of both reports. Only fonts that ship with Typst are used, so the PDF does
// not depend on the machine.
#let setup(title: "", body) = {
  set document(title: title)
  set page(
    paper: "a4",
    margin: (x: 1.9cm, top: 1.8cm, bottom: 1.9cm),
    footer: context align(center, text(size: 8pt, fill: luma(90))[
      #title #h(1em) · #h(1em) page #counter(page).display() of #counter(page).final().first()
    ]),
  )
  set text(font: "Libertinus Serif", size: 9.8pt, lang: "en")
  set par(justify: true, leading: 0.56em, spacing: 0.8em)
  show raw: set text(font: "DejaVu Sans Mono", size: 0.84em)
  set heading(numbering: "1.1")
  show heading.where(level: 1): it => block(above: 1.1em, below: 0.6em, text(size: 12.5pt, it))
  show heading.where(level: 2): it => block(above: 0.9em, below: 0.5em, text(size: 10.4pt, it))
  show figure.caption: set text(size: 8.8pt)
  show figure: set block(above: 0.9em, below: 0.9em)
  set figure(gap: 0.5em)
  show table: set text(size: 8.6pt)
  set list(indent: 0.6em, spacing: 0.5em)
  set enum(indent: 0.6em, spacing: 0.5em)
  body
  // The number of pages, read back by report/build.py to check the handout's limits.
  context [#metadata(counter(page).final().first()) <pages>]
}
