"""
CSC512 - Design and Analysis of Algorithms - Term Project
Performance of Various String-Matching Algorithms

Algorithms compared (all follow Cormen et al., "Introduction to Algorithms"):
  1. Brute force (naive)
  2. Finite automaton
  3. Knuth-Morris-Pratt (KMP)
  4. Rabin-Karp (RK) with modulus q = 97

Two alphabets:
  DNA     : {A, C, G, T}                  (|Sigma| = 4)
  English : {a..z, A..Z, ' '}             (|Sigma| = 53)

Text sizes n = 1M, 2M, ..., 10M characters; pattern sizes m = 10, 100, 1000.
T and P are generated randomly (uniform over the alphabet, fixed seed).
Every algorithm receives exactly the same T and P.

Run:  python stringmatch.py                  (full benchmark -> results.csv)
      python stringmatch.py --demo           (small worked example)
      python stringmatch.py --runs 3 --seed 2026 --out results.csv --max 10

Every algorithm returns (shifts, pre_comparisons, match_comparisons, spurious_hits),
where shifts is the list of valid shifts (0-based starting positions).
"""

import argparse
import gc
import random
import sys
import time

RK_Q = 97          # Rabin-Karp modulus required by the project
MILLION = 1_000_000


# ---------------------------------------------------------------------------
# Alphabets: the symbols of Sigma plus a dictionary char -> digit 0..|Sigma|-1.
# The digit is used as the radix-d digit by Rabin-Karp.
# ---------------------------------------------------------------------------
class Alphabet:
    def __init__(self, name, chars):
        self.name = name
        self.chars = chars
        self.sigma = len(chars)
        self.digit = {c: i for i, c in enumerate(chars)}


DNA = Alphabet("DNA", "ACGT")
ENGLISH = Alphabet("English",
                   "abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ" " ")


# ===========================================================================
# 1. BRUTE FORCE  -- O((n-m+1) m) worst case, no preprocessing.
#    Comparison = one character comparison T[s+j] vs P[j].
# ===========================================================================
def brute_force(T, P, A):
    n, m = len(T), len(P)
    shifts = []
    comps = 0
    for s in range(n - m + 1):
        j = 0
        while j < m:
            comps += 1
            if T[s + j] != P[j]:
                break
            j += 1
        if j == m:
            shifts.append(s)
    return shifts, 0, comps, 0


# ===========================================================================
# 2. FINITE AUTOMATON -- preprocessing O(m |Sigma|), matching Theta(n).
#    Data structure: the transition function delta is a list of m+1
#    dictionaries; delta[q][a] is the next state from state q on character a.
#    It is built in O(m |Sigma|) time with the KMP idea (state X is the state
#    the automaton reaches on P[1..q-1]) instead of the O(m^3 |Sigma|)
#    textbook construction, which is infeasible for m = 1000.
#    Comparison = one state transition (one table look-up per text character);
#    the automaton performs no character comparisons at all.
# ===========================================================================
def build_automaton(P, A):
    m = len(P)
    delta = [None] * (m + 1)
    delta[0] = {a: 0 for a in A.chars}
    delta[0][P[0]] = 1
    X = 0                                   # "restart" state
    for q in range(1, m + 1):
        row = dict(delta[X])                # copy the row of state X
        if q < m:
            row[P[q]] = q + 1               # forward edge on P[q]
            X = delta[X][P[q]]              # advance the restart state
        delta[q] = row
    return delta, (m + 1) * A.sigma         # table entries computed


def finite_automaton_match(T, P, delta):
    m = len(P)
    shifts = []
    q = 0
    for i, c in enumerate(T):
        q = delta[q][c]
        if q == m:
            shifts.append(i - m + 1)
    return shifts, len(T)                   # exactly one transition per char


def finite_automaton(T, P, A):
    delta, pre = build_automaton(P, A)
    shifts, comps = finite_automaton_match(T, P, delta)
    return shifts, pre, comps, 0


# ===========================================================================
# 3. KNUTH-MORRIS-PRATT -- preprocessing Theta(m), matching Theta(n).
#    Data structure: prefix function pi (list of m ints); pi[q] is the length
#    of the longest proper prefix of P[0..q] that is also a suffix of P[0..q].
#    Comparison = one character comparison (in both phases).
# ===========================================================================
def compute_prefix_function(P):
    m = len(P)
    pi = [0] * m
    k = 0
    comps = 0
    for q in range(1, m):
        while True:
            comps += 1
            if P[k] == P[q]:
                k += 1
                break
            if k == 0:
                break
            k = pi[k - 1]
        pi[q] = k
    return pi, comps


def kmp_match(T, P, pi):
    m = len(P)
    shifts = []
    comps = 0
    q = 0                                   # number of characters matched
    for i, c in enumerate(T):
        while True:
            comps += 1
            if P[q] == c:
                q += 1
                break
            if q == 0:
                break
            q = pi[q - 1]
        if q == m:
            shifts.append(i - m + 1)
            q = pi[m - 1]                   # look for the next match
    return shifts, comps


def kmp(T, P, A):
    pi, pre = compute_prefix_function(P)
    shifts, comps = kmp_match(T, P, pi)
    return shifts, pre, comps, 0


# ===========================================================================
# 4. RABIN-KARP -- preprocessing Theta(m), matching O((n-m+1) m) worst case,
#    expected O(n + m) when there are few valid shifts.
#    Radix d = |Sigma|, modulus q = 97 (as required by the project).
#    Comparison = one hash comparison (p == t_s) plus one character comparison
#    for every character checked when the hashes agree.
# ===========================================================================
def rabin_karp(T, P, A):
    n, m = len(T), len(P)
    d, q = A.sigma, RK_Q
    dig = A.digit

    # Preprocessing: h = d^(m-1) mod q, hash of P and of T[0..m-1].
    h = pow(d, m - 1, q)
    p = t = 0
    for i in range(m):
        p = (d * p + dig[P[i]]) % q
        t = (d * t + dig[T[i]]) % q

    shifts = []
    hash_comps = char_comps = spurious = 0
    last = n - m
    for s in range(last + 1):
        hash_comps += 1
        if p == t:                          # hit: verify character by character
            j = 0
            while j < m:
                char_comps += 1
                if T[s + j] != P[j]:
                    break
                j += 1
            if j == m:
                shifts.append(s)
            else:
                spurious += 1
        if s < last:                        # rolling hash: t_{s+1} from t_s
            # Python's % always returns a non-negative result.
            t = ((t - dig[T[s]] * h) * d + dig[T[s + m]]) % q
    return shifts, 0, hash_comps + char_comps, spurious


ALGORITHMS = [("BruteForce", brute_force),
              ("FiniteAutomaton", finite_automaton),
              ("KMP", kmp),
              ("RabinKarp", rabin_karp)]


# ===========================================================================
# Random data generation (uniform over the alphabet, Mersenne Twister).
# ===========================================================================
def random_string(length, A, rng):
    return "".join(rng.choices(A.chars, k=length))


# ===========================================================================
# Timing: time.perf_counter (monotonic, highest resolution). The garbage
# collector is switched off while an algorithm runs so that it cannot
# interrupt the measurement. Over several runs the minimum time is kept:
# outside interference can only make a run slower, never faster.
# ===========================================================================
def timed_run(func, T, P, A, runs):
    best = float("inf")
    result = None
    for _ in range(runs):
        gc.collect()
        gc.disable()
        t0 = time.perf_counter()
        r = func(T, P, A)
        elapsed = (time.perf_counter() - t0) * 1000.0
        gc.enable()
        best = min(best, elapsed)
        if result is None:
            result = r
    return result, best


# ===========================================================================
# Demo mode: small hand-checkable examples.
# ===========================================================================
def demo():
    cases = [(DNA, "ACGTACGTTACGACGTACGACGTA", "ACGTA"),
             (DNA, "AAAAAAAAAA", "AAA"),
             (ENGLISH, "the cat sat on the mat with the hat", "the"),
             (ENGLISH, "abracadabra Abracadabra abracadabra", "abra")]
    for A, T, P in cases:
        print(f"Alphabet: {A.name}")
        print(f'T = "{T}"  (n = {len(T)})')
        print(f'P = "{P}"  (m = {len(P)})')
        for name, func in ALGORITHMS:
            shifts, _, comps, spurious = func(T, P, A)
            extra = f"  (spurious hits = {spurious})" if name == "RabinKarp" else ""
            print(f"  {name:<16} shifts = {shifts}  comparisons = {comps}{extra}")
        print()


# ===========================================================================
# Full benchmark
# ===========================================================================
def benchmark(runs, seed, out_file, max_millions):
    print(f"String-matching benchmark: n = 1M..{max_millions}M, m = 10/100/1000, "
          f"runs = {runs}, seed = {seed}\n", flush=True)
    with open(out_file, "w") as out:
        out.write("alphabet,m,n,algorithm,matches,pre_comparisons,match_comparisons,"
                  "spurious_hits,time_ms\n")
        for A in (DNA, ENGLISH):
            rng = random.Random(seed)
            # One random text of the maximum length per alphabet; the text of
            # size n is its first n characters, so larger texts extend smaller
            # ones and the curves are directly comparable.
            T_full = random_string(max_millions * MILLION, A, rng)
            for m in (10, 100, 1000):
                P = random_string(m, A, rng)
                print(f"=== Alphabet {A.name} (|Sigma| = {A.sigma}), |P| = {m} ===")
                print(f"{'n':>6} | {'algorithm':<16} {'matches':>8} {'comparisons':>14} "
                      f"{'time(ms)':>10} {'spurious':>10}", flush=True)
                for k in range(1, max_millions + 1):
                    T = T_full[:k * MILLION]
                    reference = None
                    for name, func in ALGORITHMS:
                        (shifts, pre, comps, spurious), ms = timed_run(func, T, P, A, runs)
                        # Correctness check: all algorithms must report the same shifts.
                        if reference is None:
                            reference = shifts
                        elif shifts != reference:
                            sys.exit(f"ERROR: {name} disagrees with brute force "
                                     f"(n={k}M, m={m}, {A.name})")
                        out.write(f"{A.name},{m},{k * MILLION},{name},{len(shifts)},"
                                  f"{pre},{comps},{spurious},{ms:.3f}\n")
                        print(f"{k:>5}M | {name:<16} {len(shifts):>8} {comps:>14} "
                              f"{ms:>10.1f} {spurious:>10}", flush=True)
                    out.flush()
                print()
    print(f"All four algorithms agreed on every test. Results written to {out_file}")


def main():
    ap = argparse.ArgumentParser(description="Compare four string-matching algorithms.")
    ap.add_argument("--demo", action="store_true", help="run small worked examples")
    ap.add_argument("--runs", type=int, default=1, help="repetitions per measurement (min kept)")
    ap.add_argument("--seed", type=int, default=2026, help="random seed")
    ap.add_argument("--out", default="results.csv", help="output CSV file")
    ap.add_argument("--max", type=int, default=10, help="largest text size in millions")
    args = ap.parse_args()
    if args.demo:
        demo()
    else:
        benchmark(args.runs, args.seed, args.out, args.max)


if __name__ == "__main__":
    main()
