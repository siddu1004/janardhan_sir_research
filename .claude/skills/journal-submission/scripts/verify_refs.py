"""Check every bib entry that has a DOI against Crossref: the DOI must resolve and its title must match the bib title.
Usage: python3 verify_refs.py refs.bib"""
import json, re, sys, time, urllib.parse, urllib.request, difflib
b = open(sys.argv[1]).read()
def norm(t): return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[{}\\]", "", t).lower()).strip()
for e in re.finditer(r"@\w+\{([^,]+),(.*?)\n\}", b, re.S):
    key, body = e.group(1), e.group(2)
    doi = re.search(r"doi\s*=\s*[{\"]([^}\"]+)", body, re.I); title = re.search(r"title\s*=\s*[{\"](.+?)[}\"],?\s*\n", body, re.I | re.S)
    if not doi: print(f"NO DOI   {key}"); continue
    try:
        u = urllib.request.Request("https://api.crossref.org/works/" + urllib.parse.quote(doi.group(1).strip()), headers={"User-Agent": "verify-refs"})
        try: r = json.load(urllib.request.urlopen(u, timeout=20))["message"]
        except Exception: time.sleep(3); r = json.load(urllib.request.urlopen(u, timeout=20))["message"]  # one retry: Crossref rate-limits
        ct = (r.get("title") or [""])[0]; sim = difflib.SequenceMatcher(None, norm(ct), norm(title.group(1) if title else "")).ratio()
        print(f"{'OK      ' if sim > 0.85 else 'MISMATCH'} {key}  ({sim:.2f})" + ("" if sim > 0.85 else f"  crossref: {ct[:90]}"))
    except Exception as ex:
        print(f"FAILED   {key}: {doi.group(1)} ({type(ex).__name__})")
