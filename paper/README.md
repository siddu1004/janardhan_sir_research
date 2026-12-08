# Immune-KS Research Paper (`paper/`)

This directory contains the complete, submission-ready **IEEE two-column (`IEEEtran`, journal mode)** manuscript for **Immune-KS**.

## Directory Contents

- `main.tex` — Complete IEEE two-column manuscript (Sections I–X + Appendices A–C).
- `refs.bib` — BibTeX bibliography; every entry verified (DOI or arXiv ID where available).
- `figures/` — Original unmodified PNG figures copied directly from `../immune_k_congestion/results/`:
  - `paper_headtohead.png` (IEEE 30-bus 30-seed comparison vs. Varghese et al., 2025)
  - `case2_ieee57.png` (IEEE 57-bus two-line congestion comparison)
  - `healing_study.png` (Targeted tissue-damage healing vs. uniform margin cost/resilience)
  - `dynamic_study.png` (10-seed dynamic forward overload comparison and Seed-0 trace)
  - `fig3_before_ours.png` (Base-case IEEE 30-bus AC Newton-Raphson verification matching Fig. 3a)

## How to Compile

### Option A: Using `latexmk` (Recommended)
```bash
cd paper
latexmk -pdf -bibtex main.tex
```

### Option B: Standard `pdflatex` + `bibtex` Sequence
```bash
cd paper
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

### Option C: Overleaf
Zip the `paper/` folder (`main.tex`, `refs.bib`, and `figures/`) and upload it to Overleaf with **pdfLaTeX** selected as the compiler and `main.tex` as the main document. Ensure the `IEEEtran` class is available (included by default in TeX Live, MiKTeX, and Overleaf).

## Status

- Authors: Vanguri Satya Sai Siddardh and N. Janarthanan (Dept. of EEE, Amrita School of Engineering, Coimbatore).
- All 34 references are real and were checked against Crossref or arXiv. Five are Amrita papers.
- `main.pdf` is the compiled draft shared with the guide for review. No `TODO` markers remain.
