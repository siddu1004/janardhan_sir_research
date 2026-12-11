---
name: plain-academic-writing
description: "Use when drafting or revising paper text, abstracts, reply letters or reports in this repository: write plain, specific, evidence-led prose and remove the stock phrasing, puffery and filler typical of machine-generated text"
metadata:
  version: "1.0.0"
  source: style-guide
---

# Plain Academic Writing

Write like a careful engineer reporting results: specific, measured, and short.
This is a style guide for clarity. It does not replace honest disclosure: any
use of AI tools stays declared in the paper's AI-use statement.

## 1. Words to cut or replace

These words are overused in machine-generated text and add nothing. Replace
them with the plain word, or delete them.

| Avoid | Use instead |
|---|---|
| delve into, dive into | study, examine, test |
| showcase, underscore, highlight (as filler) | show |
| leverage, harness, utilize | use |
| robust, seamless, cutting-edge, state-of-the-art (unmeasured) | say what was measured |
| pivotal, crucial, vital, paramount | important, or nothing |
| intricate, multifaceted, nuanced | name the specific complication |
| landscape, realm, tapestry, journey | field, area, or nothing |
| foster, bolster, empower, unlock | help, increase, allow |
| comprehensive, holistic | complete, or list what is covered |
| notably, importantly, it is worth noting that | delete; state the fact |
| furthermore, moreover, additionally (every paragraph) | "also", or start the sentence directly |
| in conclusion, overall, in summary (inside sections) | delete |

## 2. Phrases to remove

- Puffery: "stands as a testament to", "plays a vital role in", "paves the way
  for", "a game-changer", "rich", "groundbreaking".
- Editorial commentary that tells the reader what to think: "this is
  particularly interesting", "this highlights the importance of".
- Empty hedges and throat-clearing: "it is important to note", "in today's
  rapidly evolving world", "in the realm of".
- Closing summaries that repeat the paragraph.
- "Not only X but also Y" and "It's not just X, it's Y" constructions.

## 3. Structure habits to avoid

- **Rule of three by default.** Do not group adjectives or clauses in threes
  unless there really are three items.
- **Uniform paragraphs.** Let length follow content: some paragraphs are one
  sentence, some are long.
- **Bullet lists for argument.** Use lists only for truly parallel items
  (criteria, steps, settings). Arguments go in prose.
- **Bold-labelled mini-headings in every paragraph.** Use section headings
  instead.
- **Em dashes as a default connector.** Prefer a full stop, comma, colon or
  parentheses.
- **Symmetric "On one hand / on the other hand" balancing** when the evidence is
  one-sided.

## 4. What to write instead

- **Lead with the result and the number.** "Immune-KS was feasible in 10 of 10
  runs (13 load flows, 57.6 ms)", not "Immune-KS demonstrates robust
  performance".
- **One claim per sentence, with its evidence**: seeds, p-value, table or figure.
- **Use the active voice and "we"** for what the authors did.
- **Name the thing.** Say "the 57-bus 1.05x case", not "challenging scenarios".
- **State limits plainly**: "C1b is not met ($p=0.064$)".
- **Prefer short, common words**; keep technical terms exact and consistent.
- **Calibrate claims.** Say "to our knowledge" for novelty, and never say "first"
  or "unique" without a search to back it.

## 5. Revision pass (run on every draft)

1. Search the draft for every word in Section 1 and every phrase in Section 2;
   rewrite each hit.
2. For each paragraph, ask: what is the one claim, and where is its evidence?
   Delete sentences that carry neither.
3. Check each list of three: are there really three items?
4. Read the abstract and conclusion aloud. Cut any sentence a reviewer would
   call vague.
5. Check that every number in the text matches its table or result file.

## 6. Boundaries

- Do not add deliberate errors, random word swaps, or other tricks meant to
  fool AI detectors. The aim is clear writing, not disguise.
- Do not change or weaken an AI-use declaration. If the text was drafted with
  AI tools, the declaration says so.
