CSC512 Term Project - Performance of Various String-Matching Algorithms
=======================================================================
Language: Python 3 (standard library only for the algorithms).

report/   CSC512_Term_Project_Report.docx  (editable - put your name/ID on the cover)
          CSC512_Term_Project_Report.pdf
src/      stringmatch.py    - the four algorithms + benchmark  (this is the program)
          make_plots.py     - draws the plots from results/results.csv
          build_report.py   - regenerates the report from the results
tests/    test_random.py    - randomized correctness test (20,000 cases)
results/  results.csv, benchmark_console_output.txt
plots/    all figures (PNG)

Python is interpreted, so the .py file is the executable: run it with python.

Run benchmark:  python src/stringmatch.py --runs 5     (~15 min, writes results.csv)
Demo:           python src/stringmatch.py --demo
Test:           python tests/test_random.py
Plots:          pip install matplotlib   then  python src/make_plots.py
Report:         pip install python-docx  then  python src/build_report.py
