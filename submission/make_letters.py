import os, subprocess
OUT = os.path.dirname(os.path.abspath(__file__)) + "/letters"
SIG = r"""\signature{Sai Siddardh V.~S. and N.~Janarthanan\\Corresponding author: N.~Janarthanan, Assistant Professor (Sr.~Gr.)\\Department of Electrical and Electronics Engineering\\Amrita School of Engineering, Coimbatore, Amrita Vishwa Vidyapeetham, India\\E-mail: n\_janarthanan@cb.amrita.edu}"""
J = {
 "EPSR":   ("Electric Power Systems Research", "It addresses real-time congestion management, which is central to the journal's scope of power system operation and control."),
 "IJEPES": (r"International Journal of Electrical Power \& Energy Systems", "It addresses real-time congestion management, which falls within the journal's scope of power system operation, control and optimisation."),
 "SEGAN":  ("Sustainable Energy, Grids and Networks", "It contributes an applied optimisation method with load forecasting for keeping transmission grids within their thermal limits, which falls within the journal's scope of applied optimisation and operation of electrical systems. The particle swarm appears only as the published baseline we correct and as a last-resort fallback; the paper is not a test of metaheuristics."),
 "ENERGYREP": ("Energy Reports", "It addresses real-time congestion management of transmission grids, which falls within the journal's scope of energy systems operation."),
 "EPRIME": (r"e-Prime -- Advances in Electrical Engineering, Electronics and Energy", "It addresses real-time congestion management of transmission grids, which falls within the journal's scope of electrical power engineering."),
 "TPWRS":  ("IEEE Transactions on Power Systems", "It addresses real-time congestion management and redispatch, which falls within the journal's scope of power system operation."),
}
P1_T = "Immune-KS: A Damage-Aware, Forecast-Driven, Immune-Inspired Framework for Real-Time Power-Grid Congestion Management"
P1 = r"""\textbf{What is new relative to the base paper.} Varghese et al.\ (2025) report congestion relief by a multi-agent PSO. Under full AC physics, their dispatches cost \$818.36/hr rather than \$639.87/hr, and 13 of 30 violate a limit, because the slack generator is not billed and only sending-end flows are checked. Our method comes within 0.17\% of an AC-OPF with the same fixed voltages in 5--13 power flows. A PSO with corrected physics needs 1301 flows.

\textbf{What we do and do not claim.} We present an audited and verified implementation of sensitivity-based re-dispatch, not a new method family. A tuned classical sequential LP reaches the same static cost or slightly less (up to 0.023\% at nominal load), and is 0.57\% cheaper in the hardest 57-bus case; our implementation needs tens to thousands of times fewer power flows. In closed-loop tests on real hourly demand data, forecasting, not the optimiser, gives most of the gain, and that gain was measured with generators that are not ramp-limited: a forecast-equipped SLP with a uniform margin reaches a slightly lower mean overload, and the difference is not significant after Holm correction. Immune-KS's dynamic advantage is a step about 7 times shorter. The paper adds an N-1 sweep over 307 branch outages from the cured dispatch (Immune-KS restores 82 of the 100 violating outages, 40 of them with minimal load shedding, against 43 for the SLP), real-load and wind scenarios, a sensitivity grid, three severity levels, and fresh seeds for every new test.

\textbf{Relation to our companion work.} A companion manuscript studies early dispatch with this solver under generator ramp limits. It reports different quantities (overload energy per week under ramp-limited redispatch, and solver presentations per day) and reuses none of the tables or figures in this paper."""
P2_T = "Early Dispatch under Generator Ramp Limits for Immune-KS Congestion Management, with an Optional Learned Congestion Alarm"
P2 = r"""\textbf{What is new.} Under generator ramp limits, a corrective redispatch that starts when an overload appears arrives late. We propose early dispatch: on a warning, the Immune-KS solver is run for forecast operating points 15--60~min ahead and generators start moving now, within their ramp limits, under a do-no-harm acceptance rule. In one closed loop on the IEEE 30-, 57- and 118-bus systems (30 seeds each, Holm-corrected paired tests), early dispatch lowers weekly overload energy against reactive Immune-KS by 3\%, 8\% and 30\%, and against a particle-swarm baseline by 5\%, 7\% and 73\%.

\textbf{What we do and do not claim.} The data are synthetic except for recorded England \& Wales demand in one set of tests, and we say so throughout. The gain comes from dispatching early on a good AC forecast, not from the learned alarm: HLM predicts more congestion onsets than the forecast but adds no measurable relief in the loop. Against a ramp-coupled multi-period MPC, early dispatch leaves less overload on the 30-bus system, the MPC leaves less overload on the 57-bus system (28 of 30 seeds), and the two are the same on the 118-bus system; the MPC's redispatch costs about three times as much on the 30- and 57-bus systems; we found and fixed a defect in our MPC after its first test run and report both runs. HLM-A, a gate learned from the solver's own decisions, was designed after the main runs; its 118-bus gain disappears on recorded demand. Pre-declared criteria that were not met are reported as such.

\textbf{Relation to our companion work.} A companion manuscript (Immune-KS) presents and audits the solver used here. This paper reports different quantities (overload energy per week under ramp-limited redispatch, and solver presentations per day) and reuses none of its tables or figures."""
COMMON = r"""\textbf{Data, code and AI use.} All code, protocols and result files are public at \url{https://github.com/siddu1004/janardhan_sir_research}, with the exact commit cited in the manuscript. Generative AI was used extensively for code and manuscript drafting; the extent, by tool, is declared in the manuscript and attributed line by line in the repository. We would welcome the editor's guidance if this extent raises any concern under the journal's policy. The manuscript is not under consideration elsewhere."""
for key, (jname, fit) in J.items():
    for tag, title, body in (("Paper1_Immune-KS", P1_T, P1), ("Paper2_HLM_Early_Dispatch", P2_T, P2)):
        tex = rf"""\documentclass[11pt]{{letter}}
\usepackage[margin=1in]{{geometry}}
\usepackage{{url}}
{SIG}
\begin{{document}}
\begin{{letter}}{{The Editor-in-Chief\\{jname}}}
\opening{{Dear Editor,}}

We submit ``{title}'' for consideration as a research article in \emph{{{jname}}}. {fit}

{body}

{COMMON}

\closing{{Sincerely,}}
\end{{letter}}
\end{{document}}
"""
        name = f"{tag}_Cover_Letter_{key}"
        open(f"{OUT}/{name}.tex", "w").write(tex)
        subprocess.run(["pdflatex", "-interaction=nonstopmode", name + ".tex"], cwd=OUT, stdout=subprocess.DEVNULL)
        print(name, os.path.exists(f"{OUT}/{name}.pdf"))
