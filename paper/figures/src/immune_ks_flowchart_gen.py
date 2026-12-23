"""Fig. 1 of the Immune-KS paper as a conventional flowchart, written as a draw.io (mxGraph) file."""
import html, sys
W, DH, PH = 168, 74, 66          # node width, decision height, process height
CW = 208                          # column pitch
X0 = 16
cells, eid = [], [0]
F = "fontColor=#000000;fontFamily=Times New Roman;fontSize=15;whiteSpace=wrap;html=1;"
ST = {
 "term":  F + "rounded=1;spacing=8;arcSize=50;fillColor=#f5f5f5;strokeColor=#333333;",
 "proc":  F + "rounded=0;spacing=6;fillColor=#dae8fc;strokeColor=#2c5aa0;",
 "core":  F + "rounded=0;spacing=6;fillColor=#e1d5e7;strokeColor=#6a3d8a;",       # calls the core (a)
 "dec":   F + "shape=rhombus;perimeter=rhombusPerimeter;fillColor=#fff2cc;strokeColor=#b8860b;spacing=0;spacingLeft=26;spacingRight=26;spacingTop=12;spacingBottom=12;",
 "decopt":F + "shape=rhombus;perimeter=rhombusPerimeter;fillColor=#ffffff;strokeColor=#888888;dashed=1;fontColor=#555555;spacing=0;spacingLeft=26;spacingRight=26;spacingTop=12;spacingBottom=12;",
 "procopt":F + "rounded=0;spacing=6;fillColor=#ffffff;strokeColor=#888888;dashed=1;fontColor=#555555;",
 "store": F + "shape=cylinder;boundedLbl=1;backgroundOutline=1;size=10;spacingTop=12;fillColor=#eeeeee;strokeColor=#555555;",
 "conn":  F + "shape=ellipse;perimeter=ellipsePerimeter;fillColor=#ffffff;strokeColor=#333333;fontStyle=1;",
 "title": "text;fontColor=#000000;fillColor=none;strokeColor=none;fontFamily=Times New Roman;fontSize=16;fontStyle=1;align=left;verticalAlign=middle;html=1;",
 "note":  "text;fillColor=none;strokeColor=none;fontFamily=Times New Roman;fontSize=13;fontStyle=2;align=left;verticalAlign=middle;html=1;fontColor=#555555;",
 "line":  "endArrow=none;dashed=1;strokeColor=#999999;html=1;",
}
EST = "fontColor=#000000;edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;strokeColor=#222222;fontFamily=Times New Roman;fontSize=14;labelBackgroundColor=#ffffff;"
def nid():
    eid[0] += 1; return f"n{eid[0]}"
def node(kind, col, y, label, w=W, h=None):
    h = h or (DH if kind.startswith("dec") else 34 if kind == "conn" else PH)
    if kind == "conn": w = 34
    if kind.startswith("dec"): w, h = 184, 112
    x = X0 + col * CW + (W - w) / 2
    i = nid()
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{ST[kind]}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x:.1f}" y="{y - h/2:.1f}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    return i
def text(kind, x, y, label, w=900, h=22):
    i = nid()
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{ST[kind]}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
def edge(a, b, label="", pts=(), ex=None, ey=None, nx=None, ny=None, dashed=False, v=False):
    s = EST + ("dashed=1;strokeColor=#777777;" if dashed else "")
    if ex is not None: s += f"exitX={ex};exitY={ey};exitDx=0;exitDy=0;"
    if nx is not None: s += f"entryX={nx};entryY={ny};entryDx=0;entryDy=0;"
    i = nid()
    p = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts)
    arr = f'<Array as="points">{p}</Array>' if pts else ""
    off = ('<mxPoint x="16" y="0" as="offset"/>' if v else '<mxPoint x="0" y="-10" as="offset"/>') if label in ("Yes", "No") else ""
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{s}" edge="1" parent="1" source="{a}" target="{b}">'
                 f'<mxGeometry relative="1" as="geometry">{arr}{off}</mxGeometry></mxCell>')
cx = lambda c: X0 + c * CW + W / 2
R = lambda c: X0 + c * CW + W        # right edge
L = lambda c: X0 + c * CW            # left edge

# ---------------- (a) core cure, Stages 0-8 ----------------
text("title", X0, 0, "(a) Immune-KS core: congestion cure and healing (Stages 0–8), called once per dispatch request")
y1, y15, y2, y3 = 90, 200, 310, 446
s  = node("term", 0, y1, "<b>Start</b><br>load <i>P<sub>d</sub></i>, <i>Q<sub>d</sub></i>,<br>outages, setpoint")
p0 = node("proc", 1, y1, "<b>Stage 0</b><br>AC power flow at<br>current setpoint")
d0 = node("dec",  2, y1, "All limits<br>met?")
k0 = node("term", 2, y15, "<b>End</b><br>keep dispatch<br>(1 power flow)")
p1 = node("proc", 3, y1, "<b>Stage 1</b><br>flag lines &gt;100%<br>and ≥85%; load signature")
d1 = node("dec",  4, y1, "<b>Stage 2</b><br>stored cure with<br>cos ≥ 0.995?")
wm = node("proc", 4, y15, "Recall stored cure<br>as warm start")
d2 = node("dec",  5, y1, "Cost non-smooth<br>(valve point<br>or POZ)?")
ca = node("conn", 5, y15 - 4, "A")
p3 = node("proc", 6, y1, "<b>Stage 3</b><br>exact sensitivities<br>from NR Jacobian")
p4 = node("proc", 6, y2, "<b>Stage 4</b><br>HiGHS LP, then<br>trust-region QP")
d3 = node("dec",  5, y2, "<b>Stage 5</b><br>full AC check<br>passes?")
st = node("store",4, y2, "Store cure<br>(no shedding)", h=74)
p8 = node("proc", 3, y2, "<b>Stage 8</b><br>margins <i>m<sub>ℓ</sub></i> = <i>m</i><sub>max</sub><i>d<sub>ℓ</sub></i><br>fast re-solve, ≤3 rounds,<br>backoff ×1, ×0.5, ×0.25", h=92)
e1 = node("term", 2, y2, "<b>End</b><br>return dispatch")
p6 = node("proc", 5, y3, "<b>Stage 6</b><br>swarm search<br>(ACO<sub>R</sub>, DE, BLX)")
ca2= node("conn", 6, y3, "A")
d4 = node("dec",  4, y3, "Full AC<br>check passes?")
p7 = node("proc", 3, y3, "<b>Stage 7</b><br>minimum<br>load-shedding LP")
edge(s, p0); edge(p0, d0); edge(d0, k0, "Yes", v=True); edge(d0, p1, "No"); edge(p1, d1)
edge(d1, d2, "No"); edge(d1, wm, "Yes", v=True)
edge(wm, p4, pts=[(cx(6) - 40, y15 + 22)], ex=1, ey=0.92, nx=0.19, ny=0)
edge(d2, p3, "No"); edge(d2, ca, "Yes", v=True)
edge(ca2, p6)
edge(p3, p4); edge(p4, d3); edge(d3, st, "Yes"); edge(d3, p6, "No", v=True)
edge(st, p8); edge(p8, e1)
edge(p6, d4); edge(d4, st, "Yes", v=True); edge(d4, p7, "No")
edge(p7, p8, "shed: not stored", ex=0.5, ey=0, nx=0.5, ny=1)

# ---------------- (b) per-step executor, Stage 9 ----------------
Y = 534
text("line", 0, 0, "")
cells.pop()
i = nid(); cells.append(f'<mxCell id="{i}" style="{ST["line"]}" edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
                        f'<mxPoint x="{X0}" y="{Y - 22}" as="sourcePoint"/><mxPoint x="{R(7)}" y="{Y - 22}" as="targetPoint"/></mxGeometry></mxCell>')
text("title", X0, Y - 12, "(b) Stage 9: forecast-driven executor, run at every dispatch step <i>t</i>")
z1, z15, z2, z3 = Y + 80, Y + 190, Y + 300, Y + 412
b0 = node("term", 0, z1, "<b>Start</b> step <i>t</i>")
b1 = node("proc", 1, z1, "Measure <i>P<sub>d</sub><sup>t</sup></i>, <i>Q<sub>d</sub><sup>t</sup></i>,<br>outages")
b2 = node("proc", 2, z1, "Kalman filter<br>(level, ramp):<br>forecast <i>P̂<sub>d</sub><sup>t+h</sup></i>")
b3 = node("proc", 3, z1, "band =<br><i>σ</i>·max(EMA|<i>e</i>|, 2%);<br><i>P</i><sup>env</sup> = max(<i>P̂</i> + band, <i>P<sub>d</sub><sup>t</sup></i>)", h=88)
b4 = node("decopt", 4, z1, "HOLD on, and<br>feasible at <i>P<sub>d</sub><sup>t</sup></i><br>and <i>P</i><sup>env</sup>?")
b5 = node("core", 5, z1, "<b>PREEMPTIVE_HEAL</b><br>core (a) with<br>healing on <i>P</i><sup>env</sup>")
bk = node("procopt", 4, z15, "Keep current dispatch")
b6 = node("dec",  5, z2, "No shedding,<br>AC check at<br><i>P<sub>d</sub><sup>t</sup></i> passes?")
b7 = node("core", 6, z2, "<b>CURE_NOW</b><br>full core (a) on <i>P<sub>d</sub><sup>t</sup></i>,<br>shedding allowed")
b8 = node("proc", 4, z2, "Apply dispatch")
b9 = node("proc", 3, z2, "Check anomalies:<br>load jump, local spike,<br>topology, distress")
bA = node("dec",  2, z2, "Anomaly<br>detected?")
bB = node("dec",  1, z2, "3 calm<br>steps?")
bC = node("proc", 2, z3, "Rule adapter:<br>update <i>m</i><sub>max</sub>, <i>σ</i>, <i>h</i><br>(clamped)")
bD = node("proc", 1, z3, "Reset <i>m</i><sub>max</sub>, <i>σ</i>, <i>h</i><br>to defaults")
bE = node("proc", 0, z2, "<i>t</i> ← <i>t</i> + 1")
edge(b0, b1); edge(b1, b2); edge(b2, b3); edge(b3, b4)
edge(b4, b5, "No", dashed=True); edge(b4, bk, "Yes", dashed=True, v=True); edge(bk, b8, dashed=True)
edge(b5, b6); edge(b6, b8, "Yes"); edge(b6, b7, "No", ex=1, ey=0.5, nx=0, ny=0.5)
edge(b7, b8, pts=[(cx(6), z2 + 70), (cx(4), z2 + 70)], ex=0.5, ey=1, nx=0.5, ny=1)
edge(b8, b9); edge(b9, bA); edge(bA, bC, "Yes", v=True); edge(bA, bB, "No")
edge(bB, bD, "Yes", v=True); edge(bB, bE, "No")
edge(bC, bE, pts=[(cx(2), z3 + 44), (cx(0), z3 + 44)], ex=0.5, ey=1, nx=0.5, ny=1)
edge(bD, bE, pts=[(cx(1), z3 + 44), (cx(0), z3 + 44)], ex=0.5, ey=1, nx=0.5, ny=1)
edge(bE, b1, "next step", pts=[(cx(0), z15 - 10), (cx(1), z15 - 10)], ex=0.5, ey=0, nx=0.5, ny=1)
text("note", L(5) - 10, z3 + 8, "Dashed: optional HOLD, off by default.<br>Purple: calls the core of panel (a).", w=380, h=44)

xml = ('<mxfile host="drawio"><diagram id="fig1" name="Fig. 1 Immune-KS">'
       '<mxGraphModel dx="1100" dy="760" grid="1" gridSize="10" guides="1" page="0" math="0"><root>'
       '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + '</root></mxGraphModel></diagram></mxfile>')
open(sys.argv[1], "w").write(xml)
print("cells", len(cells))
