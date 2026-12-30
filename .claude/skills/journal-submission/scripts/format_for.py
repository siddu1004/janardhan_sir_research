"""Make a journal-formatted copy of an IEEEtran manuscript, applying that journal's own rules from journals.json.
Usage: python3 format_for.py <IEEEtran.tex> <journal_id> <out_dir>
- Elsevier: converted to elsarticle; AI declaration heading set to Elsevier's policy wording.
- IEEE: IEEEtran kept; AI disclosure moved into the Acknowledgment and, where the journal requires it,
  a citation to the AI system is added to every section.
- If <src_dir>/<abstract_variant> exists (e.g. abstracts/TPWRS.tex), it replaces the abstract."""
import json, os, re, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src, jid, out = sys.argv[1], sys.argv[2], sys.argv[3]
J = {j["id"]: j for j in json.load(open(os.path.join(here, "..", "journals.json")))["journals"]}[jid]
srcdir = os.path.dirname(os.path.abspath(src)); stem = os.path.splitext(os.path.basename(src))[0]
os.makedirs(out, exist_ok=True)
for f in os.listdir(srcdir):
    p = os.path.join(srcdir, f)
    if os.path.isdir(p) and f == "figures": shutil.copytree(p, os.path.join(out, f), dirs_exist_ok=True)
    elif f.endswith((".bib", ".png", ".pdf", ".eps", ".sty")) and not f.startswith(stem): shutil.copy(p, out)
name = f"{stem}_{jid}"; dst = os.path.join(out, name + ".tex")
t = open(src).read()
var = J.get("abstract_variant")
if var and os.path.exists(os.path.join(srcdir, var)):
    a = open(os.path.join(srcdir, var)).read().strip()
    i = t.index(r"\begin{abstract}") + len(r"\begin{abstract}"); k = t.index(r"\end{abstract}")
    t = t[:i] + "\n" + a + "\n" + t[k:]
if J["template"] == "elsarticle":
    tmp = os.path.join(out, "_src.tex"); open(tmp, "w").write(t)
    subprocess.run([sys.executable, os.path.join(here, "ieee_to_elsarticle.py"), tmp, dst, J["name"]], check=True, stdout=subprocess.DEVNULL)
    os.remove(tmp)
else:
    if J.get("ai_disclosure") == "acknowledgment":
        t = re.sub(r"\\section\*\{Declaration of Generative AI[^}]*\}\n", lambda m: "\\section*{Acknowledgment}\n" + J.get("ai_sections_sentence", "") + " ", t)
        if J.get("ai_cite_sections"):
            # IEEE: "the sections of the paper that use AI-generated text shall have a citation to the AI system"
            t = re.sub(r"(\\section\{[^}]*\}(?:\\label\{[^}]*\})?\n)", lambda m: m.group(1) + "\\textit{This section contains AI-generated text~\\cite{aitools}.}\n\n", t)
            open(os.path.join(out, "aitools.bib"), "w").write("@misc{aitools,\n  author = {{Anthropic}},\n  title  = {Claude (Claude Opus 5.5), used through Claude Code 2.1 and the Claude chat interface; and the Google Antigravity coding agent},\n  howpublished = {Generative AI systems},\n  year   = {2026}\n}\n")
            t = re.sub(r"\\bibliography\{([^}]*)\}", lambda m: "\\bibliography{" + m.group(1) + ",aitools}", t)
    open(dst, "w").write(t)
for cmd in (["pdflatex", "-interaction=nonstopmode", name], ["bibtex", name], ["pdflatex", "-interaction=nonstopmode", name], ["pdflatex", "-interaction=nonstopmode", name]):
    subprocess.run(cmd, cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(os.path.join(out, name + ".pdf"))
