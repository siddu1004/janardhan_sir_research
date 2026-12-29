# AI-use declaration: which tool produced which code

This file answers, for both manuscripts, which AI tool produced which part of the code and text. It is derived from the repository's version history at commit `9926f0bbb3d927edfe7fcb553bef747f051017ca`, so every figure can be re-checked with `git log` and `git blame`.

## Tools used

- **Anthropic Claude**, through the Claude Code agent (version 2.1), whose commits are authored `Claude`, and through the Claude chat interface, which leaves no commits.
- **Google Antigravity**, a coding agent, whose commits are authored `Antigravity Agent`. The underlying model is not recorded in the history.
- **GitHub Copilot**, on two of the first author's commits that carry a `Co-authored-by: Copilot` tag.

Commits on `main` by tool:

| Tool | Commits |
|---|---|
| Claude Code (Anthropic Claude) | 209 |
| Google Antigravity | 66 |
| Authors' own accounts (the first commit and pull-request merges) | 12 |
| GitHub Copilot (co-author tag on the first author's commits) | 2 |

## How the attribution was made, and its limits

Each line of each current file was assigned, with `git blame`, to the commit that last changed it, and that commit to a tool by its author name or co-author tag. Limits:

1. Git records who **committed** a line, not who conceived it. Whatever the authors contributed without committing it themselves (research questions, method design, choice of experiments and test systems, instructions to the tools, checking of results) does not appear in these numbers; the CRediT statement in each paper gives the authors' roles.
2. Help from the Claude chat interface leaves no commits, so it is not counted.
3. A line changed later by another tool counts only for the last tool.
4. `Initial import (user)` is the repository's first commit (`35dd0a5`), made from the first author's account. The history does not show how that code was produced. None of it remains in either paper's code.
5. Any edit an author made and then committed through a tool counts for the tool.

## Share of current lines by tool

| Part | Files | Lines | Antigravity | Claude | Copilot | Initial import (user) | Other user commits |
|---|---|---|---|---|---|---|---|
| Paper 1 code (`immune_k_congestion/*.py`) | 34 | 14899 | 96% | 4% | – | – | – |
| Paper 2 code (`immune_k_congestion/heartweb/`) | 48 | 7510 | 42% | 58% | <1% | – | – |
| Paper 1 manuscript source (`paper/`) | 9 | 3741 | 29% | 71% | – | – | – |
| Paper 2 manuscript source (`paper2/`) | 5 | 2071 | 8% | 92% | – | – | – |
| Paper 2 protocols and notes (`heartweb/*.md`) | 92 | 3226 | 10% | 90% | <1% | – | – |

In short:

- **Paper 1 code:** almost all written by Google Antigravity. Claude Code added the later study scripts (`q1_dynamic.py`, `q1_extras.py`) and small edits.
- **Paper 2 code:** the simulation core (`body.py`, `heart*.py`, `web.py`) and its tests were written by Antigravity. The learning layer, closed loops, MPC baseline and statistics under `heartweb/shelm/` were written by Claude Code. Copilot's share is one small change.
- **Manuscripts:** most of the LaTeX source was committed by Claude Code, with earlier parts from Antigravity.

## Paper 1 code, file by file

| File | Lines | Created by | Antigravity | Claude | Copilot | Initial import (user) | Other user commits |
|---|---|---|---|---|---|---|---|
| `ablation.py` | 1527 | Antigravity | 97% | 3% | – | – | – |
| `ac_loadflow_5bus_original.py` | 242 | Antigravity | 100% | – | – | – | – |
| `ac_loadflow_v2.py` | 116 | Antigravity | 100% | – | – | – | – |
| `adaptive_executor.py` | 259 | Antigravity | 100% | – | – | – | – |
| `ai_cortex.py` | 273 | Antigravity | 100% | – | – | – | – |
| `baseline_acopf.py` | 356 | Antigravity | 100% | – | – | – | – |
| `baselines.py` | 289 | Antigravity | 100% | – | – | – | – |
| `bone_marrow.py` | 176 | Antigravity | 100% | – | – | – | – |
| `case118_pypower.py` | 769 | Antigravity | 100% | – | – | – | – |
| `case2_ieee57.py` | 200 | Antigravity | 93% | 7% | – | – | – |
| `case300_pypower.py` | 2076 | Antigravity | 100% | – | – | – | – |
| `case30_pypower.py` | 154 | Antigravity | 100% | – | – | – | – |
| `case57_pypower.py` | 207 | Antigravity | 100% | – | – | – | – |
| `compare_paper_30bus.py` | 115 | Antigravity | 100% | – | – | – | – |
| `congestion.py` | 429 | Antigravity | 100% | – | – | – | – |
| `dynamic_study.py` | 274 | Antigravity | 100% | – | – | – | – |
| `healing_study.py` | 108 | Antigravity | 100% | – | – | – | – |
| `immune_cells.py` | 1447 | Antigravity | 100% | – | – | – | – |
| `immune_router.py` | 522 | Antigravity | 100% | – | – | – | – |
| `learning_layer.py` | 383 | Antigravity | 100% | – | – | – | – |
| `llm_router.py` | 572 | Antigravity | 100% | – | – | – | – |
| `loadflow_nr.py` | 401 | Antigravity | 100% | – | – | – | – |
| `lymph_node_server.py` | 533 | Antigravity | 100% | – | – | – | – |
| `mas_immune_agents.py` | 360 | Antigravity | 100% | – | – | – | – |
| `paper_headtohead.py` | 273 | Antigravity | 95% | 5% | – | – | – |
| `predictive_cortex.py` | 347 | Antigravity | 100% | – | – | – | – |
| `q1_dynamic.py` | 234 | Claude | – | 100% | – | – | – |
| `q1_extras.py` | 269 | Claude | – | 100% | – | – | – |
| `queen_manager.py` | 335 | Antigravity | 100% | – | – | – | – |
| `run_his_aco_ga_study.py` | 519 | Antigravity | 100% | – | – | – | – |
| `run_immune_benchmark.py` | 417 | Antigravity | 100% | – | – | – | – |
| `test_immune_k_suite.py` | 414 | Antigravity | 100% | – | – | – | – |
| `test_immune_router.py` | 131 | Antigravity | 100% | – | – | – | – |
| `tissue_damage.py` | 172 | Antigravity | 100% | – | – | – | – |

## Paper 2 code, file by file

| File | Lines | Created by | Antigravity | Claude | Copilot | Initial import (user) | Other user commits |
|---|---|---|---|---|---|---|---|
| `heartweb/body.py` | 470 | Antigravity | 91% | 9% | – | – | – |
| `heartweb/heart.py` | 253 | Antigravity | 98% | 2% | – | – | – |
| `heartweb/heart_modes.py` | 959 | Antigravity | 100% | – | – | – | – |
| `heartweb/run_heart.py` | 276 | Antigravity | 100% | – | – | – | – |
| `heartweb/shelm/__init__.py` | 1 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/actuator.py` | 132 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/agent_gate.py` | 65 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/allocate.py` | 93 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/anatomy.py` | 78 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/closed_loop.py` | 210 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/closed_loop2.py` | 237 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/closed_loop3.py` | 372 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/criteria_v3.py` | 94 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/data.py` | 182 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/dev4.py` | 59 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/dev4_ens.py` | 31 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/evaluate.py` | 88 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/features.py` | 118 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/fig_extra.py` | 103 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/fig_generations.py` | 155 | Antigravity | 95% | 5% | – | – | – |
| `heartweb/shelm/fill_numbers.py` | 90 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/generations.py` | 84 | Claude | – | 95% | 5% | – | – |
| `heartweb/shelm/heart2.py` | 35 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/hlma_stats.py` | 55 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/lymph.py` | 104 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/make_figs.py` | 150 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/make_ratings.py` | 57 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/model.py` | 111 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/mpc_baseline.py` | 143 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/online.py` | 61 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/priming.py` | 89 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/run.py` | 201 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/run_mpc.py` | 33 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/run_v2.py` | 139 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/run_v3.py` | 162 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/run_v4.py` | 96 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/score_fresh.py` | 34 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/severity.py` | 196 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/table_vi_holm.py` | 125 | Claude | – | 100% | – | – | – |
| `heartweb/shelm/train.py` | 142 | Claude | – | 100% | – | – | – |
| `heartweb/test_body.py` | 75 | Antigravity | 100% | – | – | – | – |
| `heartweb/test_closed_loop3.py` | 127 | Claude | – | 100% | – | – | – |
| `heartweb/test_heart.py` | 87 | Antigravity | 100% | – | – | – | – |
| `heartweb/test_heart_modes.py` | 213 | Antigravity | 100% | – | – | – | – |
| `heartweb/test_web.py` | 83 | Antigravity | 100% | – | – | – | – |
| `heartweb/web.py` | 660 | Antigravity | 94% | 6% | – | – | – |
| `heartweb/web_costim_eval.py` | 182 | Claude | – | 100% | – | – | – |

## Note on the Newton–Raphson load-flow code

The load-flow files in this repository (`loadflow_nr.py`, `ac_loadflow_v2.py`, `ac_loadflow_5bus_original.py`) were committed by Google Antigravity. The CRediT statements credit N. Janarthanan with the Newton–Raphson load-flow code. The header of `ac_loadflow_5bus_original.py` says it corrects an earlier 30-bus script, which is not in this repository.

## Regenerating the counts

From the repository root: `python3 tools/ai_attribution.py counts.json` writes the per-file line counts for the current commit.
