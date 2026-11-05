#!/usr/bin/env python3
"""Extractive English abstract from an .en.txt. Stdlib only.

Usage: abstract_txt.py IN.en.txt OUT.abstract.txt

Scores sentences by non-stopword term frequency, keeps the highest-scoring
ones in document order, and targets roughly 8–12% of the source (capped).
No network, no ML models.
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata

STOP = frozenset("""
a about above after again against all am an and any are as at be because been
before being below between both but by can could did do does doing down during
each few for from further had has have having he her here hers herself him
himself his how i if in into is it its itself just me more most my myself no
nor not now of off on once only or other our ours ourselves out over own same
she should so some such than that the their theirs them themselves then there
these they this those through to too under until up very was we were what when
where which while who whom why will with would you your yours yourself
yourselves
""".split())

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[\"'“‘(\[]?[A-Z0-9])")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)[-\u00ad¬]\n(\w)", r"\1\2", text)
    return text.strip()


def paragraphs(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def sentences_of(para: str) -> list[str]:
    parts = SENT_SPLIT.split(para) if para else []
    out: list[str] = []
    for s in parts:
        s = s.strip()
        if not s:
            continue
        # Keep very long runs from becoming one monster sentence.
        while len(s) > 600:
            cut = s.rfind(" ", 0, 600)
            cut = cut if cut > 200 else 600
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if s:
            out.append(s)
    return out


def tokens(s: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(s)]


def content_words(s: str) -> list[str]:
    return [w for w in tokens(s) if w not in STOP and len(w) > 2]


def target_count(n_sents: int, n_words: int) -> int:
    if n_sents <= 0:
        return 0
    if n_sents <= 3 or n_words < 80:
        return n_sents
    # About 10% of sentences; keep 3–10 for typical OCR pages.
    return min(n_sents, max(3, min(10, round(n_sents * 0.10))))


def summarize(text: str) -> str:
    text = normalize(text)
    if not text:
        return ""
    sents: list[str] = []
    for para in paragraphs(text):
        sents.extend(sentences_of(para))
    if not sents:
        body = text[:1200].strip()
        return body + ("\n" if not body.endswith("\n") else "")

    df: dict[str, int] = {}
    sent_cw: list[list[str]] = []
    for s in sents:
        cw = content_words(s)
        sent_cw.append(cw)
        for w in set(cw):
            df[w] = df.get(w, 0) + 1

    n = len(sents)
    scores: list[float] = []
    for i, cw in enumerate(sent_cw):
        if not cw:
            scores.append(0.0)
            continue
        tf: dict[str, int] = {}
        for w in cw:
            tf[w] = tf.get(w, 0) + 1
        score = sum(tf[w] * (1.0 + 0.15 * df.get(w, 1)) for w in tf) / (len(cw) ** 0.5)
        pos = 1.0 + 0.25 * (1.0 - i / max(1, n - 1))
        L = len(cw)
        length_pen = 0.35 if L < 4 else (0.7 if L > 40 else 1.0)
        scores.append(score * pos * length_pen)

    n_words = sum(len(tokens(s)) for s in sents)
    k = target_count(n, n_words)
    ranked = sorted(range(n), key=lambda i: scores[i], reverse=True)
    chosen: set[int] = set(ranked[:k])
    # Prefer also keeping the first informative sentence (title/lede).
    for i, s in enumerate(sents):
        if len(content_words(s)) >= 5:
            chosen.add(i)
            break
    if len(chosen) > k + 1:
        ordered = sorted(chosen, key=lambda i: scores[i], reverse=True)
        chosen = set(ordered[:k])
        for i, s in enumerate(sents):
            if len(content_words(s)) >= 5:
                chosen.add(i)
                break

    body = " ".join(sents[i] for i in sorted(chosen))
    words = body.split()
    if len(words) > 220:
        body = " ".join(words[:220]).rstrip(",;:") + "…"
    return body.strip() + "\n"


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: abstract_txt.py IN.en.txt OUT.abstract.txt")
    src, dst = sys.argv[1], sys.argv[2]
    text = open(src, encoding="utf-8").read()
    out = summarize(text)
    part = dst + ".part"
    with open(part, "w", encoding="utf-8") as f:
        f.write(out)
    os.replace(part, dst)


if __name__ == "__main__":
    main()
