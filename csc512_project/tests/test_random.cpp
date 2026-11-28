// Randomised correctness test: compares all four algorithms against a
// reference (std::string::find) on 20,000 small random (T, P) pairs,
// including tiny alphabets where matches and spurious hits are frequent.
#define main stringmatch_main
#include "../src/stringmatch.cpp"
#undef main
int main() {
    mt19937_64 rng(12345);
    Alphabet dna("DNA", "ACGT"), bin("Binary", "AC");
    string e; for (char c='a';c<='z';c++) e+=c; for (char c='A';c<='Z';c++) e+=c; e+=' ';
    Alphabet eng("English", e);
    const Alphabet* As[3] = {&bin, &dna, &eng};
    long tests = 0, spurious = 0;
    for (int it = 0; it < 20000; it++) {
        const Alphabet& A = *As[it % 3];
        ll n = 1 + rng() % 300, m = 1 + rng() % min<ll>(n, 12);
        string T = randomString(n, A, rng), P = randomString(m, A, rng);
        vector<ll> ref;
        for (size_t pos = T.find(P); pos != string::npos; pos = T.find(P, pos + 1)) ref.push_back(pos);
        for (int a = 0; a < 4; a++) {
            double x, y; Result r = runAlgorithm(a, T, P, A, 1, x, y);
            if (r.shifts != ref) { printf("FAIL algo=%s T=%s P=%s\n", ALGO_NAME[a], T.c_str(), P.c_str()); return 1; }
            if (a == 3) spurious += r.spuriousHits;
        }
        tests++;
    }
    printf("PASS: %ld random cases x 4 algorithms (Rabin-Karp spurious hits exercised: %ld)\n", tests, spurious);
}
