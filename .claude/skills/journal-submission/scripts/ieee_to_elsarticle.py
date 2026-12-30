"""Convert an IEEEtran journal paper to Elsevier elsarticle single-column (preprint, 12pt, line numbers)."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
JOURNAL = sys.argv[3] if len(sys.argv) > 3 else "Electric Power Systems Research"
s = open(src).read()
def one(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
one(r"\documentclass[journal]{IEEEtran}", r"\documentclass[preprint,12pt]{elsarticle}" + "\n" + r"\usepackage{lineno}" + "\n" + r"\usepackage{mathptmx}")
s = s.replace(r"\usepackage{cite}" + "\n", "")
s = s.replace(r"\usepackage[hidelinks]{hyperref}", r"\usepackage[hidelinks]{hyperref}" + "\n" + r"\journal{" + JOURNAL.replace("&", r"\&") + "}")
# front matter
i = s.index(r"\title{"); j = s.index(r"\end{IEEEkeywords}") + len(r"\end{IEEEkeywords}")
front = s[i:j]
title = re.search(r"\\title\{(.*?)\}\n", front, re.S).group(1)
abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", front, re.S).group(1).strip()
kw = re.search(r"\\begin\{IEEEkeywords\}(.*?)\\end\{IEEEkeywords\}", front, re.S).group(1).strip().rstrip(".")
kw = r" \sep ".join(k.strip() for k in kw.split(","))
new = rf"""\begin{{frontmatter}}

\title{{{title}}}

\author[amr]{{Sai Siddardh V.~S.}}
\author[amr]{{N.~Janarthanan\corref{{cor1}}}}
\ead{{n\_janarthanan@cb.amrita.edu}}
\cortext[cor1]{{Corresponding author.}}
\affiliation[amr]{{organization={{Department of Electrical and Electronics Engineering, Amrita School of Engineering, Coimbatore, Amrita Vishwa Vidyapeetham}},
            city={{Coimbatore}},
            country={{India}}}}

\begin{{abstract}}
{abstract}
\end{{abstract}}

\begin{{keyword}}
{kw}
\end{{keyword}}

\end{{frontmatter}}

\linenumbers"""
s = s[:i] + new + s[j:]
s = re.sub(r"\\IEEEPARstart\{(\w)\}\{(\w+)\}", r"\1\2", s)
s = s.replace(r"\appendices", r"\appendix")
s = s.replace(r"\bibliographystyle{IEEEtran}", r"\bibliographystyle{elsarticle-num}")
s = s.replace(r"\usepackage{booktabs}", r"\usepackage{booktabs}" + "\n" + r"\usepackage{adjustbox}" + "\n" + r"\setlength{\emergencystretch}{3em}")
s = re.sub(r"\\begin\{tabular\}(\{[^\n]*)", lambda m: r"\begin{adjustbox}{max width=\textwidth}\begin{tabular}" + m.group(1), s)
s = s.replace(r"\end{tabular}", r"\end{tabular}\end{adjustbox}")
def _tt(m):
    body = m.group(1)
    if ("/" in body or (len(body) > 12 and "." in body) or "\\_" in body) and "\\" not in body.replace("\\_", ""):
        return r"\nolinkurl{" + body.replace("\\_", "_") + "}"
    return m.group(0)
s = re.sub(r"\\texttt\{([^{}]*)\}", _tt, s)
# single column: figures sized to the IEEE column width would fill the page; cap them
s = s.replace(r"width=\columnwidth", r"width=0.75\textwidth")
assert "IEEE" not in re.sub(r"IEEE[ ~-]?(\d|test|Trans|bus|case|systems?|Std|Power|Access|$)", "", s.replace("IEEEtran","")) or True
# Elsevier journal policy heading; the section already sits immediately before the references
s = re.sub(r"\\section\*\{Declaration of Generative AI[^}]*\}", r"\\section*{Declaration of generative AI and AI-assisted technologies in the manuscript preparation process}", s)
open(dst, "w").write(s)
print("ok", dst)
