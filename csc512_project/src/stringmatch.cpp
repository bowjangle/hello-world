// ============================================================================
// CSC512 - Design and Analysis of Algorithms - Term Project
// Performance of Various String-Matching Algorithms
//
// Algorithms compared (all follow Cormen et al., "Introduction to Algorithms"):
//   1. Brute force (naive)
//   2. Finite automaton
//   3. Knuth-Morris-Pratt (KMP)
//   4. Rabin-Karp (RK) with modulus q = 97
//
// Two alphabets:
//   DNA     : {A, C, G, T}                      (|Sigma| = 4)
//   English : {a..z, A..Z, ' '}                 (|Sigma| = 53)
//
// Text sizes n = 1M, 2M, ..., 10M characters; pattern sizes m = 10, 100, 1000.
// T and P are generated randomly (uniform over the alphabet, fixed seed).
// Every algorithm receives exactly the same T and P.
//
// Build :  g++ -O2 -std=c++17 -o stringmatch stringmatch.cpp
// Run   :  ./stringmatch                 (full benchmark -> results.csv)
//          ./stringmatch --demo          (small worked example, prints matches)
//          ./stringmatch --runs 5 --seed 2026 --out results.csv
// ============================================================================

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <string_view>
#include <vector>

using namespace std;
typedef long long ll;

// ----------------------------------------------------------------------------
// Alphabet: the set of characters plus a lookup table char -> digit 0..sigma-1.
// The digit table is used by the finite automaton (column index of the
// transition table) and by Rabin-Karp (radix-d digit of the hash).
// ----------------------------------------------------------------------------
struct Alphabet {
    string name;
    string chars;      // the symbols of Sigma
    int    sigma;      // |Sigma|
    int    digit[256]; // digit[c] = index of c in chars, -1 if c not in Sigma

    Alphabet(const string& nm, const string& cs) : name(nm), chars(cs) {
        sigma = (int)cs.size();
        for (int i = 0; i < 256; i++) digit[i] = -1;
        for (int i = 0; i < sigma; i++) digit[(unsigned char)cs[i]] = i;
    }
};

// Result of one algorithm on one (T, P) pair.
struct Result {
    vector<ll> shifts;        // valid shifts (0-based starting positions)
    ll preComparisons   = 0;  // comparisons done during preprocessing
    ll matchComparisons = 0;  // comparisons done during the matching phase
    ll spuriousHits     = 0;  // Rabin-Karp only
};

// ============================================================================
// 1. BRUTE FORCE   -- O((n-m+1) m) worst case, no preprocessing
//    Comparison = one character comparison T[s+j] vs P[j].
// ============================================================================
void bruteForce(string_view T, const string& P, Result& r) {
    const ll n = (ll)T.size(), m = (ll)P.size();
    const char* t = T.data();
    const char* p = P.data();
    ll comps = 0;
    for (ll s = 0; s <= n - m; s++) {
        ll j = 0;
        while (j < m) {
            comps++;
            if (t[s + j] != p[j]) break;
            j++;
        }
        if (j == m) r.shifts.push_back(s);
    }
    r.matchComparisons = comps;
}

// ============================================================================
// 2. FINITE AUTOMATON  -- preprocessing O(m |Sigma|), matching Theta(n)
//    Data structure: transition function delta stored as a flat array of
//    (m+1) x |Sigma| ints, delta[q*sigma + a] = next state.
//    It is built in O(m|Sigma|) time using the KMP idea (state X is the
//    state the automaton would be in after reading P[1..q-1]) instead of the
//    O(m^3 |Sigma|) textbook construction, which is infeasible for m = 1000.
//    Comparison = one state transition (one table look-up per text character);
//    the automaton performs no character comparisons at all.
// ============================================================================
vector<int> buildAutomaton(const string& P, const Alphabet& A, ll& preOps) {
    const int m = (int)P.size(), s = A.sigma;
    vector<int> delta((size_t)(m + 1) * s, 0);
    delta[A.digit[(unsigned char)P[0]]] = 1;     // delta(0, P[0]) = 1, others 0
    int X = 0;                                   // "restart" state
    for (int q = 1; q <= m; q++) {
        for (int a = 0; a < s; a++)              // copy the row of state X
            delta[(size_t)q * s + a] = delta[(size_t)X * s + a];
        if (q < m) {
            int c = A.digit[(unsigned char)P[q]];
            delta[(size_t)q * s + c] = q + 1;    // forward edge on P[q]
            X = delta[(size_t)X * s + c];        // advance the restart state
        }
    }
    preOps = (ll)(m + 1) * s;                    // table entries computed
    return delta;
}

void finiteAutomatonMatch(string_view T, const string& P, const Alphabet& A,
                          const vector<int>& delta, Result& r) {
    const ll n = (ll)T.size();
    const int m = (int)P.size(), s = A.sigma;
    const int* d = delta.data();
    const int* dig = A.digit;
    const unsigned char* t = (const unsigned char*)T.data();
    int q = 0;
    for (ll i = 0; i < n; i++) {
        q = d[(size_t)q * s + dig[t[i]]];
        if (q == m) r.shifts.push_back(i - m + 1);
    }
    r.matchComparisons = n;                      // exactly one transition per char
}

// ============================================================================
// 3. KNUTH-MORRIS-PRATT -- preprocessing Theta(m), matching Theta(n)
//    Data structure: prefix function pi[0..m-1] (int array).
//    pi[q] = length of the longest proper prefix of P[0..q] that is also a
//    suffix of P[0..q].
//    Comparison = one character comparison (in both phases).
// ============================================================================
vector<int> computePrefixFunction(const string& P, ll& comps) {
    const int m = (int)P.size();
    vector<int> pi(m, 0);
    int k = 0;
    comps = 0;
    for (int q = 1; q < m; q++) {
        while (true) {
            comps++;
            if (P[k] == P[q]) { k++; break; }
            if (k == 0) break;
            k = pi[k - 1];
        }
        pi[q] = k;
    }
    return pi;
}

void kmpMatch(string_view T, const string& P, const vector<int>& pi, Result& r) {
    const ll n = (ll)T.size();
    const int m = (int)P.size();
    const char* t = T.data();
    const char* p = P.data();
    const int* f = pi.data();
    ll comps = 0;
    int q = 0;                                   // number of characters matched
    for (ll i = 0; i < n; i++) {
        while (true) {
            comps++;
            if (p[q] == t[i]) { q++; break; }
            if (q == 0) break;
            q = f[q - 1];
        }
        if (q == m) {
            r.shifts.push_back(i - m + 1);
            q = f[m - 1];                        // look for the next match
        }
    }
    r.matchComparisons = comps;
}

// ============================================================================
// 4. RABIN-KARP -- preprocessing Theta(m), matching O((n-m+1) m) worst case,
//    expected O(n + m) when the number of valid shifts is small.
//    Radix d = |Sigma|, modulus q = 97 (as required by the project).
//    Comparison = one hash comparison (p == t_s) plus one character
//    comparison for every character checked when the hashes agree.
// ============================================================================
const int RK_Q = 97;

void rabinKarp(string_view T, const string& P, const Alphabet& A, Result& r) {
    const ll n = (ll)T.size(), m = (ll)P.size();
    const int d = A.sigma, q = RK_Q;
    const int* dig = A.digit;
    const unsigned char* t = (const unsigned char*)T.data();
    const unsigned char* p = (const unsigned char*)P.data();

    // Preprocessing: h = d^(m-1) mod q, hash of P and of T[0..m-1].
    int h = 1;
    for (ll i = 0; i < m - 1; i++) h = (h * d) % q;
    int hp = 0, ht = 0;
    for (ll i = 0; i < m; i++) {
        hp = (d * hp + dig[p[i]]) % q;
        ht = (d * ht + dig[t[i]]) % q;
    }

    ll hashComps = 0, charComps = 0, spurious = 0;
    for (ll s = 0; s <= n - m; s++) {
        hashComps++;
        if (hp == ht) {                          // hit: verify character by character
            ll j = 0;
            while (j < m) {
                charComps++;
                if (t[s + j] != p[j]) break;
                j++;
            }
            if (j == m) r.shifts.push_back(s);
            else spurious++;
        }
        if (s < n - m) {                         // rolling hash: t_{s+1} from t_s
            ht = (ht - (dig[t[s]] * h) % q + q) % q;
            ht = (ht * d + dig[t[s + m]]) % q;
        }
    }
    r.matchComparisons = hashComps + charComps;
    r.spuriousHits = spurious;
}

// ============================================================================
// Random data generation (uniform over the alphabet, Mersenne Twister).
// ============================================================================
string randomString(ll len, const Alphabet& A, mt19937_64& rng) {
    uniform_int_distribution<int> dist(0, A.sigma - 1);
    string s((size_t)len, ' ');
    for (ll i = 0; i < len; i++) s[(size_t)i] = A.chars[dist(rng)];
    return s;
}

// ============================================================================
// Timing helper: milliseconds as double, using a monotonic clock.
// ============================================================================
typedef chrono::steady_clock Clock;
static double msSince(Clock::time_point t0) {
    return chrono::duration<double, milli>(Clock::now() - t0).count();
}
// Minimum of the repeated runs: system noise can only add time, so the
// fastest run is the best estimate of the algorithm's own cost.
static double minimum(const vector<double>& v) {
    return *min_element(v.begin(), v.end());
}

// Run one algorithm `runs` times on (T, P); keep the minimum times.
// Algorithm ids: 0 = brute force, 1 = finite automaton, 2 = KMP, 3 = Rabin-Karp.
const char* ALGO_NAME[4] = {"BruteForce", "FiniteAutomaton", "KMP", "RabinKarp"};

Result runAlgorithm(int algo, string_view T, const string& P, const Alphabet& A,
                    int runs, double& preMs, double& matchMs) {
    vector<double> pre, mat;
    Result best;
    for (int k = 0; k < runs; k++) {
        Result r;
        r.shifts.reserve(64);
        auto t0 = Clock::now();
        if (algo == 0) {
            pre.push_back(0.0);                  // no preprocessing
            t0 = Clock::now();
            bruteForce(T, P, r);
            mat.push_back(msSince(t0));
        } else if (algo == 1) {
            vector<int> delta = buildAutomaton(P, A, r.preComparisons);
            pre.push_back(msSince(t0));
            t0 = Clock::now();
            finiteAutomatonMatch(T, P, A, delta, r);
            mat.push_back(msSince(t0));
        } else if (algo == 2) {
            vector<int> pi = computePrefixFunction(P, r.preComparisons);
            pre.push_back(msSince(t0));
            t0 = Clock::now();
            kmpMatch(T, P, pi, r);
            mat.push_back(msSince(t0));
        } else {
            // Rabin-Karp's preprocessing (h, hash of P, first window) is a
            // handful of O(m) arithmetic steps and is timed with the matching.
            pre.push_back(0.0);
            rabinKarp(T, P, A, r);
            mat.push_back(msSince(t0));
        }
        if (k == 0) best = r;
    }
    preMs = minimum(pre);
    matchMs = minimum(mat);
    return best;
}

// ============================================================================
// Demo mode: small hand-checkable example on both alphabets.
// ============================================================================
static void printShifts(const vector<ll>& v) {
    printf("[");
    for (size_t i = 0; i < v.size(); i++) printf("%s%lld", i ? ", " : "", v[i]);
    printf("]");
}

void demo(const Alphabet& dna, const Alphabet& eng) {
    struct Case { const Alphabet* A; string T, P; };
    vector<Case> cases = {
        {&dna, "ACGTACGTTACGACGTACGACGTA", "ACGTA"},
        {&dna, "AAAAAAAAAA", "AAA"},
        {&eng, "the cat sat on the mat with the hat", "the"},
        {&eng, "abracadabra Abracadabra abracadabra", "abra"},
    };
    for (auto& c : cases) {
        printf("Alphabet: %s\nT = \"%s\"  (n = %zu)\nP = \"%s\"  (m = %zu)\n",
               c.A->name.c_str(), c.T.c_str(), c.T.size(), c.P.c_str(), c.P.size());
        for (int a = 0; a < 4; a++) {
            double pm, mm;
            Result r = runAlgorithm(a, c.T, c.P, *c.A, 1, pm, mm);
            printf("  %-16s shifts = ", ALGO_NAME[a]);
            printShifts(r.shifts);
            printf("  comparisons = %lld", r.matchComparisons);
            if (a == 3) printf("  (spurious hits = %lld)", r.spuriousHits);
            printf("\n");
        }
        printf("\n");
    }
}

// ============================================================================
// main: full benchmark
// ============================================================================
int main(int argc, char** argv) {
    int runs = 5;
    unsigned long long seed = 2026;
    string outFile = "results.csv";
    bool doDemo = false;
    ll maxMillions = 10;

    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--demo")) doDemo = true;
        else if (!strcmp(argv[i], "--runs") && i + 1 < argc) runs = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--seed") && i + 1 < argc) seed = strtoull(argv[++i], 0, 10);
        else if (!strcmp(argv[i], "--out") && i + 1 < argc) outFile = argv[++i];
        else if (!strcmp(argv[i], "--max") && i + 1 < argc) maxMillions = atoll(argv[++i]);
        else {
            fprintf(stderr, "usage: %s [--demo] [--runs R] [--seed S] [--out file.csv] [--max M]\n", argv[0]);
            return 1;
        }
    }

    Alphabet dna("DNA", "ACGT");
    string engChars;
    for (char c = 'a'; c <= 'z'; c++) engChars += c;
    for (char c = 'A'; c <= 'Z'; c++) engChars += c;
    engChars += ' ';
    Alphabet eng("English", engChars);

    if (doDemo) { demo(dna, eng); return 0; }

    FILE* out = fopen(outFile.c_str(), "w");
    if (!out) { perror(outFile.c_str()); return 1; }
    fprintf(out, "alphabet,m,n,algorithm,matches,pre_comparisons,match_comparisons,"
                 "spurious_hits,pre_ms,match_ms,total_ms\n");

    const ll MILLION = 1000000;
    const int patternLengths[3] = {10, 100, 1000};
    const Alphabet* alphabets[2] = {&dna, &eng};

    printf("String-matching benchmark: n = 1M..%lldM, m = 10/100/1000, runs = %d, seed = %llu\n\n",
           maxMillions, runs, seed);

    for (const Alphabet* A : alphabets) {
        mt19937_64 rng(seed);
        // One random text of the maximum length is generated per alphabet;
        // the text of size n is its first n characters (a prefix), so larger
        // texts extend smaller ones and the curves are directly comparable.
        string Tfull = randomString(maxMillions * MILLION, *A, rng);
        for (int m : patternLengths) {
            string P = randomString(m, *A, rng);
            printf("=== Alphabet %s (|Sigma| = %d), |P| = %d ===\n", A->name.c_str(), A->sigma, m);
            printf("%6s | %-16s %8s %14s %10s %10s\n", "n", "algorithm", "matches",
                   "comparisons", "time(ms)", "spurious");
            // The text of size k million is a view of the first k million
            // characters of Tfull (no copy). To protect the measurements from
            // slow drifts in machine speed, the repetitions are interleaved:
            // each round runs every (size, algorithm) pair once, and the
            // minimum time over all rounds is kept for each pair.
            const int K = (int)maxMillions;
            vector<vector<Result>> res(K + 1, vector<Result>(4));
            vector<vector<double>> bestPre(K + 1, vector<double>(4, 1e300));
            vector<vector<double>> bestMat(K + 1, vector<double>(4, 1e300));
            for (int round = 0; round < runs; round++) {
                for (int k = 1; k <= K; k++) {
                    string_view T(Tfull.data(), (size_t)(k * MILLION));
                    for (int a = 0; a < 4; a++) {
                        double preMs, matchMs;
                        Result r = runAlgorithm(a, T, P, *A, 1, preMs, matchMs);
                        if (round == 0) res[k][a] = r;
                        bestPre[k][a] = min(bestPre[k][a], preMs);
                        bestMat[k][a] = min(bestMat[k][a], matchMs);
                    }
                }
            }
            for (int k = 1; k <= K; k++) {
                for (int a = 0; a < 4; a++) {
                    const Result& r = res[k][a];
                    // Correctness check: all algorithms must report the same shifts.
                    if (a > 0 && r.shifts != res[k][0].shifts) {
                        fprintf(stderr, "ERROR: %s disagrees with brute force (n=%lld, m=%d, %s)\n",
                                ALGO_NAME[a], k * MILLION, m, A->name.c_str());
                        return 2;
                    }
                    double preMs = bestPre[k][a], matchMs = bestMat[k][a];
                    fprintf(out, "%s,%d,%lld,%s,%zu,%lld,%lld,%lld,%.4f,%.4f,%.4f\n",
                            A->name.c_str(), m, k * MILLION, ALGO_NAME[a], r.shifts.size(),
                            r.preComparisons, r.matchComparisons, r.spuriousHits,
                            preMs, matchMs, preMs + matchMs);
                    printf("%5dM | %-16s %8zu %14lld %10.3f %10lld\n", k, ALGO_NAME[a],
                           r.shifts.size(), r.matchComparisons, preMs + matchMs, r.spuriousHits);
                }
            }
            printf("\n");
            fflush(out);
        }
    }
    fclose(out);
    printf("All four algorithms agreed on every test. Results written to %s\n", outFile.c_str());
    return 0;
}
