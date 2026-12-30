"""Check every bib entry that has a DOI against Crossref: the DOI must resolve and its title must match the bib title.
Usage: python3 verify_refs.py refs.bib"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request, difflib
b = open(sys.argv[1]).read()
def norm(t): return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[{}\\]", "", t).lower()).strip()
for e in re.finditer(r"@\w+\{([^,]+),(.*?)\n\}", b, re.S):
    key, body = e.group(1), e.group(2)
    doi = re.search(r"doi\s*=\s*[{\"]([^}\"]+)", body, re.I); title = re.search(r"title\s*=\s*[{\"](.+?)[}\"],?\s*\n", body, re.I | re.S)
    if not doi: print(f"NO DOI   {key}"); continue
    try:
        u = urllib.request.Request("https://api.crossref.org/works/" + urllib.parse.quote(doi.group(1).strip()), headers={"User-Agent": "verify-refs"})
        r = None
        for k in range(4):  # Crossref rate-limits bursts: back off and retry
            try: r = json.load(urllib.request.urlopen(u, timeout=20))["message"]; break
            except Exception:
                if k == 3: raise
                time.sleep(2 * (k + 1))
        time.sleep(0.3)
        ct = (r.get("title") or [""])[0]; sim = difflib.SequenceMatcher(None, norm(ct), norm(title.group(1) if title else "")).ratio()
        print(f"{'OK      ' if sim > 0.85 else 'MISMATCH'} {key}  ({sim:.2f})" + ("" if sim > 0.85 else f"  crossref: {ct[:90]}"))
    except urllib.error.HTTPError as ex:
        print(("FAILED   " if ex.code == 404 else "UNCHECKED") + f" {key}: {doi.group(1)} (HTTP {ex.code}{': DOI does not exist' if ex.code == 404 else ': Crossref busy, rerun'})")
    except Exception as ex:
        print(f"UNCHECKED {key}: {doi.group(1)} ({type(ex).__name__}: lookup failed, rerun)")
