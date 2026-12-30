---
name: journal-submission
description: "Use when the user wants a manuscript prepared for, formatted for, checked against, or submitted to a journal (EPSR, IJEPES, SEGAN, IEEE TPWRS, Energy Reports, e-Prime or another): asks which journal, then formats the paper to that journal's template and presentation rules, applies its AI-use disclosure policy, checks every rule in the journal library, verifies references, checks text overlap, and builds a ready-to-upload package with a report."
metadata:
  version: "2.0.0"
---

# Journal submission

The journal library is `journals.json`. The pipeline is `scripts/prepare.py`. Run everything from the repository root.

## Step 1. Ask which journal
Run `python3 .claude/skills/journal-submission/scripts/prepare.py --list` and show the user the list in priority order with each journal's fit and fees. Ask the user which journal, using AskUserQuestion (most-fitting first). Do not choose for them. If they name a journal that is not in the library, go to "Adding a journal" first.

## Step 2. Do everything for that journal
```
python3 .claude/skills/journal-submission/scripts/prepare.py <IEEEtran source .tex> <JOURNAL_ID> <out_dir> \
  --letters <cover-letter dir> --highlights <highlights .docx/.txt> \
  --extra <AI-use attribution PDF> <other files> --against <the authors' other papers .pdf>
```
It does, in order:
1. **Format:** Elsevier journals become elsarticle (preprint, 12 pt, line numbers, numbered references); IEEE journals stay IEEEtran.
2. **Journal-specific content:**
   - If the library names an `abstract_variant` (TPWRS: 150-200 words, no abbreviations or references), that abstract is used.
   - The AI disclosure follows the publisher's policy. Elsevier uses its own declaration section immediately before the references. IEEE puts it in the Acknowledgment, with a citation to the AI system in every section.
3. **Rule checks** from the library: page limit, abstract length and form, keyword count, highlights, required declarations, duplicated sections, AI disclosure placement and content, unresolved references.
4. **References:** every DOI is checked against Crossref.
5. **Overlap:** word 8-grams are compared against the cited works' abstracts and the authors' other papers.
6. **Plain-writing check:** advisory.
7. **Package:** PDF, LaTeX source with `.bbl`, cover letter for that journal, highlights, extras and `REPORT.md` with the verdict.

## Step 3. Fix and repeat until READY
For every FAIL in `REPORT.md`, fix the manuscript or the variant file, then rerun.
- Page limits that need cutting (TPWRS: 10 pages at submission) need the authors' decision on what to move to supplementary material. Propose a cut list and ask.
- Never change a number to pass a check, never drop a negative result, never weaken the AI declaration.
- Only after the verdict is READY, give the user the package.

## Rule library (`journals.json`)
- Each rule carries `verified` with `source` and `checked` date. `verified: true` only when read on the publisher's own page.
- Elsevier Guide-for-Authors pages (ScienceDirect) refuse automated readers, so their abstract/keyword/highlight limits stay unverified. Tell the user, and ask them to confirm those on the Guide for Authors before upload.
- Each entry also holds the journal's scope, its listed out-of-scope topics, fees and fit. When a paper touches an out-of-scope topic, say so and make the cover letter address it.

## Adding a journal
Read the journal's own Guide for Authors and scope page, using curl through the proxy (allowed hosts include ieee-pes.org and shop.elsevier.com). Add an entry with the template, AI policy, every limit with source and date, scope, out-of-scope list, fees and a cover-letter scope sentence. For a template not yet supported (Springer sn-jnl, Taylor & Francis interact, MDPI), add a converter in `scripts/` and a branch in `format_for.py`, and confirm the class file is installed (`kpsewhich`).

## Writing
`plain_style.py` flags long sentences and stock phrases; rewrite them short and concrete. This is for readability only: do not edit text to pass AI detectors. The declaration of AI use must state the real extent, by tool.
