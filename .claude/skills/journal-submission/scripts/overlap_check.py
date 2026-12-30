"""Text-overlap (plagiarism) self-check. It is not a replacement for the journal's iThenticate/Crossref Similarity Check.
Usage: python3 overlap_check.py <manuscript.pdf> [--bib refs.bib] [--against other.pdf ...] [--n 8]
Compares word 8-grams of the manuscript with:
  --against  other documents (e.g. the authors' other paper, a thesis) -> self-overlap
  --bib      abstracts of the cited works fetched from OpenAlex by DOI or title -> overlap with sources
Prints the share of the manuscript's 8-grams found in each source and the longest shared passages."""
import argparse, json, re, subprocess, urllib.parse, urllib.request
ap = argparse.ArgumentParser(); ap.add_argument("pdf"); ap.add_argument("--bib"); ap.add_argument("--against", nargs="*", default=[]); ap.add_argument("--n", type=int, default=8)
a = ap.parse_args()
def text(p): return subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True).stdout if p.endswith(".pdf") else open(p).read()
def toks(t):
    t = re.sub(r"-\n", "", t); return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if not w.isdigit()]  # digits dropped: line numbers would match everywhere
def grams(w, n): return {tuple(w[i:i+n]) for i in range(len(w)-n+1)}
def passages(w, other, n):
    hits, i, out = [tuple(w[i:i+n]) in other for i in range(len(w)-n+1)], 0, []
    while i < len(hits):
        if hits[i]:
            j = i
            while j < len(hits) and hits[j]: j += 1
            out.append(" ".join(w[i:j+n-1])); i = j
        else: i += 1
    return sorted(out, key=len, reverse=True)
mw = toks(text(a.pdf)); mg = grams(mw, a.n)
def report(label, src_text):
    g = grams(toks(src_text), a.n); share = len(mg & g) / max(1, len(mg))
    ps = passages(mw, g, a.n)
    print(f"{share*100:5.1f}%  {label}")
    for p in ps[:3]:
        if len(p.split()) >= a.n + 4: print(f"        \"{p[:220]}\"")
for p in a.against: report(p, text(p))
if a.bib:
    b = open(a.bib).read()
    for e in re.finditer(r"@\w+\{([^,]+),(.*?)\n\}", b, re.S):
        key, body = e.group(1), e.group(2)
        doi = re.search(r"doi\s*=\s*[{\"]([^}\"]+)", body, re.I); title = re.search(r"title\s*=\s*[{\"](.+?)[}\"],?\s*\n", body, re.I | re.S)
        try:
            if doi: url = "https://api.openalex.org/works/doi:" + urllib.parse.quote(doi.group(1).strip())
            elif title: url = "https://api.openalex.org/works?per-page=1&search=" + urllib.parse.quote(re.sub(r"[{}]", "", title.group(1))[:200])
            else: continue
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "overlap-check"}), timeout=20))
            w = r["results"][0] if "results" in r else r
            inv = w.get("abstract_inverted_index") or {}
            if not inv: print(f"   --  {key}: no abstract available"); continue
            pos = sorted((i, t) for t, ii in inv.items() for i in ii)
            report(f"{key} (abstract)", " ".join(t for _, t in pos))
        except Exception as ex:
            print(f"   ??  {key}: lookup failed ({type(ex).__name__})")
