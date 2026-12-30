---
name: journal-submission
description: "Use when preparing a manuscript for a journal: choosing a journal from the priority list, formatting it to the journal's template, checking it against the journal's rules (abstract, keywords, highlights, page limit, required declarations), verifying references, checking text overlap (plagiarism) with sources and the authors' other papers, and editing for plain, readable English."
metadata:
  version: "1.0.0"
---

# Journal submission

Scripts are in `scripts/`; journal rules and the priority list are in `journals.json`.

## 1. Pick the journal
Follow `priority` in `journals.json` (EPSR, IJEPES, SEGAN, TPWRS, Energy Reports, e-Prime). Submit to one journal at a time. Read `access` for fees: IJEPES is fully open access with a fee; EPSR has a no-fee subscription route.

## 2. Re-check the rules first
Every rule has `verified`. `false` means it is the publisher's usual practice or a third-party report, not read from the journal's own Guide for Authors. Before submitting, open the journal's Guide for Authors, confirm each rule, and update `journals.json` with the value, `"verified": true`, the source URL and the date. Never state an unverified rule to the user as fact.

## 3. Format
`python3 scripts/format_for.py <IEEEtran.tex> <JOURNAL_ID> <out_dir>`
Elsevier journals use `ieee_to_elsarticle.py` (elsarticle preprint, 12 pt, line numbers, elsarticle-num references). IEEE journals keep the IEEEtran source. The converter has this repository's author block built in; change it for other papers. To add a journal, add an entry to `journals.json`; for a new template, add a converter and a branch in `format_for.py`.

## 4. Check against the rules
`python3 scripts/check_journal.py <tex> <pdf> <JOURNAL_ID> [highlights.txt]`
Abstract length, keyword count, highlights (count and characters), page limit, required sections, unresolved references. Fix every FAIL; do not submit with one.

## 5. Verify content
- References: `python3 scripts/verify_refs.py refs.bib`. Each DOI must resolve on Crossref with a matching title. Add DOIs where missing.
- Numbers: every number in the text must come from a script output in the repository at the cited commit. Never type a number that no script produced.
- Claims: negative and non-significant results stay in the abstract and conclusions.

## 6. Overlap (plagiarism) check
`python3 scripts/overlap_check.py <pdf> --bib refs.bib --against <other papers by the same authors>`
Compares word 8-grams with the abstracts of cited works (from OpenAlex) and with the authors' other papers. Shared author blocks, licence sentences and reference lists are expected; any shared passage of body text must be rewritten in new words or quoted and cited. This is a self-check only: the journal's own Similarity Check (iThenticate) decides.

## 7. Plain writing
`python3 scripts/plain_style.py <tex>` flags sentences over 35 words and stock phrases. Rewrite them in short, direct sentences with concrete numbers. This is for readability only. Do not edit text in order to make it pass an AI detector, and never weaken or remove the declaration of generative AI use: it must state the real extent, by tool.

## 8. Package
Per journal: PDF, LaTeX source with `.bbl`, figures, cover letter naming that journal, highlights, AI-use attribution, README. The cover letter discloses the extent of AI use and invites the editor's guidance.
