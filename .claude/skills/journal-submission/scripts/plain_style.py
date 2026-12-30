"""Plain-writing check: flags very long sentences and stock phrases that make academic text hard to read.
It does not try to make text pass AI detectors, and it never changes the AI-use declaration.
Usage: python3 plain_style.py <manuscript.pdf|tex> [--max-words 35]"""
import re, subprocess, sys
p = sys.argv[1]; mx = int(sys.argv[sys.argv.index("--max-words")+1]) if "--max-words" in sys.argv else 35
t = subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True).stdout if p.endswith(".pdf") else open(p).read()
if p.endswith(".tex"):  # prose only: drop floats, maths and commands
    t = t[t.find(r"\begin{abstract}"):] if r"\begin{abstract}" in t else t
    t = re.sub(r"\\begin\{(table\*?|figure\*?|equation\*?|align\*?|algorithm\*?|algorithmic|thebibliography)\}.*?\\end\{\1\}", " ", t, flags=re.S)
    t = re.sub(r"(?m)%.*$", "", t); t = re.sub(r"\$[^$]*\$", "X", t)
    t = re.sub(r"\\(cite|ref|label|eqref)\{[^}]*\}", "[1]", t); t = re.sub(r"\\[a-zA-Z]+\*?(\[[^]]*\])?", " ", t); t = re.sub(r"[{}~]", " ", t)
t = re.sub(r"-\n", "", t).replace("\n", " ")
STOCK = ["delve", "leverage", "utilize", "it is worth noting", "it is important to note", "plays a crucial role", "pivotal", "seamless", "robust and efficient",
         "in the realm of", "a testament to", "navigate the", "landscape of", "furthermore,", "moreover,", "in conclusion,", "novel", "state-of-the-art", "groundbreaking", "paradigm"]
sents = re.split(r"(?<=[.!?])\s+(?=[A-Z])", t)
long_ = [s for s in sents if len(s.split()) > mx]
print(f"{len(sents)} sentences; {len(long_)} longer than {mx} words")
for s in sorted(long_, key=lambda s: -len(s.split()))[:10]: print(f"  [{len(s.split())}] {s[:160]}...")
low = t.lower()
for w in STOCK:
    c = low.count(w)
    if c: print(f"  stock phrase '{w}': {c}")
