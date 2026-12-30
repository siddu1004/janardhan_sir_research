"""Attribute every line of the current code and manuscript files to the tool whose commit last changed it.
Usage: python3 tools/ai_attribution.py out.json   (run from the repository root)
"""
import subprocess, collections, json, sys, re
T="origin/main"
def run(*a): return subprocess.run(a,capture_output=True,text=True).stdout
cls={}
for blk in run("git","log",T,"--format=%H%x1f%an%x1f%B%x1e").split("\x1e"):
    if not blk.strip(): continue
    h,an,b=blk.strip("\n").split("\x1f",2)
    if re.search(r"(?im)^co-authored-by:\s*copilot", b): c="Copilot"
    elif an=="Claude": c="Claude"
    elif "antigravity" in an.lower(): c="Antigravity"
    elif h.startswith("35dd0a5"): c="Initial import (user)"
    else: c="User (other)"
    cls[h]=c
files=[f for f in run("git","ls-tree","-r","--name-only",T).split() if f.endswith((".py",".js",".tex",".bib",".md")) and "node_modules" not in f and "package-lock" not in f]
res={}
for f in files:
    c=collections.Counter()
    for line in run("git","blame","--porcelain",T,"--",f).splitlines():
        m=re.match(r"^([0-9a-f]{40}) \d+ \d+",line)
        if m: c[cls.get(m.group(1),"?")]+=1
    created=[x for x in run("git","log",T,"--diff-filter=A","--format=%H","--",f).split() if x]
    res[f]={"lines":dict(c),"created_by":cls.get(created[-1],"?") if created else "?"}
json.dump(res,open(sys.argv[1],"w"),indent=1)
