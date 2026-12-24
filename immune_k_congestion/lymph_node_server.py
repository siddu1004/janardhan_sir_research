"""
Lymph-Node Server — Persistent SQLite Immune Memory DB, Antigen DNA, & Cytokine Bus
===================================================================================
Provides a proper ACID-backed SQLite database (`immune_memory.db`) storing:
  1. `antigen_memories` : topology, outage mask, limit mode, cost signature,
                          L2-normalized load profile (`pd_norm`), verified `pg_ctrl`,
                          warm-start complex voltage (`v_init`), cost, Vmin, losses,
                          usage counter, and cumulative compute savings.
  2. `immune_runs`      : audit trail of every Immune-K dispatch run across grids.
Plus an in-memory `CytokineBus` pub/sub event backbone and Cosine >= 0.995
recall gate that prevents memory poisoning on non-uniform localized load spikes.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
import sqlite3
import time
import numpy as np
from typing import Any, Callable, Dict, List, Optional, Tuple


DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "immune_memory.db")


@dataclass
class AntigenDNA:
    scenario_id: str
    outage_branches: Tuple[int, ...]
    limit_mode: str
    infected_branches: Tuple[int, ...]
    danger_branches: Tuple[int, ...]
    pd_norm: np.ndarray
    total_pd_mw: float
    total_over_mw: float
    max_flow_ratio: float
    min_v_pu: float
    severity: str
    cost_signature: str = "quad"
    n_bus: int = 30
    n_gen: int = 6
    line_limit: float = 30.0

    def discrete_key(self) -> tuple:
        return (self.n_bus, self.n_gen, round(float(self.line_limit), 3), self.outage_branches, self.limit_mode, self.cost_signature)


@dataclass
class CytokineEvent:
    ts_ms: float
    topic: str
    sender: str
    payload: Dict[str, Any] = field(default_factory=dict)


class CytokineBus:
    """In-memory publish/subscribe cytokine signalling bus."""

    def __init__(self):
        self._t0 = time.perf_counter()
        self.events: List[CytokineEvent] = []
        self._subs: Dict[str, List[Callable[[CytokineEvent], None]]] = {}

    def subscribe(self, topic: str, handler: Callable[[CytokineEvent], None]) -> None:
        self._subs.setdefault(topic, []).append(handler)

    def publish(self, topic: str, sender: str, payload: Optional[Dict[str, Any]] = None) -> CytokineEvent:
        ev = CytokineEvent(
            ts_ms=round((time.perf_counter() - self._t0) * 1000.0, 3),
            topic=topic,
            sender=sender,
            payload=dict(payload or {}),
        )
        self.events.append(ev)
        for fn in self._subs.get(topic, []):
            fn(ev)
        return ev

    def recent(self, limit: int = 12) -> List[dict]:
        return [{"ts_ms": e.ts_ms, "topic": e.topic, "sender": e.sender, "payload": e.payload} for e in self.events[-limit:]]


@dataclass
class MemoryCell:
    db_id: Optional[int]
    antigen_key: tuple
    infected_branches: Tuple[int, ...]
    pd_norm: np.ndarray
    total_pd_mw: float
    pg_ctrl: np.ndarray
    cost: float
    v_init: Optional[np.ndarray]
    uses: int = 0


class SQLiteMemoryVault:
    """Persistent SQLite-backed immunological memory vault with Cosine >= 0.995 gating."""

    def __init__(
        self,
        db_path: Optional[str] = DEFAULT_DB_PATH,
        cosine_threshold: float = 0.995,
        load_rel_tol: float = 0.20,
        load_existing: bool = True,
    ):
        self.db_path = db_path
        self.cosine_threshold = cosine_threshold
        self.load_rel_tol = load_rel_tol
        self.cells: List[MemoryCell] = []
        self.hits = 0
        self.misses = 0
        self.hit_cosines: List[float] = []
        self._conn: Optional[sqlite3.Connection] = None

        if self.db_path:
            if self.db_path != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._init_schema()
            if load_existing:
                self._load_all_into_cache()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS antigen_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                last_used_at TEXT NOT NULL,
                scenario_id TEXT NOT NULL,
                n_bus INTEGER NOT NULL,
                n_gen INTEGER NOT NULL,
                line_limit REAL NOT NULL,
                outage_branches_json TEXT NOT NULL,
                limit_mode TEXT NOT NULL,
                cost_signature TEXT NOT NULL,
                infected_branches_json TEXT NOT NULL,
                danger_branches_json TEXT NOT NULL,
                pd_norm_json TEXT NOT NULL,
                total_pd_mw REAL NOT NULL,
                pg_ctrl_json TEXT NOT NULL,
                cost REAL NOT NULL,
                vmin_pu REAL NOT NULL,
                losses_mw REAL NOT NULL,
                v_init_real_json TEXT,
                v_init_imag_json TEXT,
                use_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_antigen_grid
                ON antigen_memories(n_bus, n_gen, limit_mode, cost_signature);

            CREATE TABLE IF NOT EXISTS immune_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                scenario_id TEXT NOT NULL,
                algorithm TEXT NOT NULL,
                n_bus INTEGER NOT NULL,
                feasible INTEGER NOT NULL,
                cost REAL NOT NULL,
                over_val REAL NOT NULL,
                shed_mw REAL NOT NULL,
                vmin_pu REAL NOT NULL,
                nr_evals INTEGER NOT NULL,
                time_ms REAL NOT NULL,
                memory_hit INTEGER NOT NULL,
                memory_cos REAL NOT NULL,
                severity TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS markov_transitions (
                from_state TEXT NOT NULL,
                to_state TEXT NOT NULL,
                count REAL NOT NULL DEFAULT 0.0,
                PRIMARY KEY (from_state, to_state)
            );

            CREATE TABLE IF NOT EXISTS consciousness_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                step_idx INTEGER NOT NULL,
                scenario_id TEXT NOT NULL,
                perceived_regime TEXT NOT NULL,
                predicted_regime TEXT NOT NULL,
                escalation_risk REAL NOT NULL,
                kalman_pred_mw REAL NOT NULL,
                intent TEXT NOT NULL,
                autonomous_action TEXT NOT NULL,
                purpose_alignment REAL NOT NULL,
                rationale TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS learned_policy_models (
                model_key TEXT PRIMARY KEY,
                updated_at TEXT NOT NULL,
                n_bus INTEGER NOT NULL,
                n_ctrl INTEGER NOT NULL,
                feat_dim INTEGER NOT NULL,
                samples INTEGER NOT NULL,
                weights_json TEXT NOT NULL,
                cov_inv_json TEXT NOT NULL,
                ema_mae_mw REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bandit_arms (
                n_bus INTEGER NOT NULL,
                arm_id INTEGER NOT NULL,
                arm_name TEXT NOT NULL,
                pulls INTEGER NOT NULL DEFAULT 0,
                total_reward REAL NOT NULL DEFAULT 0.0,
                a_mat_json TEXT NOT NULL,
                b_vec_json TEXT NOT NULL,
                PRIMARY KEY (n_bus, arm_id)
            );

            CREATE TABLE IF NOT EXISTS learning_episodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                scenario_id TEXT NOT NULL,
                n_bus INTEGER NOT NULL,
                arm_id INTEGER NOT NULL,
                arm_name TEXT NOT NULL,
                policy_mae_mw REAL NOT NULL,
                reward REAL NOT NULL,
                cost REAL NOT NULL,
                nr_evals INTEGER NOT NULL,
                feasible INTEGER NOT NULL
            );
            """
        )
        self._conn.commit()

    def _load_all_into_cache(self) -> None:
        self.cells.clear()
        cur = self._conn.execute(
            """
            SELECT id, n_bus, n_gen, line_limit, outage_branches_json, limit_mode, cost_signature,
                   infected_branches_json, pd_norm_json, total_pd_mw, pg_ctrl_json, cost,
                   v_init_real_json, v_init_imag_json, use_count
            FROM antigen_memories
            ORDER BY id ASC
            """
        )
        for row in cur.fetchall():
            (
                db_id, n_bus, n_gen, line_limit, out_j, lmode, csig,
                inf_j, pd_j, total_pd, pg_j, cost, vr_j, vi_j, uses
            ) = row
            outages = tuple(int(x) for x in json.loads(out_j))
            infected = tuple(int(x) for x in json.loads(inf_j))
            key = (int(n_bus), int(n_gen), round(float(line_limit), 3), outages, str(lmode), str(csig))
            v_init = None
            if vr_j and vi_j:
                v_init = np.array(json.loads(vr_j), dtype=float) + 1j * np.array(json.loads(vi_j), dtype=float)
            self.cells.append(MemoryCell(
                db_id=int(db_id),
                antigen_key=key,
                infected_branches=infected,
                pd_norm=np.array(json.loads(pd_j), dtype=float),
                total_pd_mw=float(total_pd),
                pg_ctrl=np.array(json.loads(pg_j), dtype=float),
                cost=float(cost),
                v_init=v_init,
                uses=int(uses),
            ))

    @staticmethod
    def normalize_pd(pd: np.ndarray) -> np.ndarray:
        arr = np.asarray(pd, dtype=float)
        nrm = float(np.linalg.norm(arr))
        return arr / nrm if nrm > 1e-12 else arr.copy()

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        na = float(np.linalg.norm(a))
        nb = float(np.linalg.norm(b))
        if na < 1e-12 or nb < 1e-12 or len(a) != len(b):
            return 0.0
        return float(np.dot(a, b) / (na * nb))

    def store(
        self,
        dna: AntigenDNA,
        pg_ctrl: np.ndarray,
        cost: float,
        vmin_pu: float = 1.0,
        losses_mw: float = 0.0,
        v_init: Optional[np.ndarray] = None,
    ) -> int:
        key = dna.discrete_key()
        now = datetime.now(timezone.utc).isoformat()
        vr_json = json.dumps(np.real(v_init).tolist()) if v_init is not None else None
        vi_json = json.dumps(np.imag(v_init).tolist()) if v_init is not None else None

        # Update existing near-identical entry instead of duplicating rows
        for cell in self.cells:
            if cell.antigen_key == key and cell.infected_branches == dna.infected_branches:
                cos = self.cosine_similarity(cell.pd_norm, dna.pd_norm)
                rel = abs(cell.total_pd_mw - dna.total_pd_mw) / max(dna.total_pd_mw, 1e-6)
                if cos >= 0.999 and rel <= 0.03:
                    if cost <= cell.cost:
                        cell.pg_ctrl = pg_ctrl.copy()
                        cell.cost = float(cost)
                        cell.v_init = v_init.copy() if v_init is not None else cell.v_init
                        if self._conn and cell.db_id is not None:
                            self._conn.execute(
                                """
                                UPDATE antigen_memories
                                SET pg_ctrl_json=?, cost=?, vmin_pu=?, losses_mw=?,
                                    v_init_real_json=?, v_init_imag_json=?, last_used_at=?
                                WHERE id=?
                                """,
                                (json.dumps(pg_ctrl.tolist()), float(cost), float(vmin_pu), float(losses_mw),
                                 vr_json, vi_json, now, cell.db_id),
                            )
                            self._conn.commit()
                    return int(cell.db_id or 0)

        db_id = None
        if self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO antigen_memories (
                    created_at, last_used_at, scenario_id, n_bus, n_gen, line_limit,
                    outage_branches_json, limit_mode, cost_signature,
                    infected_branches_json, danger_branches_json, pd_norm_json, total_pd_mw,
                    pg_ctrl_json, cost, vmin_pu, losses_mw, v_init_real_json, v_init_imag_json, use_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    now, now, dna.scenario_id, int(dna.n_bus), int(dna.n_gen), round(float(dna.line_limit), 3),
                    json.dumps(list(dna.outage_branches)), dna.limit_mode, dna.cost_signature,
                    json.dumps(list(dna.infected_branches)), json.dumps(list(dna.danger_branches)),
                    json.dumps(dna.pd_norm.tolist()), float(dna.total_pd_mw),
                    json.dumps(pg_ctrl.tolist()), float(cost), float(vmin_pu), float(losses_mw),
                    vr_json, vi_json,
                ),
            )
            self._conn.commit()
            db_id = int(cur.lastrowid)

        self.cells.append(MemoryCell(
            db_id=db_id,
            antigen_key=key,
            infected_branches=dna.infected_branches,
            pd_norm=dna.pd_norm.copy(),
            total_pd_mw=float(dna.total_pd_mw),
            pg_ctrl=pg_ctrl.copy(),
            cost=float(cost),
            v_init=v_init.copy() if v_init is not None else None,
        ))
        return int(db_id or len(self.cells))

    def recall(self, dna: AntigenDNA) -> Tuple[Optional[MemoryCell], float, str]:
        """Return `(best_cell, cosine, reason)` iff topology + cosine >= threshold hold."""
        key = dna.discrete_key()
        best_cell: Optional[MemoryCell] = None
        best_score = -1.0
        best_cos = 0.0

        for cell in self.cells:
            if cell.antigen_key != key:
                continue
            cos = self.cosine_similarity(cell.pd_norm, dna.pd_norm)
            rel = abs(cell.total_pd_mw - dna.total_pd_mw) / max(dna.total_pd_mw, 1e-6)
            if cos < self.cosine_threshold:
                best_cos = max(best_cos, cos)
                continue
            if rel > self.load_rel_tol:
                best_cos = max(best_cos, cos)
                continue
            branch_bonus = 1.0 if cell.infected_branches == dna.infected_branches else 0.25
            score = cos + branch_bonus - 0.5 * rel
            if score > best_score:
                best_score = score
                best_cos = cos
                best_cell = cell

        if best_cell is not None:
            best_cell.uses += 1
            self.hits += 1
            self.hit_cosines.append(float(best_cos))
            if self._conn and best_cell.db_id is not None:
                now = datetime.now(timezone.utc).isoformat()
                self._conn.execute(
                    "UPDATE antigen_memories SET use_count=use_count+1, last_used_at=? WHERE id=?",
                    (now, best_cell.db_id),
                )
                self._conn.commit()
            return best_cell, best_cos, f"RECALL_HIT (db_id={best_cell.db_id}, cos={best_cos:.5f}, stored=${best_cell.cost:.2f})"

        self.misses += 1
        return None, best_cos, f"RECALL_MISS (max_cos={best_cos:.5f} < {self.cosine_threshold} or topology/load shift)"

    def log_run(
        self,
        scenario_id: str,
        algorithm: str,
        n_bus: int,
        feasible: bool,
        cost: float,
        over_val: float,
        shed_mw: float,
        vmin_pu: float,
        nr_evals: int,
        time_ms: float,
        memory_hit: bool,
        memory_cos: float,
        severity: str,
    ) -> None:
        if not self._conn:
            return
        now = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT INTO immune_runs (
                ts, scenario_id, algorithm, n_bus, feasible, cost, over_val, shed_mw,
                vmin_pu, nr_evals, time_ms, memory_hit, memory_cos, severity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now, scenario_id, algorithm, int(n_bus), int(feasible), float(cost), float(over_val),
             float(shed_mw), float(vmin_pu), int(nr_evals), float(time_ms), int(memory_hit),
             float(memory_cos), severity),
        )
        self._conn.commit()

    def load_markov_counts(self, states: Tuple[str, ...]) -> np.ndarray:
        n = len(states)
        mat = np.zeros((n, n), dtype=float)
        if not self._conn:
            return mat
        idx = {s: i for i, s in enumerate(states)}
        for f_s, t_s, cnt in self._conn.execute("SELECT from_state, to_state, count FROM markov_transitions").fetchall():
            if f_s in idx and t_s in idx:
                mat[idx[f_s], idx[t_s]] = float(cnt)
        return mat

    def record_markov_transition(self, from_state: str, to_state: str, weight: float = 1.0) -> None:
        if not self._conn:
            return
        self._conn.execute(
            """
            INSERT INTO markov_transitions (from_state, to_state, count) VALUES (?, ?, ?)
            ON CONFLICT(from_state, to_state) DO UPDATE SET count = count + excluded.count
            """,
            (from_state, to_state, float(weight)),
        )
        self._conn.commit()

    def log_consciousness(
        self,
        step_idx: int,
        scenario_id: str,
        perceived_regime: str,
        predicted_regime: str,
        escalation_risk: float,
        kalman_pred_mw: float,
        intent: str,
        autonomous_action: str,
        purpose_alignment: float,
        rationale: str,
    ) -> None:
        if not self._conn:
            return
        now = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT INTO consciousness_log (
                ts, step_idx, scenario_id, perceived_regime, predicted_regime,
                escalation_risk, kalman_pred_mw, intent, autonomous_action,
                purpose_alignment, rationale
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now, int(step_idx), scenario_id, perceived_regime, predicted_regime,
             float(escalation_risk), float(kalman_pred_mw), intent, autonomous_action,
             float(purpose_alignment), rationale),
        )
        self._conn.commit()

    def stats(self) -> dict:
        if not self._conn:
            return {"memories": len(self.cells), "hits": self.hits, "misses": self.misses, "runs_logged": 0, "db_path": None}
        m_cnt = self._conn.execute("SELECT COUNT(*), COALESCE(SUM(use_count),0) FROM antigen_memories").fetchone()
        r_cnt = self._conn.execute("SELECT COUNT(*) FROM immune_runs").fetchone()
        c_cnt = self._conn.execute("SELECT COUNT(*) FROM consciousness_log").fetchone()
        l_cnt = self._conn.execute("SELECT COUNT(*), COALESCE(AVG(policy_mae_mw),0) FROM learning_episodes").fetchone()
        pm_cnt = self._conn.execute("SELECT COALESCE(SUM(samples),0) FROM learned_policy_models").fetchone()
        return {
            "db_path": self.db_path,
            "memories": int(m_cnt[0]),
            "total_db_recalls": int(m_cnt[1]),
            "session_hits": self.hits,
            "session_misses": self.misses,
            "runs_logged": int(r_cnt[0]),
            "consciousness_events": int(c_cnt[0]),
            "learning_episodes": int(l_cnt[0]),
            "avg_policy_mae_mw": round(float(l_cnt[1]), 4),
            "rls_trained_samples": int(pm_cnt[0]),
        }

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None


# Backward-compatible alias
MemoryVault = SQLiteMemoryVault


class LymphNodeServer:
    """Shared immune registry: Antigen DNA + Cytokine Bus + Persistent SQLite Vault."""

    def __init__(
        self,
        db_path: Optional[str] = DEFAULT_DB_PATH,
        cosine_threshold: float = 0.995,
        load_existing: bool = True,
    ):
        self.bus = CytokineBus()
        self.vault = SQLiteMemoryVault(db_path=db_path, cosine_threshold=cosine_threshold, load_existing=load_existing)
        self.antigen_log: List[AntigenDNA] = []

    def register_antigen(self, dna: AntigenDNA) -> AntigenDNA:
        self.antigen_log.append(dna)
        self.bus.publish("THREAT_DETECTED", "MacrophageAgent", {
            "scenario_id": dna.scenario_id,
            "severity": dna.severity,
            "infected_branches": list(dna.infected_branches),
            "danger_branches": list(dna.danger_branches),
            "total_over_mw": round(dna.total_over_mw, 3),
        })
        return dna
