"""Make a journal-formatted copy of an IEEEtran manuscript.
Usage: python3 format_for.py <IEEEtran.tex> <journal_id> <out_dir>
Elsevier journals: converted with ieee_to_elsarticle.py and built. IEEE journals: the source is copied and built."""
import json, os, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src, jid, out = sys.argv[1], sys.argv[2], sys.argv[3]
J = {j["id"]: j for j in json.load(open(os.path.join(here, "..", "journals.json")))["journals"]}[jid]
srcdir = os.path.dirname(os.path.abspath(src)); stem = os.path.splitext(os.path.basename(src))[0]
os.makedirs(out, exist_ok=True)
for f in os.listdir(srcdir):  # figures, bib, styles
    p = os.path.join(srcdir, f)
    if os.path.isdir(p) and f == "figures": shutil.copytree(p, os.path.join(out, f), dirs_exist_ok=True)
    elif f.endswith((".bib", ".png", ".pdf", ".eps", ".sty")) and not f.startswith(stem): shutil.copy(p, out)
name = f"{stem}_{jid}"
dst = os.path.join(out, name + ".tex")
if J["template"] == "elsarticle":
    subprocess.run([sys.executable, os.path.join(here, "ieee_to_elsarticle.py"), src, dst, J["name"]], check=True, stdout=subprocess.DEVNULL)
else:
    shutil.copy(src, dst)
    if J.get("ai_disclosure") == "acknowledgment":  # IEEE: AI use is disclosed in the Acknowledgment, naming tools, sections and level of use
        import re
        t = open(dst).read()
        t = re.sub(r"\\section\*\{Declaration of Generative AI[^}]*\}\n", r"\\section*{Acknowledgment}\n" + J.get("ai_sections_sentence", "") + " ", t)
        open(dst, "w").write(t)
for cmd in (["pdflatex", "-interaction=nonstopmode", name], ["bibtex", name], ["pdflatex", "-interaction=nonstopmode", name], ["pdflatex", "-interaction=nonstopmode", name]):
    subprocess.run(cmd, cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(os.path.join(out, name + ".pdf"))
