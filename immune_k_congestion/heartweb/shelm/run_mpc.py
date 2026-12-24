"""Run the MPC baseline and timed comparison policies (PROTOCOL_MPC_BASELINE.md).

python -m heartweb.shelm.run_mpc case118 --seeds 410,411 --policies mpc,full --procs 4 --out tag
Results are cached under results/run3_cache/timed_* and written to results/closed_loop_run3_<case>_mpc<tag>.csv.
Run with OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. from immune_k_congestion.
"""
import argparse, os, time
from multiprocessing import Pool
os.environ.setdefault("CL3_CACHE_PREFIX", "timed_")
import pandas as pd
from . import closed_loop3 as cl

NAMES = {"mpc": "Multi-period MPC (ramp-coupled, Heart forecast)", "full": "SHELM early dispatch + memory",
         "heart": "Heart early dispatch", "kalman": "Kalman point early dispatch (no learner, no alarm)",
         "reactive": "Reactive Immune-KS (1% margin)"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("--seeds", required=True)
    ap.add_argument("--policies", default="mpc,full"); ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    seeds = []
    for part in a.seeds.split(","):
        lo, _, hi = part.partition("-"); seeds += list(range(int(lo), int(hi or lo) + 1))
    jobs = [(a.case, s, NAMES[p], 0.075) for s in seeds for p in a.policies.split(",")]
    # longest first (MPC), so the pool stays busy
    jobs.sort(key=lambda j: j[2] != NAMES["mpc"])
    t0 = time.time()
    with Pool(a.procs) as pool:
        rows = pool.map(cl.run_cached, jobs, chunksize=1)
    pd.DataFrame(rows).to_csv(os.path.join(cl.RES, f"closed_loop_run3_{a.case}_mpc{a.out}.csv"), index=False)
    print("done", len(rows), "jobs", round(time.time() - t0), "s")
