"""Build main_q1.tex (Q1-journal version) from the approved main.tex. Numbers come from results/q1_*.csv."""
s = open("main.tex").read()


def sub(old, new):
    global s
    assert old in s, old[:60]
    s = s.replace(old, new, 1)


# A. Abstract: reframed, shorter analogy, new evidence
a0, a1 = s.index("\\begin{abstract}") + len("\\begin{abstract}\n"), s.index("\\end{abstract}")
s = s[:a0] + r"""Relieving transmission congestion by generator re-dispatch is useful only if the new dispatch is feasible under full alternating-current (AC) physics and can be computed quickly. A recent multi-agent particle swarm (PSO) approach (Varghese et al., 2025) reports a low re-dispatch cost, but its objective leaves out the slack generator and checks line flows at the sending end only. This paper presents \textbf{Immune-KS}, an audited and fully verified implementation of sensitivity-based re-dispatch: exact AC Newton-Raphson Jacobian sensitivities feed a linear and a trust-region quadratic program, every candidate is checked by a full AC power flow, a swarm and minimal load shedding are used only when the fast path fails, line margins follow measured stress, and a Kalman-forecast executor acts before the next load change. The stage names follow an immune-system analogy. On IEEE 30-, 57-, 118- and 300-bus systems Immune-KS is feasible in every run and within 0.17\% of an AC-OPF with the same fixed voltages. On the 30-, 57- and 118-bus systems a tuned classical sequential LP (SLP) reaches the same cost or up to 0.023\% less, but needs 302--11,774 AC power flows where Immune-KS needs 5--13; in the hardest 57-bus case (1.05$\times$ load) SLP is 0.57\% cheaper than Immune-KS. In an N-1 sweep from the cured dispatch over all 307 branch outages of these systems, 100 cause a violation; Immune-KS restores 42 of them without load shedding and 40 more with shedding, and SLP, which cannot shed load, restores 43. On real hourly demand data (England and Wales) over 30 fresh-seed scenarios, the anticipatory executor halves forward overload against reactive re-dispatch ($p < 10^{-8}$). Forecasting, not the optimiser, is the main source of this gain: an SLP given the same forecast and a uniform 5\% margin reaches a slightly lower mean overload (5.66 against 6.10~MW); the paired difference is not significant after Holm correction ($p = 0.055$), and Immune-KS is \$3/hr cheaper with a step about 7 times shorter. On the 118-bus system the dynamic gain is not significant. All new results use fresh seeds and are reproducible from the public code.
""" + s[a1:]

# B. Introduction: shorten the immune paragraph
i0 = s.index("The human immune system handles a similar trade-off")
i1 = s.index("\n\n", i0)
s = s[:i0] + r"""The stage names used below borrow from the immune system: a fast first response, a slower search held in reserve, a check that rejects harmful candidates, and memory of past cures. The analogy is a naming aid. The technical content is sensitivity-based re-dispatch with a full AC check, and we compare it with the classical sequential LP as well as with PSO.""" + s[i1:]

# C. Contributions: reframe
sub(r"\item \textbf{A deterministic re-dispatch core with a stochastic fallback.}",
    r"\item \textbf{An audited, verified re-dispatch implementation.} The method family is established; the contribution is a carefully verified implementation.")
sub(r"\item \textbf{Damage-based healing margins.} Each line",
    r"\item \textbf{Stress-weighted margins.} Building on risk-based and uniform security margins \cite{xiao2009risk,capitanescu2011scopf}, each line")
sub(r"\item \textbf{Acting before overloads arrive.} A per-bus Kalman forecast",
    r"\item \textbf{Forecast-driven dispatch.} Following the receding-horizon idea of model predictive control and multi-period OPF \cite{rawlings2009mpc,kourounis2018mpopf}, a per-bus Kalman forecast")
sub(r"paired Wilcoxon tests with Holm correction, and scripts that reproduce every number.",
    r"paired Wilcoxon tests with Holm correction, and scripts that reproduce every number. We add a sequential-LP baseline, forecast-equipped, SCOPF-style and MPC-style SLP baselines, an N-1 sweep over every branch, real hourly load data, a 118-bus closed loop, a parameter sensitivity grid, three congestion severities, wind uncertainty, a 1354-bus scaling test, and fresh seeds (100--129) for all of them.")

sub(r"\item \textbf{A four-system, multi-seed evaluation.}", r"\item \textbf{A component study.} The ablation shows which parts help (forecasting, the QP, the swarm fallback for hard cases) and which do not (memory recall changes speed only; calm-period holding raises overload)." + "\n    " + r"\item \textbf{A four-system, multi-seed evaluation.}")
# D. Related work: soften novelty
sub(r"Little work sizes the safety margin of each line from how stressed it actually was, so healthy lines pay for protection they do not need.",
    r"Risk-based security assessment \cite{xiao2009risk} and chance-constrained OPF \cite{bienstock2014ccopf} already size margins from the probability and impact of violations. Our stress-weighted margin is a simple, deterministic member of this family rather than a new idea.")
sub(r"These studies stop at the forecast, however. How a forecast and its uncertainty should change a congestion dispatch, and when the operator should simply hold, is not addressed.",
    r"Using forecasts inside dispatch is itself established: model predictive control \cite{rawlings2009mpc} and multi-period OPF \cite{kourounis2018mpopf} optimise over a forecast horizon. We use a one-step forecast envelope because it keeps each decision at a single-period cost, and we compare it with an MPC-style four-step baseline in Section~\ref{sec:q1extra}.")
sub(r"\emph{Margins are uniform.} Damage-based healing", r"\emph{Margins are usually uniform or contingency-list based.} Stress-weighted healing")
sub(r"\emph{Forecasts are not used in dispatch.} The anticipatory executor", r"\emph{Forecast-driven dispatch needs a fast core.} The anticipatory executor")

# F. Method intro: analogy as naming aid
sub(r"and Table~\ref{tab:biology_map} maps every biological mechanism to its mathematical component.",
    r"and Table~\ref{tab:biology_map} maps each stage name to its mathematical component. The analogy only names the stages.")

# G. New results subsection
sub(r"\subsection{Supplementary Single-Seed Stress Tests}", open("q1_section.tex").read() + "\n\\subsection{Supplementary Single-Seed Stress Tests}")

# H. Limitations
sub("The study has the following limitations:\n\\begin{enumerate}\n",
    "The study has the following limitations:\n\\begin{enumerate}\n" + open("q1_limits.tex").read())

# K. Elsevier-style declarations
sub(r"\section*{Declaration of Generative AI Use}", r"""\section*{Data and Code Availability}
All code, case data and result files are public at \url{https://github.com/siddu1004/janardhan_sir_research} (branch \texttt{paper-1}); the commit hash is given in Appendix~\ref{app:repro}. The real load series is the England and Wales half-hourly demand of Taylor~\cite{taylor2003demand}, distributed with the \texttt{pmdarima} package. All other load trajectories and the wind series are synthetic.

\section*{Declaration of Generative AI and AI-Assisted Technologies in the Writing Process}""")

# J. Reproducibility commands
sub("python case2_ieee57.py 10\n", "python case2_ieee57.py 10\npython q1_extras.py e1   # also e1b e3 e6 e8 e9\npython q1_dynamic.py e25 2   # also e4 e7 e10\n")
sub(r"roughly 20 times faster than the forecast PSO, with", r"roughly 20 times faster than the forecast PSO and about 7 times faster than a forecast-equipped SLP (Section~\\ref{sec:q1extra}), with")
sub(r"but at about 20 times the step time.", r"but at about 20 times the step time; a forecast-equipped SLP with a uniform margin also reaches similar overload (not significant after Holm correction) at about 7 times the step time. A tuned sequential LP matches the static cost, and is 0.57\% cheaper in the hardest 57-bus case, but needs tens to thousands of times more power flows.")
sub("\\texttt{ablation.py fig6} & 4~s \\\\\n", "\\texttt{ablation.py fig6} & 4~s \\\\\n" + open("q1_runtimes.tex").read())
sub(r"\texttt{fig6} was run on the cited commit.}", r"\texttt{fig6} was run on the cited commit. $^{c}$Re-run with the final code, exit code 0; wall-clock times from runs that shared the 4-core container, so they are upper bounds. $^{d}$Not re-run after the final SLP change (it does not use SLP); its first run finished within 90~s. $^{e}$Stopped after about 90 minutes on the 2848-bus case; only the 1354-bus result is reported.}")
sub(r"(including \texttt{baseline\_acopf.py} and \texttt{ablation.py})", r"(including \texttt{baseline\_acopf.py}, \texttt{ablation.py}, \texttt{q1\_extras.py} and \texttt{q1\_dynamic.py})")
open("main_q1.tex", "w").write(s)
print("ok")

# Reconcile with the companion paper (ramp-limited closed loop), inserted after the cost-of-foresight paragraph.
_rec = r"""

\emph{Relation to the companion paper.} The companion study~\cite{siddardh2026hlm} runs the same Kalman executor in a different loop: 15-min steps over a week, redispatch limited by generator ramp rates (0.5\%/min), a 1\% rating margin, a do-no-harm acceptance rule, and overload counted as energy over the week. Under those conditions the executor with the upward envelope used here had \emph{more} overload than reactive Immune-KS on the 30- and 57-bus systems, and with a point forecast it tied reactive Immune-KS. The 80\% reduction above therefore holds for the conditions of this test (a 15-step trajectory with a scripted ramp and spike, and units that reach any set-point within a step); it should not be read as a gain that survives generator ramp limits, where acting early on a good forecast matters more than the envelope."""
_k = r"and the band multiplier $\sigma$."
assert open("main_q1.tex").read().count(_k) == 1, "anchor"
_t = open("main_q1.tex").read().replace(_k, _k + _rec)
open("main_q1.tex", "w").write(_t)

# Point reproducibility at a fixed tag of this version (the old commit predates the Q1 scripts).
_t = open("main_q1.tex").read()
_t = _t.replace(r"commit \texttt{4493610797e30c6974aedad9e9fe0fa1312486a9}", r"commit \texttt{fae01ea61851e6e9c9195a522d8bf410fa20aef1}")
_t = _t.replace(r"(branch \texttt{paper-1}); the commit hash is given in Appendix~\ref{app:repro}.", r"(branch \texttt{paper-1}, commit \texttt{fae01ea61851e6e9c9195a522d8bf410fa20aef1}, which fixes the exact code and results of this version).")
open("main_q1.tex", "w").write(_t)

# Q1 v5: reviewer round 3 fixes
_t = open("main_q1.tex").read()
_t = _t.replace("Section~\\\\ref{sec:q1extra}", "Section~\\ref{sec:q1extra}")
_t = _t.replace(r"Nine of the eleven reproduction commands in Appendix~\ref{app:repro} were re-run on a fresh copy of the code and all finished with exit code 0; the dynamic ablation and the 118/300-bus run were not re-run in that check (Table~\ref{tab:runtimes}).",
    r"Table~\ref{tab:runtimes} lists all 21 commands behind the 13 command lines of Appendix~\ref{app:repro}. Seventeen were re-run on the final code and finished with exit code 0; the dynamic ablation and the 118/300-bus run were not re-run, \texttt{e9} was last run before the final SLP change (which it does not use), and \texttt{e6} was stopped on the 2848-bus case.")
_t = _t.replace(r"Immune-KS restores 42 of them without load shedding and 40 more with shedding, and SLP, which cannot shed load, restores 43.",
    r"SLP, which cannot shed load, restores 43 and Immune-KS 42 without shedding, but with its load-shedding stage Immune-KS restores 82.")
open("main_q1.tex", "w").write(_t)
