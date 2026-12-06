"""
Randomised correctness test: compares all four algorithms against a reference
(repeated str.find) on 20,000 small random (T, P) pairs, including a binary
alphabet where matches, overlapping matches and Rabin-Karp spurious hits are
frequent.
Run:  python tests/test_random.py
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from stringmatch import ALGORITHMS, DNA, ENGLISH, Alphabet, random_string  # noqa: E402


def reference(T, P):
    out, pos = [], T.find(P)
    while pos != -1:
        out.append(pos)
        pos = T.find(P, pos + 1)
    return out


def main():
    rng = random.Random(12345)
    alphabets = [Alphabet("Binary", "AC"), DNA, ENGLISH]
    spurious_total = 0
    for it in range(20000):
        A = alphabets[it % 3]
        n = rng.randint(1, 300)
        m = rng.randint(1, min(n, 12))
        T, P = random_string(n, A, rng), random_string(m, A, rng)
        ref = reference(T, P)
        for name, func in ALGORITHMS:
            shifts, _, _, spurious = func(T, P, A)
            if shifts != ref:
                sys.exit(f"FAIL: {name}  T={T!r}  P={P!r}  got {shifts}, expected {ref}")
            spurious_total += spurious
    print(f"PASS: 20000 random cases x 4 algorithms "
          f"(Rabin-Karp spurious hits exercised: {spurious_total})")


if __name__ == "__main__":
    main()
