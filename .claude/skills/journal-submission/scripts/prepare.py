"""Do everything for one journal: format, apply its rules, build, check, verify references, overlap check,
plain-style check, and package with the cover letter. Writes REPORT.md in the package.
Usage: python3 prepare.py <IEEEtran.tex> <journal_id> <out_dir>
        [--letters DIR] [--highlights FILE] [--extra FILE ...] [--against OTHER.pdf ...] [--bib refs.bib]
List journals: python3 prepare.py --list"""
import argparse, glob, json, os, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); py = sys.executable
lib = json.load(open(os.path.join(here, "..", "journals.json")))["journals"]
if "--list" in sys.argv:
    for j in sorted(lib, key=lambda j: j["priority"]):
        print(f'{j["priority"]}. {j["id"]:10s} {j["name"]}  [{j["publisher"]}]  fit: {j.get("fit_for_paper1","")}  access: {j["access"]}')
    sys.exit()
ap = argparse.ArgumentParser(); ap.add_argument("tex"); ap.add_argument("jid"); ap.add_argument("out")
ap.add_argument("--letters"); ap.add_argument("--highlights"); ap.add_argument("--extra", nargs="*", default=[]); ap.add_argument("--against", nargs="*", default=[]); ap.add_argument("--bib")
a = ap.parse_args(); J = {j["id"]: j for j in lib}[a.jid]
build = os.path.join(a.out, "_build", a.jid); pkg = os.path.join(a.out, f'{os.path.splitext(os.path.basename(a.tex))[0]}_{a.jid}')
def run(*c): return subprocess.run([py, *c], capture_output=True, text=True).stdout
pdf = run(os.path.join(here, "format_for.py"), a.tex, a.jid, build).strip().splitlines()[-1]; tex = pdf[:-4] + ".tex"
hl = None
if a.highlights:
    if a.highlights.endswith(".docx"):
        import docx; hl = os.path.join(build, "highlights.txt")
        open(hl, "w").write("\n".join(p.text.strip() for p in docx.Document(a.highlights).paragraphs if p.text.strip() and p.text.strip().lower() != "highlights"))
    else: hl = a.highlights
checks = run(os.path.join(here, "check_journal.py"), tex, pdf, a.jid, *( [hl] if hl else [] ))
bib = a.bib or next(iter(glob.glob(os.path.join(os.path.dirname(os.path.abspath(a.tex)), "*.bib"))), None)
refs = run(os.path.join(here, "verify_refs.py"), bib) if bib else "no .bib found\n"
ov = run(os.path.join(here, "overlap_check.py"), pdf, *(["--against", *a.against] if a.against else []))
style = run(os.path.join(here, "plain_style.py"), tex)
os.makedirs(os.path.join(pkg, "latex_source"), exist_ok=True)
shutil.copy(pdf, pkg)
for f in os.listdir(build):
    p = os.path.join(build, f)
    if f.endswith((".tex", ".bbl", ".bib", ".sty")) or f == "figures":
        (shutil.copytree(p, os.path.join(pkg, "latex_source", f), dirs_exist_ok=True) if os.path.isdir(p) else shutil.copy(p, os.path.join(pkg, "latex_source")))
letter = None
if a.letters:
    c = [f for f in glob.glob(os.path.join(a.letters, f"*Cover_Letter_{a.jid}.*"))]
    for f in c: shutil.copy(f, pkg)
    letter = bool(c)
for f in a.extra + ([a.highlights] if a.highlights else []): shutil.copy(f, pkg)
fails = [l for l in checks.splitlines() if l.startswith("FAIL")]
refbad = [l for l in refs.splitlines() if l.startswith(("MISMATCH", "FAILED"))]
unchecked = [l for l in refs.splitlines() if l.startswith("UNCHECKED")]
pages = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0]
R = [f"# {J['name']} ({a.jid}): submission report", "",
     f"**Verdict:** {'READY' if not fails and not refbad and letter is not False else 'NOT READY'}  ({len(fails)} rule failures, {len(refbad)} reference problems{f', {len(unchecked)} references not checked (rerun)' if unchecked else ''}, cover letter {'included' if letter else 'MISSING' if letter is False else 'not requested'})",
     f"Pages: {pages}. Template: {J['template']}. Access/fees: {J['access']}.", f"Scope: {J['scope']}", f"Fit: {J.get('fit_for_paper1','')}"]
if J.get("out_of_scope"): R += ["Out-of-scope topics listed by the journal: " + "; ".join(J["out_of_scope"])]
R += ["", "## Journal rules", "Rules marked 'unverified' are not confirmed on the journal's own guide; confirm them before upload.", "```", checks.strip(), "```",
      "## Rule library entry", "```"] + [f"{k}: {v.get('value', v) if isinstance(v, dict) else v}  [{'verified ' + v.get('checked','') if isinstance(v, dict) and v.get('verified') else 'unverified'}]" for k, v in J["rules"].items()] + ["```",
      "## References (Crossref)", "```", refs.strip(), "```", "## Text overlap", "```", ov.strip(), "```", "## Plain-writing check (advisory)", "```", style.strip(), "```",
      "## Still for the authors", "- Confirm unverified rules on the journal's Guide for Authors: " + J.get("guide_for_authors", ", ".join(J.get("sources", []))),
      "- Each author confirms the AI declaration and CRediT are true.", "- Submit to this journal only."]
open(os.path.join(pkg, "REPORT.md"), "w").write("\n".join(R) + "\n")
print(pkg); print("\n".join(R[:3]))
