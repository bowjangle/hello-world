"""
CSC512 Term Project - plotting script.
Reads results/results.csv (written by stringmatch) and produces:
  plots/time_<alphabet>_m<m>.png        execution time vs |T|, one per (alphabet, |P|)
  plots/time_all.png                    the six plots above in one 2x3 grid
  plots/comparisons_<alphabet>.png      number of comparisons vs |T| (|P| = 100)
Usage:  python3 src/make_plots.py
"""
import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(ROOT, "results", "results.csv")
OUT = os.path.join(ROOT, "plots")
os.makedirs(OUT, exist_ok=True)

ALGOS = ["BruteForce", "FiniteAutomaton", "KMP", "RabinKarp"]
LABEL = {"BruteForce": "Brute force", "FiniteAutomaton": "Finite automaton",
         "KMP": "KMP", "RabinKarp": "Rabin-Karp (q = 97)"}
STYLE = {"BruteForce": ("#1f77b4", "o"), "FiniteAutomaton": ("#2ca02c", "s"),
         "KMP": ("#d62728", "^"), "RabinKarp": ("#9467bd", "D")}

# data[(alphabet, m, algo)] = list of (n, total_ms, match_comparisons)
data = defaultdict(list)
with open(CSV) as f:
    for row in csv.DictReader(f):
        key = (row["alphabet"], int(row["m"]), row["algorithm"])
        data[key].append((int(row["n"]), float(row["total_ms"]), int(row["match_comparisons"])))
for k in data:
    data[k].sort()

ALPHABETS = ["DNA", "English"]
MS = [10, 100, 1000]


def draw_time(ax, alpha, m):
    for a in ALGOS:
        pts = data[(alpha, m, a)]
        col, mk = STYLE[a]
        ax.plot([p[0] / 1e6 for p in pts], [p[1] for p in pts], marker=mk, color=col,
                label=LABEL[a], linewidth=1.6, markersize=4)
    sigma = 4 if alpha == "DNA" else 53
    ax.set_title(f"{alpha} (|Σ| = {sigma}), |P| = {m}")
    ax.set_xlabel("Size of T (million characters)")
    ax.set_ylabel("Execution time (ms)")
    ax.set_xticks(range(1, 11))
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)


for alpha in ALPHABETS:
    for m in MS:
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        draw_time(ax, alpha, m)
        ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, f"time_{alpha}_m{m}.png"), dpi=200)
        plt.close(fig)

fig, axes = plt.subplots(2, 3, figsize=(16, 9))
for i, alpha in enumerate(ALPHABETS):
    for j, m in enumerate(MS):
        draw_time(axes[i][j], alpha, m)
axes[0][0].legend()
fig.tight_layout()
fig.savefig(os.path.join(OUT, "time_all.png"), dpi=150)
plt.close(fig)

for alpha in ALPHABETS:
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for a in ALGOS:
        pts = data[(alpha, 100, a)]
        col, mk = STYLE[a]
        ax.plot([p[0] / 1e6 for p in pts], [p[2] / 1e6 for p in pts], marker=mk, color=col,
                label=LABEL[a], linewidth=1.6, markersize=4)
    ax.set_title(f"{alpha}: comparisons vs size of T (|P| = 100)")
    ax.set_xlabel("Size of T (million characters)")
    ax.set_ylabel("Comparisons (millions)")
    ax.set_xticks(range(1, 11))
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, f"comparisons_{alpha}.png"), dpi=200)
    plt.close(fig)

print("Plots written to", OUT)
