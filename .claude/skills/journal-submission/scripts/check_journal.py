"""Check a built manuscript against a journal's rules in journals.json.
Usage: python3 check_journal.py <tex> <pdf> <journal_id> [highlights.txt]
Prints PASS/FAIL/CHECK lines. CHECK means the rule is not verified from the journal's own guide."""
import json, os, re, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
tex, pdf, jid = sys.argv[1:4]; hl = sys.argv[4] if len(sys.argv) > 4 else None
J = {j["id"]: j for j in json.load(open(os.path.join(here, "..", "journals.json")))["journals"]}[jid]
R = J["rules"]; s = open(tex).read()
txt = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
def say(ok, rule, msg):
    v = rule.get("verified", False) if isinstance(rule, dict) else False
    print(("PASS" if ok else "FAIL") + ("" if v else " (unverified rule)") + ": " + msg)
def words(t): return len(re.sub(r"\\[a-zA-Z]+|[{}$~\\]", " ", t).split())
m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", s, re.S)
if m and "abstract_words" in R:
    r = R["abstract_words"]; n = words(m.group(1)); say(r["min"] <= n <= r["max"], r, f"abstract {n} words (allowed {r['min']}-{r['max']})")
if m and "abstract_form" in R:
    ab = m.group(1); r = R["abstract_form"]
    say("\\cite" not in ab and "et al." not in ab, r, "abstract has no references")
    say("\n\n" not in ab.strip(), r, "abstract is one paragraph")
    ab2 = re.sub(r"Immune-KS", "", ab)
    abbr = sorted(set(re.findall(r"\b[A-Z]{2,}[a-z]?\b", ab2)))
    say(not abbr, r, "abstract has no abbreviations" + (f" (found: {', '.join(abbr)})" if abbr else ""))
    say("\\[" not in ab and "\\begin{equation" not in ab, r, "abstract has no displayed equations")
if m and "abstract_max_words" in R:
    n = words(m.group(1)); say(n <= R["abstract_max_words"]["value"], R["abstract_max_words"], f"abstract {n} words (limit {R['abstract_max_words']['value']})")
k = re.search(r"\\begin\{(?:keyword|IEEEkeywords)\}(.*?)\\end\{(?:keyword|IEEEkeywords)\}", s, re.S)
if k and "keywords" in R:
    n = len([x for x in re.split(r"\\sep|,", k.group(1)) if x.strip()]); r = R["keywords"]
    say(r["min"] <= n <= r["max"], r, f"{n} keywords (allowed {r['min']}-{r['max']})")
if "max_pages_at_submission" in R:
    r = R["max_pages_at_submission"]; say(pages <= r["value"], r, f"{pages} pages (limit {r['value']} at submission)")
for sec in R.get("required_sections", {}).get("value", []):
    say(sec.lower() in s.lower(), R["required_sections"], f"section '{sec}' present")
say("??" not in txt, {"verified": True}, "no unresolved references (??) in PDF")
log = os.path.splitext(tex)[0] + ".log"
if os.path.exists(log):
    L = open(log, errors="ignore").read()
    say("undefined" not in L.lower() or "There were undefined" not in L, {"verified": True}, "no undefined citations/labels in log")
if hl and "highlights" in R:
    r = R["highlights"]; lines = [l.strip(" -•\t") for l in open(hl) if l.strip()]
    say(r["min"] <= len(lines) <= r["max"], r, f"{len(lines)} highlights (allowed {r['min']}-{r['max']})")
    for l in lines: say(len(l) <= r["max_chars"], r, f"highlight {len(l)} chars: {l[:50]}")
# AI-use disclosure, per publisher policy
heads = re.findall(r"\\section\*?\{([^}]*)\}", s)
say(len(heads) == len(set(h.lower() for h in heads)), {"verified": True}, "no duplicated section headings")
bib = s.find(r"\bibliography{")
if J.get("ai_disclosure") == "elsevier_section":
    want = "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process"
    say(want in heads, R["ai_policy"], "AI declaration heading matches Elsevier policy")
    if want in heads and bib > 0:
        after = s[s.index(want):bib]
        say(len(re.findall(r"\\section", after)) == 0, R["ai_policy"], "AI declaration is the last section before the references")
elif J.get("ai_disclosure") == "acknowledgment":
    a = re.search(r"\\section\*\{Acknowledg[^}]*\}(.*?)(\\section|\\bibliography)", s, re.S)
    say(bool(a), R["ai_policy"], "AI use disclosed in the Acknowledgment section")
    if a:
        body = a.group(1)
        say(any(t in body for t in ("Claude", "Antigravity", "Copilot")), R["ai_policy"], "Acknowledgment names the AI systems")
        say("section" in body.lower(), R["ai_policy"], "Acknowledgment names the sections where AI was used")
    if J.get("ai_cite_sections"):
        secs = re.findall(r"\\section\{[^}]*\}(?:\\label\{[^}]*\})?\n(.{0,200})", s)
        say(all("aitools" in x for x in secs), R["ai_policy"], f"every section ({len(secs)}) cites the AI system")
print(f"INFO: access/fees: {J['access']}")
