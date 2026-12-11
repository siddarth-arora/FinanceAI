"""Word count of the main text (Introduction to Conclusion, floats and display math excluded)
and the number of distinct cited references: python paper/draft/experiments/count_words.py"""

import re
from pathlib import Path

TEX = (Path(__file__).resolve().parents[1] / "main.tex").read_text(encoding="utf-8")
BS = "\\"


def words(s: str) -> int:
    s = re.sub(r"(?<!" + re.escape(BS) + r")%.*", "", s)  # comments only, not \%
    s = re.sub(r"\$[^$]*\$", "X", s)
    s = re.sub(re.escape(BS) + r"(cite[pt]?|ref|label|eqref)\{[^}]*\}", "", s)
    s = re.sub(re.escape(BS) + r"[a-zA-Z]+\*?(\[[^]]*\])?", "", s)
    s = re.sub(r"[{}~]", " ", s)
    return len(re.findall(r"[A-Za-z0-9][\w'.,%-]*", s))


keys = set()
for group in re.findall(re.escape(BS) + r"cite[pt]?\{([^}]*)\}", TEX):
    keys |= {k.strip() for k in group.split(",")}
print("distinct cited references:", len(keys))

body = TEX[TEX.index(BS + "section{Introduction}"):TEX.index(BS + "section*{Declaration")]
body = re.sub(re.escape(BS) + r"begin\{(figure|table)\}.*?" + re.escape(BS) + r"end\{\1\}", "", body, flags=re.S)
body = re.sub(re.escape(BS) + r"begin\{(equation|align)\}.*?" + re.escape(BS) + r"end\{\1\}", "", body, flags=re.S)
parts = re.split(re.escape(BS) + r"section\{([^}]*)\}", body)
total = 0
for name, text in zip(parts[1::2], parts[2::2]):
    sub = re.split(re.escape(BS) + r"subsection\{([^}]*)\}", text)
    n = words(text)
    total += n
    print(f"{name[:38]:40}{n:6}", " ".join(f"[{s[:22]}: {words(x)}]" for s, x in zip(sub[1::2], sub[2::2])))
print("main text total:", total)
abstract = TEX[TEX.index(BS + "begin{abstract}"):TEX.index(BS + "end{abstract}")]
print("abstract:", words(abstract))
