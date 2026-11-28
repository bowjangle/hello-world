CSC512 Term Project - Performance of Various String-Matching Algorithms
=======================================================================

report/   CSC512_Term_Project_Report.docx  (editable - put your name/ID on the cover)
          CSC512_Term_Project_Report.pdf
src/      stringmatch.cpp   - the four algorithms + benchmark (C++17)
          make_plots.py     - draws the plots from results/results.csv
          build_report.py   - regenerates the report from the results
tests/    test_random.cpp   - randomized correctness test (20,000 cases)
bin/      stringmatch.exe   - Windows executable
          stringmatch       - Linux executable
results/  results.csv, benchmark_console_output.txt
plots/    all figures (PNG)

Build:   g++ -O2 -std=c++17 -o stringmatch src/stringmatch.cpp
Run:     stringmatch --runs 11          (full benchmark -> results.csv, ~1-2 min)
         stringmatch --demo             (small worked examples)
Plots:   pip install matplotlib  then  python src/make_plots.py
Report:  pip install python-docx then  python src/build_report.py
