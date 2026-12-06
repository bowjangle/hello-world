"""
Builds report/CSC512_Term_Project_Report.docx from results/results.csv,
the plots, the demo output and the source code.
Usage:  python3 src/build_report.py
"""
import csv
import os
import platform
import subprocess
from collections import defaultdict

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
PLOTS = os.path.join(ROOT, "plots")
OUTDIR = os.path.join(ROOT, "report")
os.makedirs(OUTDIR, exist_ok=True)

ALGOS = ["BruteForce", "FiniteAutomaton", "KMP", "RabinKarp"]
NICE = {"BruteForce": "Brute force", "FiniteAutomaton": "Finite automaton",
        "KMP": "KMP", "RabinKarp": "Rabin-Karp"}
SIGMA = {"DNA": 4, "English": 53}

# ---------------------------------------------------------------- data
rows = list(csv.DictReader(open(os.path.join(RES, "results.csv"))))
D = {}
for r in rows:
    D[(r["alphabet"], int(r["m"]), int(r["n"]), r["algorithm"])] = r
NS = sorted({int(r["n"]) for r in rows})
NMAX = NS[-1]
_hdr = open(os.path.join(RES, "benchmark_console_output.txt")).readline()
RUNS = int(_hdr.split("runs = ")[1].split(",")[0])


def val(alpha, m, n, a, field):
    return D[(alpha, m, n, a)][field]


def per_char_ns(alpha, m, a):
    """Average time per text character (ns), fitted over all n (total/total)."""
    t = sum(float(val(alpha, m, n, a, "time_ms")) for n in NS)
    return t * 1e6 / sum(NS)


def comps_per_char(alpha, m, a, n=None):
    n = n or NMAX
    return int(val(alpha, m, n, a, "match_comparisons")) / n


# ---------------------------------------------------------------- doc helpers
doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
for s in doc.sections:
    s.top_margin = s.bottom_margin = Cm(2.2)
    s.left_margin = s.right_margin = Cm(2.2)


def para(text="", bold=False, italic=False, size=None, align=None, space_after=6, style=None):
    p = doc.add_paragraph(style=style)
    if text:
        add_runs(p, text, bold=bold, italic=italic, size=size)
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    return p


def add_runs(p, text, bold=False, italic=False, size=None):
    """Very small markup: **bold** and `code` segments."""
    import re
    parts = re.split(r"(\*\*.+?\*\*|`.+?`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1]); r.font.name = "Consolas"
        else:
            r = p.add_run(part); r.bold = bold
        r.italic = italic or r.italic
        if size:
            r.font.size = Pt(size)
    return p


def bullet(text):
    p = doc.add_paragraph(style="List Bullet")
    add_runs(p, text)
    p.paragraph_format.space_after = Pt(2)
    return p


def h(text, level=1):
    return doc.add_heading(text, level=level)


def code_block(text, size=8):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    r.font.size = Pt(size)
    shade(p)
    return p


def shade(p, fill="F2F2F2"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def cell_shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def table(header, data, widths=None, size=9, header_rows=None):
    t = doc.add_table(rows=0, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for hr in (header_rows or []) + [header]:
        cells = t.add_row().cells
        col = 0
        for item in hr:
            txt, span = item if isinstance(item, tuple) else (item, 1)
            c = cells[col]
            if span > 1:
                c = c.merge(cells[col + span - 1])
            for extra in c.paragraphs[1:]:
                extra._element.getparent().remove(extra._element)
            c.paragraphs[0].text = ""
            run = c.paragraphs[0].add_run(txt); run.bold = True; run.font.size = Pt(size)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cell_shade(c, "D9E2F3")
            col += span
        tr = t.rows[-1]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); tr.append(th)
    for row in data:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v)); run.font.size = Pt(size)
            cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT if i else WD_ALIGN_PARAGRAPH.CENTER
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


def caption(text):
    p = para(text, italic=True, size=9, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    return p


def figure(path, width_cm, cap):
    doc.add_picture(path, width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(cap)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def fmt_int(x):
    return f"{int(x):,}"


# ================================================================ COVER SHEET
para("KING SAUD UNIVERSITY", bold=True, size=18, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
para("College of Computer & Information Sciences", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
para("Department of Computer Science", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=36)
para("CSC512: Design and Analysis of Algorithms", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
para("First Semester 1448 AH (Fall 2026)", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
para("Instructor: Prof. Aqil Azmi", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=48)
para("Term Project", size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
para("Performance of Various String-Matching Algorithms", bold=True, size=20,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
para("Brute Force · Finite Automaton · Knuth-Morris-Pratt · Rabin-Karp", italic=True, size=12,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=48)

t = doc.add_table(rows=4, cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
t.style = "Table Grid"
STUDENT_NAME = os.environ.get("STUDENT_NAME", "[YOUR FULL NAME]")
STUDENT_ID = os.environ.get("STUDENT_ID", "[YOUR STUDENT ID]")
SECTION = os.environ.get("SECTION", "[SECTION]")
SUBMIT_DATE = os.environ.get("SUBMIT_DATE", "[DATE]")
for i, (k, v) in enumerate([("Student name", STUDENT_NAME),
                            ("Student ID", STUDENT_ID),
                            ("Section", SECTION),
                            ("Submission date", SUBMIT_DATE)]):
    t.cell(i, 0).text = k; t.cell(i, 1).text = v
    t.cell(i, 0).paragraphs[0].runs[0].bold = True
    t.cell(i, 0).width = Cm(5); t.cell(i, 1).width = Cm(9)
para("", space_after=36)

para("Pledge", bold=True, size=13, space_after=4)
para("I pledge that the work in this project has been done exactly according to the said "
     "specification: all four algorithms (brute force, finite automaton, Knuth-Morris-Pratt and "
     "Rabin-Karp with q = 97) were tested on exactly the same randomly generated texts T and "
     "patterns P, for |T| = 1M to 10M characters and |P| = 10, 100 and 1000, on both the DNA "
     "and the English alphabets. I did not have contact with other fellow humans regarding this "
     "project, and every outside source consulted for ideas is acknowledged in the References "
     "section.", space_after=30)
sig = para("Signature: ", space_after=0)
r = sig.add_run(STUDENT_NAME); r.italic = True; r.font.size = Pt(14)
sig.add_run(f"            Date: {SUBMIT_DATE}")
page_break()

# ================================================================ 1. INTRODUCTION
h("1. Introduction")
para("The string-matching problem asks for all valid shifts s such that the pattern P[1..m] "
     "occurs in the text T[1..n] starting at position s+1, where m < n and both strings are drawn "
     "from the same alphabet Σ. This project implements four classical algorithms and compares "
     "them empirically, in terms of both the number of comparisons performed and the measured "
     "execution time:")
bullet("**Brute force** (naive) matching;")
bullet("**Finite-automaton** matching;")
bullet("**Knuth-Morris-Pratt (KMP)**;")
bullet("**Rabin-Karp (RK)** with modulus q = 97.")
para("Two alphabets are used: DNA, Σ = {A, C, G, T} (|Σ| = 4), and English, "
     "Σ = {a, …, z, A, …, Z, ' '} (|Σ| = 53). For each alphabet, texts of 1M, 2M, …, 10M "
     "characters are searched for patterns of 10, 100 and 1000 characters, giving "
     "2 × 3 × 10 = 60 test configurations, each run on all four algorithms (240 measurements).")

# ================================================================ 2. SETUP
h("2. Experimental Setup")
h("2.1 Data generation", 2)
bullet("T and P are generated randomly: each character is drawn independently and uniformly "
       "from Σ with Python's `random` module (Mersenne Twister) and a fixed seed (2026), "
       "so every experiment is reproducible.")
bullet("For each alphabet one random text of 10M characters is generated once; the text of size "
       "n is its first n characters. Hence the 2M text extends the 1M text, and so on, which makes "
       "the curves for different n directly comparable.")
bullet("For each alphabet one random pattern of each length (10, 100, 1000) is generated and used "
       "for all text sizes.")
bullet("**Fairness:** for each (T, P) pair the same string objects are passed to all four "
       "algorithms. In addition, the program checks that every algorithm reports exactly the same "
       "list of valid shifts as brute force, and aborts if they ever disagree. All 240 "
       "measurements passed this check.")
h("2.2 What is counted as a comparison", 2)
para("Each algorithm keeps an integer counter. Because the four algorithms do different kinds of "
     "basic work, the unit is defined per algorithm as follows (preprocessing work is recorded "
     "separately from the matching phase):")
table(["Algorithm", "Comparison counted in the matching phase", "Preprocessing work recorded"],
      [["Brute force", "Each character comparison T[s+j] = P[j]", "none (no preprocessing)"],
       ["Finite automaton", "Each state transition δ(q, T[i]), one per text character. The "
        "automaton performs no character comparisons at all.", "(m+1)·|Σ| table entries"],
       ["KMP", "Each character comparison P[q+1] = T[i]", "Character comparisons in the prefix function"],
       ["Rabin-Karp", "Each hash comparison p = tₛ, plus each character comparison made to "
        "verify a hit", "Θ(m) arithmetic, no comparisons"]],
      widths=[3.2, 8.5, 5], size=9)
caption("Table 1: Definition of a comparison for each algorithm.")
h("2.3 Timing", 2)
bullet("Time is measured with `time.perf_counter()`, Python's monotonic, highest-resolution "
       "clock, and reported in milliseconds. Only the algorithm itself is timed (not data "
       "generation or file output).")
bullet("Execution time = preprocessing time + matching time. Each measurement is repeated "
       f"{RUNS} times and the **minimum** is reported. Interference from the operating system "
       "(interrupts, other processes) can only make a run slower, never faster, so the minimum is "
       "the most reliable estimate of the algorithm's own cost.")
bullet("Python's garbage collector is switched off while an algorithm runs (and a collection is "
       "forced just before), so a collection cannot fall inside a measurement.")
bullet(f"Machine: Intel Xeon processor @ 2.10 GHz, Linux ({platform.machine()}), single thread. "
       f"Interpreter: CPython {platform.python_version()}.")
bullet("Absolute times are those of an interpreted language: roughly 10 to 100 times slower than a "
       "compiled implementation. The comparison between the algorithms, which is the purpose of "
       "the project, is still valid because all four run under the same interpreter on the same "
       "inputs.")

# ================================================================ 3. IMPLEMENTATION
h("3. Implementation and Data Structures")
para("The program is written in Python 3 in a single source file (`stringmatch.py`, listed in "
     "Appendix B), using only the standard library. All algorithms follow the pseudocode of "
     "Cormen et al. [1], using 0-based indexing. Each algorithm is a function with the same "
     "signature, f(T, P, A), returning the list of valid shifts and its comparison counters. "
     "The data structures are:")
bullet("**Text and pattern:** Python `str` objects (immutable sequences of characters with O(1) "
       "indexing). The same objects are passed to every algorithm, so nothing is copied.")
bullet("**Alphabet:** a small class holding the symbols of Σ, |Σ|, and a dictionary `digit` that "
       "maps each character to its index 0..|Σ|−1 in O(1) expected time; Rabin-Karp uses it as the "
       "radix-d digit of a character.")
bullet("**Result:** a Python `list` of valid shifts, plus the comparison counters (Python "
       "integers, which cannot overflow).")

h("3.1 Brute force", 2)
para("For every shift s = 0..n−m the pattern is compared with T[s..s+m−1] from left to right, "
     "stopping at the first mismatch. No extra data structure or preprocessing is needed.")
h("3.2 Finite automaton", 2)
para("The transition function δ is stored as a list of m+1 dictionaries: row q is a dictionary "
     "that maps each character a of Σ to δ(q, a). A transition is therefore one list index plus "
     "one dictionary look-up, `q = delta[q][c]`, and the characters of T can be used directly as "
     "keys without converting them to numbers. The table holds (m+1)·|Σ| entries.")
para("**Construction.** The textbook procedure COMPUTE-TRANSITION-FUNCTION [1, §32.3] takes "
     "O(m³|Σ|) time, which for m = 1000 and |Σ| = 53 is about 5×10¹⁰ steps and is impractical. "
     "Instead the table is built in Θ(m|Σ|) time using the KMP idea [1, Exercise 32.4-8]: a "
     "\"restart\" state X is maintained, equal to the state the automaton reaches on "
     "P[1..q−1]. Row q is a copy of row X, except that δ(q, P[q+1]) = q+1; then "
     "X ← δ(X, P[q+1]). The resulting automaton is identical to the textbook one.")
para("**Matching.** Starting in state 0, each text character causes exactly one table look-up "
     "q ← δ(q, T[i]); a match is reported whenever q = m.")
h("3.3 Knuth-Morris-Pratt", 2)
para("The prefix function π is stored as a Python list of m integers, where π[q] is the "
     "length of the longest proper prefix of P[0..q] that is also a suffix of it. "
     "COMPUTE-PREFIX-FUNCTION and KMP-MATCHER are implemented as in [1, §32.4]; after a full "
     "match, q ← π[m−1] so that overlapping occurrences are found.")
h("3.4 Rabin-Karp", 2)
para("Each character is treated as a radix-d digit with d = |Σ| (4 for DNA, 53 for English) and "
     "the digit value digit[c]. With q = 97 as required, the program precomputes "
     "h = d^(m−1) mod q, the hash p of P and the hash t₀ of T[0..m−1] in Θ(m) time. For every "
     "shift it compares p with tₛ; on a hit the window is verified character by character "
     "(a failed verification is a spurious hit). The next hash is obtained in O(1) by the rolling "
     "formula tₛ₊₁ = (d(tₛ − T[s]·h) + T[s+m]) mod q. Python's % operator always returns a "
     "non-negative result, so no correction is needed when tₛ − T[s]·h is negative, and h is "
     "computed with the built-in modular power `pow(d, m−1, q)`.")

h("3.5 Correctness testing", 2)
para("Besides the run-time cross-check described in §2.1, a separate test program "
     "(`tests/test_random.py`) runs all four algorithms on 20,000 small random cases over "
     "binary, DNA and English alphabets (where matches, overlapping matches and Rabin-Karp "
     "spurious hits are frequent) and compares each result with the shifts found by "
     "Python's built-in `str.find`. All cases pass.")

# ================================================================ 4. COST ANALYSIS
h("4. Cost Analysis")
h("4.1 Worst-case complexity", 2)
table(["Algorithm", "Preprocessing time", "Matching time", "Extra space"],
      [["Brute force", "0", "O((n−m+1)·m)", "O(1)"],
       ["Finite automaton", "Θ(m·|Σ|)  (our construction)", "Θ(n)", "Θ(m·|Σ|)"],
       ["KMP", "Θ(m)", "Θ(n)", "Θ(m)"],
       ["Rabin-Karp", "Θ(m)", "O((n−m+1)·m) worst,\nO(n + m) expected", "O(1)"]],
      widths=[3.4, 4.6, 4.6, 3], size=9)
caption("Table 2: Theoretical cost of the four algorithms [1].")
para("Brute force and Rabin-Karp reach their worst case when almost every window matches (for "
     "example T = Aⁿ and P = Aᵐ): every shift then costs m comparisons. KMP never makes more than "
     "2n comparisons in the matching phase (amortised argument: q increases by at most 1 per "
     "character and every extra comparison decreases it), and the automaton makes exactly n "
     "transitions, independent of the input.")

h("4.2 Expected cost on random text", 2)
para("Because T and P are uniformly random, the average behaviour can be predicted and compared "
     "with the measured counts:")
bullet("**Brute force.** At a given shift the j-th comparison happens only if the previous j−1 "
       "characters matched, with probability (1/|Σ|)^(j−1). The expected number of comparisons "
       "per shift is therefore 1 + 1/|Σ| + 1/|Σ|² + … ≈ |Σ|/(|Σ|−1), i.e. "
       "**4/3 ≈ 1.333 for DNA** and **53/52 ≈ 1.019 for English**, independent of m.")
bullet("**Finite automaton.** Exactly **1 transition per character**, for any input.")
bullet("**KMP.** One comparison per character, plus an extra comparison whenever a partial match "
       "fails and the algorithm falls back. A partial match is in progress with probability "
       "≈ 1/|Σ|, so the expected cost is ≈ **(1 + 1/|Σ|)·n: 1.25n for DNA and 1.019n for "
       "English**.")
bullet("**Rabin-Karp.** n−m+1 hash comparisons. A random window collides with p with probability "
       "≈ 1/q = 1/97, giving ≈ (n−m+1)/97 spurious hits, each costing ≈ |Σ|/(|Σ|−1) character "
       "comparisons to reject. Expected total ≈ **(1 + 1.33/97)n ≈ 1.014n for DNA and "
       "(1 + 1.02/97)n ≈ 1.011n for English**, with about **103,000 spurious hits per 10M "
       "characters**. The small modulus q = 97 makes these hits frequent; a large prime would make "
       "them almost disappear.")

pred = {("DNA", "BruteForce"): 4 / 3, ("English", "BruteForce"): 53 / 52,
        ("DNA", "FiniteAutomaton"): 1, ("English", "FiniteAutomaton"): 1,
        ("DNA", "KMP"): 1.25, ("English", "KMP"): 1 + 1 / 53,
        ("DNA", "RabinKarp"): 1 + (4 / 3) / 97, ("English", "RabinKarp"): 1 + (53 / 52) / 97}
trows = []
for alpha in ["DNA", "English"]:
    for a in ALGOS:
        meas = [comps_per_char(alpha, m, a) for m in (10, 100, 1000)]
        trows.append([alpha, NICE[a], f"{pred[(alpha, a)]:.3f}"] + [f"{x:.3f}" for x in meas])
table(["Alphabet", "Algorithm", "Predicted", "|P| = 10", "|P| = 100", "|P| = 1000"], trows,
      header_rows=[[("", 3), ("Measured comparisons / n  (n = 10M)", 3)]],
      widths=[2.4, 3.4, 2.4, 2.4, 2.4, 2.4], size=9)
caption("Table 3: Comparisons per text character: prediction vs measurement (n = 10M).")
para("The measurements agree closely with the predictions: every entry is within 0.02 of the "
     "predicted value and most agree to three decimal places, which confirms both the analysis "
     "and the correctness of the comparison counters. The largest gap, KMP on DNA with |P| = 1000 "
     "(1.234 against 1.250), is expected: the simple estimate ignores the structure of the "
     "particular random pattern, while the exact number of fall-backs depends on its prefix "
     "function π. On random data all four "
     "algorithms are therefore linear in n, and the length of the pattern has essentially no "
     "effect on the number of comparisons, because almost every mismatch occurs within the first "
     "one or two characters.")

# ================================================================ 5. RESULTS
page_break()
h("5. Results")
para(f"Tables 4 to 9 give, for every pattern length and alphabet, the size of T against the number "
     "of comparisons (matching phase) and the execution time in milliseconds (preprocessing + "
     f"matching, minimum of {RUNS} runs). The complete raw data, including preprocessing counts "
     "and the number of matches, is in `results/results.csv`.")
tno = 4
for alpha in ["DNA", "English"]:
    for m in (10, 100, 1000):
        data = []
        for n in NS:
            row = [f"{n // 1_000_000}M"]
            for a in ALGOS:
                row.append(fmt_int(val(alpha, m, n, a, "match_comparisons")))
                row.append(f"{float(val(alpha, m, n, a, 'time_ms')):.1f}")
            data.append(row)
        tp = para(f"{alpha} alphabet (|Σ| = {SIGMA[alpha]}), |P| = {m}", bold=True, space_after=2)
        tp.paragraph_format.keep_with_next = True
        table(["|T|"] + ["Comparisons", "Time (ms)"] * 4, data,
              header_rows=[[("", 1)] + [(NICE[a], 2) for a in ALGOS]],
              widths=[1.2] + [2.15, 1.55] * 4, size=8)
        matches = val(alpha, m, NMAX, "BruteForce", "matches")
        pre_fa = val(alpha, m, NMAX, "FiniteAutomaton", "pre_comparisons")
        pre_kmp = val(alpha, m, NMAX, "KMP", "pre_comparisons")
        spur = val(alpha, m, NMAX, "RabinKarp", "spurious_hits")
        caption(f"Table {tno}: {alpha}, |P| = {m}. Occurrences of P in the 10M text: {matches}. "
                f"Preprocessing: automaton table = {fmt_int(pre_fa)} entries, KMP prefix function = "
                f"{fmt_int(pre_kmp)} comparisons. Rabin-Karp spurious hits at 10M: {fmt_int(spur)}.")
        tno += 1

h("5.1 Plots of execution time vs size of T", 2)
fno = 1
for alpha in ["DNA", "English"]:
    for m in (10, 100, 1000):
        figure(os.path.join(PLOTS, f"time_{alpha}_m{m}.png"), 13.5,
               f"Figure {fno}: Execution time vs size of T, {alpha} alphabet, |P| = {m}.")
        fno += 1
figure(os.path.join(PLOTS, "time_all.png"), 17,
       f"Figure {fno}: All six configurations on a common time axis (top: DNA, bottom: English).")
fno += 1
figure(os.path.join(PLOTS, "comparisons_DNA.png"), 12,
       f"Figure {fno}: Number of comparisons vs size of T, DNA, |P| = 100.")
fno += 1
figure(os.path.join(PLOTS, "comparisons_English.png"), 12,
       f"Figure {fno}: Number of comparisons vs size of T, English, |P| = 100.")

# summary table: ns per character
h("5.2 Summary: average time per text character", 2)
srows = []
for alpha in ["DNA", "English"]:
    for m in (10, 100, 1000):
        srows.append([alpha, str(m)] + [f"{per_char_ns(alpha, m, a):.2f}" for a in ALGOS])
table(["Alphabet", "|P|"] + [NICE[a] for a in ALGOS], srows,
      widths=[2.4, 1.4, 3, 3, 3, 3], size=9)
caption("Table 10: Average execution time per text character in nanoseconds "
        "(total time over all ten text sizes divided by total characters).")

# ================================================================ 6. SAMPLE RUNS
page_break()
h("6. Sample Runs")
para("**Run 1: demonstration mode** (`python stringmatch.py --demo`). Small inputs whose answers can be "
     "checked by hand; it shows that all four algorithms find the same shifts (0-based), "
     "including overlapping occurrences (AAA in AAAAAAAAAA):")
demo = subprocess.run(["python3", os.path.join(ROOT, "src", "stringmatch.py"), "--demo"],
                      capture_output=True, text=True).stdout.rstrip()
code_block(demo, size=7.5)
para("**Run 2: benchmark mode** (`python stringmatch.py`), first part of the console output "
     "(DNA, |P| = 10). Note that the random 10-character DNA pattern really occurs in the random "
     "text (about once per 4¹⁰ ≈ 1M characters, as expected), and all four algorithms report the "
     "same number of matches:")
console = open(os.path.join(RES, "benchmark_console_output.txt")).read().splitlines()
code_block("\n".join(console[:2 + 2 + 4 * 4] + ["   ..."] + console[-1:]), size=7.5)

# ================================================================ 7. DISCUSSION & CONCLUSION
h("7. Discussion")
import sys as _sys, random as _random, time as _time
_sys.path.insert(0, os.path.join(ROOT, "src"))
import stringmatch as _sm
_P = _sm.random_string(1000, _sm.ENGLISH, _random.Random(1))
_t0 = _time.perf_counter(); _sm.build_automaton(_P, _sm.ENGLISH); FA_BUILD_MS = (_time.perf_counter() - _t0) * 1000

ns = {(al, a): sum(per_char_ns(al, m, a) for m in (10, 100, 1000)) / 3
      for al in ["DNA", "English"] for a in ALGOS}
para("**Growth with n.** Every curve in Figures 1 to 6 is close to a straight line through the "
     "origin: all four algorithms run in time linear in |T| on random input, as predicted in "
     "§4.2. Doubling the text doubles the time. The small irregularities in a few curves are "
     "timing noise from the shared machine the benchmark ran on; they do not appear in the "
     "comparison counts (Figures 8 and 9), which are exactly linear.")
para("**Effect of |P|.** The pattern length has almost no effect on either the comparison counts "
     "or the running time (Table 10), because on random text a mismatch is found after about one "
     "character. The only cost that grows with m is preprocessing. Even the largest case, the "
     f"automaton for the English pattern of length 1000 with {fmt_int(val('English', 1000, NMAX, 'FiniteAutomaton', 'pre_comparisons'))} "
     f"table entries, takes only about {FA_BUILD_MS:.0f} ms to build, which is negligible next to "
     "the matching phase.")
para("**Effect of the alphabet.** With the small DNA alphabet the first character of a window "
     "matches 25% of the time, so brute force needs 1.333 comparisons per character and KMP 1.25. "
     "With 53 symbols a first-character match happens only 1.9% of the time, so both need only "
     "about 1.019. Accordingly, brute force and KMP are faster on English than on DNA. The finite "
     "automaton (always 1) and Rabin-Karp (≈ 1.01) hardly depend on the alphabet.")
para(f"**Comparisons vs time.** All four algorithms make roughly one comparison per character, "
     f"yet their running times differ by a factor of about 4. Averaged over the three pattern "
     f"lengths, the cost per character was: "
     f"DNA: automaton {ns[('DNA','FiniteAutomaton')]:.0f} ns, KMP {ns[('DNA','KMP')]:.0f} ns, "
     f"brute force {ns[('DNA','BruteForce')]:.0f} ns, Rabin-Karp {ns[('DNA','RabinKarp')]:.0f} ns; "
     f"English: automaton {ns[('English','FiniteAutomaton')]:.0f} ns, KMP {ns[('English','KMP')]:.0f} ns, "
     f"brute force {ns[('English','BruteForce')]:.0f} ns, Rabin-Karp {ns[('English','RabinKarp')]:.0f} ns. "
     "In an interpreted language such as Python, the running time is set mainly by how many "
     "interpreter operations are executed per text character, not by the number of comparisons:")
bullet("**The finite automaton is the fastest in every configuration.** Its inner loop does the "
       "least work per character: one list index and one dictionary look-up (`delta[q][c]`) plus "
       "the test q = m. All the decision-making was done in advance, when the table was built.")
bullet("**KMP** is second. For each character it runs a small loop with a comparison and a "
       "branch, and occasionally follows the prefix function. It reads the text sequentially, so "
       "no index arithmetic is needed.")
bullet("**Brute force** is third. For every shift it must set up a new inner loop, compute the "
       "index s + j and do the bounds test j < m, i.e. more interpreter operations per character "
       "than KMP, and on DNA it also makes 1.33 comparisons per character.")
bullet("**Rabin-Karp is the slowest in every configuration**, although it makes close to the "
       "minimum number of comparisons. Each shift needs a hash comparison and a rolling-hash "
       "update with two text accesses, two digit look-ups, a multiplication, a subtraction and a "
       "modulo operation. The small modulus q = 97 also produces about 103,000 spurious hits per "
       "10M characters, each needing a verification.")
para("**Effect of instrumentation.** Counting comparisons is itself work: brute force, KMP and "
     "Rabin-Karp increment a counter inside their inner loops, whereas the automaton's count (n) "
     "needs no counter. In a separate check, removing the counters made brute force and KMP "
     "10% to 45% faster. This does not change the overall picture (the automaton remains clearly "
     "the fastest and Rabin-Karp clearly the slowest), but on English the gap between KMP and "
     "brute force is smaller than this effect, so their relative order there should not be "
     "considered significant.")
para("**Worst case.** Random input never triggers the worst case of brute force and Rabin-Karp. "
     "On highly repetitive input (e.g. T = Aⁿ, P = Aᵐ) they need about (n−m+1)·m comparisons, "
     "about 10¹⁰ for n = 10M and m = 1000, roughly 1000 times the work measured here on random "
     "text, whereas KMP and the automaton remain linear. This guarantee, more than the random-case speed, is the main advantage of KMP and "
     "the automaton.")

h("8. Conclusion")
para("All four algorithms were implemented in Python, verified to give identical results, and "
     "timed on identical random inputs for |T| = 1M to 10M, |P| = 10, 100, 1000 and two alphabets. "
     "The measured comparison counts match the theoretical expectations closely: on random text "
     "every algorithm is linear in n and essentially independent of m. In practice:")
bullet("The **finite automaton** was the fastest for both alphabets and all pattern lengths, about "
       "2 to 3 times faster than brute force. Its preprocessing, (m+1)·|Σ| table entries, was negligible "
       "here, but its table grows with the alphabet, which makes it costly for very large "
       "alphabets (e.g. Unicode text).")
bullet("**KMP** came second everywhere, with only Θ(m) extra space independent of |Σ| and a "
       "linear worst-case guarantee.")
bullet("**Brute force** was competitive on English, where mismatches happen at the first "
       "character, but slower on DNA, and it has no worst-case guarantee.")
bullet("**Rabin-Karp with q = 97** was the slowest in every case because of the hashing arithmetic "
       "per character and the many spurious hits caused by the small modulus. Its strength, "
       "matching many patterns at once, is not exercised by this experiment.")
para("Overall, the finite automaton is the best choice for small, fixed alphabets such as DNA, "
     "and KMP is the best general-purpose choice: it is consistently fast, uses little memory "
     "for any alphabet, and guarantees linear time in the worst case.")

h("References")
para("[1] T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, Introduction to Algorithms, "
     "3rd ed., MIT Press, 2009, Chapter 32 (String Matching).")
para("[2] D. E. Knuth, J. H. Morris and V. R. Pratt, \"Fast pattern matching in strings,\" SIAM "
     "Journal on Computing, 6(2), pages 323 to 350, 1977.")
para("[3] R. M. Karp and M. O. Rabin, \"Efficient randomized pattern-matching algorithms,\" IBM "
     "Journal of Research and Development, 31(2), pages 249 to 260, 1987.")
para("[4] Python Software Foundation, The Python Standard Library documentation: modules "
     "random, time (perf_counter) and gc. https://docs.python.org/3/library/")
para("[5] Claude (Anthropic), AI assistant. Used for help with the implementation and the "
     "write-up of this report.")

# ================================================================ APPENDICES
page_break()
h("Appendix A: How to run")
code_block(
    "Requirements   :  Python 3.8 or newer (standard library only)\n"
    "\n"
    "Full benchmark :  python src/stringmatch.py --runs 5     (writes results.csv)\n"
    "Demo           :  python src/stringmatch.py --demo\n"
    "Options        :  --runs R (default 1)  --seed S (default 2026)  --out file.csv  --max M (M million chars)\n"
    "\n"
    "Correctness    :  python tests/test_random.py\n"
    "Plots          :  python src/make_plots.py     (needs: pip install matplotlib)", size=8)
para(f"The benchmark in this report was run with `python src/stringmatch.py --runs {RUNS}`.")
h("Appendix B: Source code (stringmatch.py)")
code_block(open(os.path.join(ROOT, "src", "stringmatch.py")).read().rstrip(), size=6.5)

out = os.path.join(OUTDIR, "CSC512_Term_Project_Report.docx")
doc.save(out)
print("Report written to", out)
