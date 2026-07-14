# -*- coding: utf-8 -*-
import os

filepath = r"c:\Users\saisi\OneDrive\Desktop\janardhan_sir_grid_pricing_agent_reserch\gridpulse_dashboard.html"

with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

# Locate the <script> block at the end of the file
script_start_marker = "/* =========================================================================\n   DUAL SIMULATION ENGINE — Config A (Baseline) vs Config C (LLM-Scoped)\n   ========================================================================= */"
script_end_marker = "Chart.defaults.plugins.legend.labels.usePointStyle=true;"

# We will replace everything from script_start_marker down to the end of the script (just before </script>)
new_script = """/* =========================================================================
   DUAL SIMULATION ENGINE — IEEE 30-bus Generator Re-dispatch
   ========================================================================= */

const GENS = [
  {id:'G1', name:'Slack (Bus 1)',  bus:1,  x:120, y:190, pmin:0,   pmax:100, val:25.97, cost:[0.02, 2.0, 50.0], isSlack:true},
  {id:'G2', name:'Gen 1 (Bus 2)',  bus:2,  x:240, y:80,  pmin:20,  pmax:80,  val:60.97, cost:[0.0175, 1.75, 60.0]},
  {id:'G3', name:'Gen 2 (Bus 22)', bus:22, x:120, y:300, pmin:15,  pmax:50,  val:21.59, cost:[0.015, 1.5, 70.0]},
  {id:'G4', name:'Gen 3 (Bus 27)', bus:27, x:240, y:190, pmin:10,  pmax:55,  val:26.91, cost:[0.025, 3.0, 40.0]},
  {id:'G5', name:'Gen 4 (Bus 23)', bus:23, x:240, y:300, pmin:10,  pmax:30,  val:19.20, cost:[0.03, 3.5, 30.0]},
  {id:'G6', name:'Gen 5 (Bus 13)', bus:13, x:380, y:80,  pmin:12,  pmax:40,  val:37.00, cost:[0.02, 3.0, 20.0]},
];

const BUSES = [
  {id:'B11', name:'Bus 11', x:380, y:300, isIntermediate:true},
  {id:'B12', name:'Bus 12', x:520, y:190, isIntermediate:true}
];

const LINES = [
  {id:'L1_2',   a:'G1',  b:'G2',  flow:10.89, cap:25.0},
  {id:'L1_22',  a:'G1',  b:'G3',  flow:15.08, cap:25.0},
  {id:'L2_27',  a:'G2',  b:'G4',  flow:16.07, cap:20.0},
  {id:'L22_23', a:'G3',  b:'G5',  flow:12.56, cap:20.0},
  {id:'L27_13', a:'G4',  b:'G6',  flow:13.79, cap:20.0},
  {id:'L13_12', a:'G6',  b:'B12', flow:37.00, cap:40.0},
  {id:'L12_11', a:'B12', b:'B11', flow:-37.00, cap:30.0, isCritical:true}, // Paper Line 15 (Matpower Line 16)
  {id:'L11_23', a:'B11', b:'G5',  flow:-19.78, cap:25.0},
];

// Helper to look up coordinate positions
function pos(p){
  if(typeof p==='string'){
    const g = GENS.find(x=>x.id===p);
    if(g) return g;
    const b = BUSES.find(x=>x.id===p);
    if(b) return b;
  }
  return p;
}

// Helper to calculate generator quadratic cost
function getGenCost(p, coeffs) {
  return coeffs[0] * p * p + coeffs[1] * p + coeffs[2];
}

// State for Config A (Baseline)
let stA = {
  t: 0,
  gens: GENS.map(g => g.val),
  slack: 25.97,
  flow16: 37.00,
  cost: 862.04,
  atc: -7.00,
  activeEvent: null,
  lastEvent: null,
  M: {events: 0, cleared: 0, failsafe: 0, shed: 0},
  scopeSize: 5,
  resolveSteps: 0,
  totalResolve: 0,
  isOptimizing: false,
  optStep: 0,
  overloadedLine: null,
  active_scope: [0, 1, 2, 3, 4]
};

// State for Config C (PTDF-Scoped)
let stC = {
  t: 0,
  gens: GENS.map(g => g.val),
  slack: 25.97,
  flow16: 37.00,
  cost: 862.04,
  atc: -7.00,
  activeEvent: null,
  lastEvent: null,
  M: {events: 0, cleared: 0, failsafe: 0, shed: 0},
  scopeSize: 1,
  resolveSteps: 0,
  totalResolve: 0,
  isOptimizing: false,
  optStep: 0,
  overloadedLine: null,
  active_scope: [4]
};

let day = 1, running = true, speed = 1, stress = 0;

function fmtClock(step) {
  const m = (step % 96) * 15, h = Math.floor(m / 60) % 24, mm = m % 60;
  return String(h).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
}

function color(pct) {
  return pct > 99 ? '#F0564A' : pct > 80 ? '#F5B03E' : '#34D399';
}

/* ---- Simulation Tick Logic ---- */
function simTick(st, label) {
  const step = st.t % 96;
  
  // Natural load variation affects slack and line 16 flow slightly
  const loadMultiplier = 0.8 + 0.3 * Math.sin(step * 0.15) + stress * 0.15;
  
  if (!st.isOptimizing) {
    // Healthy baseline flow
    st.flow16 = 22.0 * loadMultiplier;
    st.gens[5] = 22.0 * loadMultiplier; // Gen 5
    st.gens[0] = 60.97;
    st.gens[1] = 21.59;
    st.gens[2] = 26.91;
    st.gens[3] = 19.20;
    st.slack = 25.97 + (loadMultiplier - 1) * 10;
    st.cost = GENS.reduce((sum, g, idx) => sum + getGenCost(idx===0?st.slack:st.gens[idx-1], g.cost), 0);
    st.atc = 30.0 - Math.abs(st.flow16);
  }

  // Inject congestion event (either at step 30, 75, or when operator clicks force)
  if (!st.activeEvent && !st.isOptimizing && (step === 30 || step === 75 || stress > 1)) {
    st.activeEvent = {line: 16, started: st.t, peak: 37.0};
    st.M.events++;
    st.flow16 = 37.00;
    st.gens[5] = 37.00; // Gen 5 spikes exporting to Bus 12
    st.slack = 25.97;
    st.cost = 862.04;
    st.atc = -7.00;
    st.isOptimizing = true;
    st.optStep = 0;
    
    const scopeInfo = label === 'C' ? ' [1D Active Scope: Gen 5 only (PTDF = -1.0)]' : ' [5D Full-Swarm Scope: all PV generators active]';
    log('warn', `[Config ${label}] ⚠ Overload on Line 16 (connected to Bus 12): 37.0 MW exceeding 30.0 MW limit!${scopeInfo}`);
  }

  if (st.isOptimizing) {
    st.optStep++;
    if (label === 'A') {
      // Config A (Baseline 5D PSO): takes 21 iterations to converge, final cost $808.47/h
      const maxOptSteps = 21;
      const t = Math.min(st.optStep / maxOptSteps, 1.0);
      
      // Interpolate generators towards post-PSO values
      st.gens[0] = 60.97 + t * (55.39 - 60.97);
      st.gens[1] = 21.59 + t * (48.31 - 21.59);
      st.gens[2] = 26.91 + t * (16.82 - 26.91);
      st.gens[3] = 19.20 + t * (10.61 - 19.20);
      st.gens[4] = 37.00 + t * (18.96 - 37.00); // Gen 5
      st.slack   = 25.97 + t * (41.73 - 25.97);
      
      st.cost = 862.04 + t * (808.47 - 862.04);
      st.flow16 = 37.00 + t * (18.96 - 37.00);
      st.atc = -7.00 + t * (-0.03 - -7.00);
      
      if (st.optStep >= 25) {
        st.isOptimizing = false;
        st.M.failsafe++; // Baseline failed to fully clear all overload (Line 30 is at 30.03 MW)
        st.resolveSteps += 25; st.totalResolve++;
        log('crit', `[Config A] ✖ Optimization Finished: Line 16 cleared to 18.96 MW, but secondary overload remains on Line 30 (30.03 MW). Not fully converged.`);
        st.lastEvent = {...st.activeEvent, ended: st.t, mode: 'failsafe', peak: 37.0};
        st.activeEvent = null;
        if (stress > 0) stress = 0;
      }
    } else {
      // Config C (LLM-Orchestrated PTDF-Scoped 1D PSO): converges in exactly 1 iteration, cost $850.56/h
      st.gens[4] = 17.64; // Gen 5 (scoped) instantly re-dispatched
      st.slack = 17.64;   // Slack absorbs mismatch
      st.gens[0] = 60.97;
      st.gens[1] = 21.59;
      st.gens[2] = 26.91;
      st.gens[3] = 19.20;
      st.cost = 850.56;
      st.flow16 = 17.64;
      st.atc = 12.36; // 30 - 17.64 = +12.36 MW
      
      st.isOptimizing = false;
      st.M.cleared++;
      st.resolveSteps += 1; st.totalResolve++;
      log('ok', `[Config C] ✓ Congestion cleared in 1 iteration! Active scope Gen 5: 37 MW → 17.64 MW. Line 16 flow reduced to 17.64 MW. Converged.`);
      st.lastEvent = {...st.activeEvent, ended: st.t, mode: 'pricing', peak: 37.0};
      st.activeEvent = null;
      if (stress > 0) stress = 0;
    }
  }

  st.t++;
  return {step};
}

/* ---- Render one network map ---- */
function renderMap(svgId, st, accentColor) {
  const svg = document.getElementById(svgId);
  if (!svg) return;
  let s = '';
  
  // Draw transmission lines
  LINES.forEach(L => {
    const a = pos(L.a), b = pos(L.b);
    let lineFlow = L.flow;
    if (L.isCritical) {
      lineFlow = st.flow16;
    } else if (L.a === 'G6') {
      lineFlow = st.gens[4];
    }
    
    const loadingPct = Math.abs(lineFlow) / L.cap * 100;
    const c = color(loadingPct);
    const w = 2 + Math.min(5, loadingPct / 25);
    const isFlowing = Math.abs(lineFlow) > 1.0;
    
    s += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${c}" stroke-width="${w}" opacity=".85" ${isFlowing ? 'class="flow"' : ''}/>`;
    s += `<text x="${(a.x+b.x)/2}" y="${(a.y+b.y)/2-8}" fill="${c}" font-size="9" text-anchor="middle" font-family="'IBM Plex Mono',monospace">${L.id} (${Math.abs(lineFlow).toFixed(1)} MW)</text>`;
  });
  
  // Draw intermediate buses
  BUSES.forEach(b => {
    s += `<circle cx="${b.x}" cy="${b.y}" r="8" fill="#1A2A50" stroke="#8A97AD" stroke-width="1"/>`;
    s += `<text x="${b.x}" y="${b.y-12}" fill="#8A97AD" font-size="8" text-anchor="middle">${b.name}</text>`;
  });
  
  // Draw Generator Agents
  GENS.forEach((g, idx) => {
    const isSlack = idx === 0;
    const valMW = isSlack ? st.slack : st.gens[idx-1];
    const isScoped = st.isOptimizing && (st.active_scope ? st.active_scope.includes(idx-1) : false);
    
    const strokeC = isScoped ? accentColor : (valMW > g.pmin + 1.0 ? '#5A6780' : '#2A3A5C');
    const radius = isSlack ? 16 : 14;
    
    s += `<g class="busnode">
      <circle cx="${g.x}" cy="${g.y}" r="${radius}" fill="#0E1626" stroke="${strokeC}" stroke-width="${isScoped ? 3 : 1.5}"/>
      <text x="${g.x}" y="${g.y+3}" fill="#E6ECF5" font-size="9" text-anchor="middle" font-weight="600">${g.id}</text>
      <text x="${g.x}" y="${g.y+26}" fill="#8A97AD" font-size="8.5" text-anchor="middle">${g.name}</text>
      <text x="${g.x}" y="${g.y-16}" fill="${valMW > g.pmin + 1.0 ? accentColor : '#5A6780'}" font-size="9.5" text-anchor="middle" font-family="'IBM Plex Mono',monospace" font-weight="600">${valMW.toFixed(2)} MW</text>
    </g>`;
  });
  
  svg.innerHTML = s;
}

function renderKPIs(st, suffix) {
  document.getElementById('kCleared'+suffix).textContent = st.M.events ? Math.round(st.M.cleared / st.M.events * 100) + '%' : '—';
  document.getElementById('kShed'+suffix).textContent = st.M.failsafe.toString(); // Showing failsafes here
  document.getElementById('kMult'+suffix).textContent = '$' + st.cost.toFixed(2) + '/h'; // Showing cost here
  document.getElementById('kEvents'+suffix).textContent = st.M.events;
  
  // Update the KPI labels to be grid appropriate
  const shedLabel = document.querySelector(`#kShed\${suffix}`);
  if(shedLabel) shedLabel.nextElementSibling.textContent = "failsafe count";
  const costLabel = document.querySelector(`#kMult\${suffix}`);
  if(costLabel) costLabel.nextElementSibling.textContent = "generation cost";
}

function renderTariffs(st, divId, accentColor) {
  const container = document.getElementById(divId);
  if(!container) return;
  container.innerHTML = GENS.map((g, idx) => {
    const isSlack = idx === 0;
    const valMW = isSlack ? st.slack : st.gens[idx-1];
    const isScoped = st.isOptimizing && (st.active_scope ? st.active_scope.includes(idx-1) : false);
    const pct = (valMW - g.pmin) / (g.pmax - g.pmin) * 100;
    
    return `<div class="trow">
      <div class="tz">${g.id}<small>${g.name}</small></div>
      <div class="tbar"><div class="tfill" style="width:${Math.max(0, Math.min(100, pct))}%;background:${isScoped ? accentColor : '#1a2a50'}"></div></div>
      <div class="tval" style="color:${isScoped ? accentColor : 'inherit'}; font-family:'IBM Plex Mono',monospace">${valMW.toFixed(1)} MW</div>
    </div>`;
  }).join('');
}

function updateLiveBars() {
  // Speed comparison (based on iterations)
  const avgA = stA.totalResolve > 0 ? stA.resolveSteps / stA.totalResolve : 25;
  const avgC = stC.totalResolve > 0 ? stC.resolveSteps / stC.totalResolve : 1;
  const maxSteps = 25;
  
  const barSpeedA = document.getElementById('lcBarA_speed');
  if(barSpeedA) barSpeedA.style.width = (avgA / maxSteps * 100) + '%';
  const barSpeedC = document.getElementById('lcBarC_speed');
  if(barSpeedC) barSpeedC.style.width = (avgC / maxSteps * 100) + '%';
  
  const valSpeedA = document.getElementById('lcValA_speed');
  if(valSpeedA) valSpeedA.textContent = avgA.toFixed(0) + ' iterations';
  const valSpeedC = document.getElementById('lcValC_speed');
  if(valSpeedC) valSpeedC.textContent = avgC.toFixed(0) + ' iterations';

  // Scope efficiency (active variables)
  const barScopeA = document.getElementById('lcBarA_scope');
  if(barScopeA) barScopeA.style.width = '100%';
  const barScopeC = document.getElementById('lcBarC_scope');
  if(barScopeC) barScopeC.style.width = '20%'; // 1 generator out of 5 controllable
  
  const valScopeA = document.getElementById('lcValA_scope');
  if(valScopeA) valScopeA.textContent = '5 active (full swarm)';
  const valScopeC = document.getElementById('lcValC_scope');
  if(valScopeC) valScopeC.textContent = '1 active (Gen 5)';
}

/* ---- Main tick ---- */
function tick() {
  simTick(stA, 'A');
  simTick(stC, 'C');

  renderMap('mapA', stA, '#3b82f6');
  renderMap('mapC', stC, '#8b5cf6');
  renderKPIs(stA, 'A'); renderKPIs(stC, 'C');
  renderTariffs(stA, 'tariffsA', '#3b82f6'); renderTariffs(stC, 'tariffsC', '#8b5cf6');
  updateLiveBars();

  const clockEl = document.getElementById('clock');
  if(clockEl) clockEl.textContent = fmtClock(stA.t % 96);
  const dayEl = document.getElementById('day');
  if(dayEl) dayEl.textContent = day;

  // Status pills
  const stsPillA = document.getElementById('statusA');
  if(stsPillA) {
    if (stA.activeEvent) { stsPillA.className = 'statuspill st-warn'; stsPillA.textContent = 'A: RESOLVING'; }
    else { stsPillA.className = 'statuspill st-ok'; stsPillA.textContent = 'A: HEALTHY'; }
  }

  const stsPillC = document.getElementById('statusC');
  if(stsPillC) {
    if (stC.activeEvent) { stsPillC.className = 'statuspill st-warn'; stsPillC.style.background = 'rgba(139,92,246,.15)'; stsPillC.style.color = 'var(--config-c)'; stsPillC.textContent = 'C: SCOPING'; }
    else { stsPillC.className = 'statuspill st-ok'; stsPillC.style.background = 'rgba(139,92,246,.1)'; stsPillC.style.color = 'var(--config-c)'; stsPillC.textContent = 'C: HEALTHY'; }
  }

  const mapdotA = document.getElementById('mapdotA');
  if(mapdotA) mapdotA.style.background = stA.activeEvent ? '#F5B03E' : '#34D399';
  const mapdotC = document.getElementById('mapdotC');
  if(mapdotC) mapdotC.style.background = stC.activeEvent ? '#8b5cf6' : '#34D399';

  if (stA.t % 96 === 0) { day++; stA.M = {events: 0, cleared: 0, failsafe: 0, shed: 0}; stC.M = {events: 0, cleared: 0, failsafe: 0, shed: 0}; }
}

function log(kind, text) {
  const f = document.getElementById('feed');
  if(!f) return;
  f.insertAdjacentHTML('afterbegin', `<div class="ev \${kind}"><span class="t">\${fmtClock(stA.t % 96)}</span>\${text}</div>`);
  while (f.children.length > 50) f.lastChild.remove();
}

/* ---- Copilot Chat Bot Answers ---- */
function ask(kind) {
  const chat = document.getElementById('chat');
  if(!chat) return;
  const labels = {
    why: 'Why is the grid congested?',
    agents: 'What did the agents do?',
    compare: 'Compare A vs C',
    report: 'Incident report',
    research: 'Research findings'
  };
  chat.insertAdjacentHTML('beforeend', `<div class="msg user">\${labels[kind]}</div>`);
  
  let answer = '';
  if (kind === 'why') {
    answer = `Line 16 is overloaded at <b>37 MW</b> (thermal limit: 30 MW) because <b>Gen 5</b> is exporting too much power backward through this branch to intermediate Bus 12. PTDF sensitivity analysis maps a direct <b>-1.0</b> coupling between Gen 5 adjustments and Line 16 loading, whereas other generators are electrically distant.`;
  }
  if (kind === 'agents') {
    answer = `In Config A, all <b>5 PV generators</b> are active in the PSO search. This high dimensionality causes slower convergence and wastes particle search iterations. In Config C, the LLM Manager uses PTDF sensitivities to prune the active scope down to a single agent: <b>Gen 5</b>. Since only 1 agent is optimized, the PSO converges instantly in <b>1 iteration</b>.`;
  }
  if (kind === 'compare') {
    answer = `<b>Comparison:</b> Config A (un-scoped) runs a 5D PSO optimization requiring <b>21 iterations</b> and fails to fully clear all secondary overloads (failsafe triggered). Config C (PTDF-scoped) optimizes in a 1D space, converging in exactly <b>1 iteration</b> to a fully safe grid state. Reducing active agent dimensions by <b>80%</b> eliminates search overhead and ensures reliable grid security.`;
  }
  if (kind === 'report') {
    answer = `<b>Incident Briefing:</b> Line 16 thermal violation detected at 37.0 MW. Config A executed a full-swarm PSO redispatch over 25 steps, reducing Line 16 to 18.96 MW but leaving Line 30 overloaded (30.03 MW). Config C scoped search to Gen 5 only, resolving Line 16 flow to 17.64 MW in 1 iteration with zero secondary violations and a safe cost of \$850.56/h.`;
  }
  if (kind === 'research') {
    answer = `<b>IEEE 30-bus (30 trials):</b> Config C PTDF-scoped achieved <b>100% convergence in 1 iteration</b> (cost \$850.56/h), while Config A Baseline took 21 iterations and failed to converge. <b>IEEE 57-bus:</b> Config C reduced runtime by 15% (89.2s vs 105.2s, Wilcoxon p<0.001) and reduced total overload excess by 64%, showing the crucial need for dimension pruning on larger multi-constraint grids.`;
  }
  
  setTimeout(() => {
    chat.insertAdjacentHTML('beforeend', `<div class="msg bot">\${answer}</div>`);
    chat.scrollTop = chat.scrollHeight;
  }, 400);
  chat.scrollTop = chat.scrollHeight;
}

/* ---- Controls ---- */
let timer = setInterval(tick, 700);
document.getElementById('btnPlay').onclick = e => {
  running = !running; e.target.textContent = running ? 'Pause' : 'Play';
  e.target.classList.toggle('primary', running);
  if (running) { timer = setInterval(tick, 700 / speed) } else clearInterval(timer);
};
document.getElementById('btnSpeed').onclick = e => {
  speed = speed === 1 ? 3 : speed === 3 ? 8 : 1; e.target.textContent = speed + '×';
  if (running) { clearInterval(timer); timer = setInterval(tick, 700 / speed); }
};
document.getElementById('btnStress').onclick = () => {
  stress = 3; 
  log('warn', '⚡ Operator injected grid-wide load surge (+45%) — stress test active');
};

log('ai', 'Grid copilot connected — IEEE 30-bus active power dispatch mode active');
log('ok', 'Simulation initialized · Config A (full 5D swarm) vs Config C (1D PTDF-scoped LLM)');
tick();

/* =========================================================================
   RESEARCH CHARTS (from 180-trial experiment data)
   ========================================================================= */
"""

# Let's read the rest of the file from script_end_marker onwards, and stitch them
start_idx = content.find(script_start_marker)
end_idx = content.find(script_end_marker)

if start_idx != -1 and end_idx != -1:
    rest_of_script = content[end_idx:]
    full_new_script_block = new_script + rest_of_script
    
    updated_content = content[:start_idx] + full_new_script_block
    
    # Also update the title clock metadata text in html (around line 152)
    updated_content = updated_content.replace(
        "IEEE 33-bus · 8 zones · day", 
        "IEEE 30-bus · 6 Generators · 41 Lines · day"
    )
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(updated_content)
    print("Dashboard script block and grid metadata updated successfully.")
else:
    print(f"Error: Markers not found. start_idx={start_idx}, end_idx={end_idx}")
