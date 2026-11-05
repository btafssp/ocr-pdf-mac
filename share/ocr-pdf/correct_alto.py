#!/usr/bin/env python3
"""Post-correct Kraken ALTO String CONTENT with hunspell + OCR confusion rules.

Usage:
  correct_alto.py ALTO_DIR LANGS [--dicts-root DIR] [--hunspell BIN]

LANGS is the picker string, e.g. lat+ita or eng. Only codes we have
dictionaries for are used (lat, eng, deu, spa, ita, fra).

Conservative by design: known OCR confusions first; hunspell suggestions
only when edit-distance/OCR-subst is tiny; word-splitting only for long
tokens that fail the dictionary and split cleanly into two long hits.

Edits ALTO XML in place. Prints a one-line summary to stderr.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

LANG_MAP = {
    "lat": ("la", "la"),
    "eng": ("en", "en_US"),
    "deu": ("de", "de_DE_frami"),
    "spa": ("es", "es_ES"),
    "ita": ("it", "it_IT"),
    "fra": ("fr", "fr"),
}

# High-confidence Latin OCR confusions (applied before hunspell when lat is on).
LATIN_CONFUSIONS = {
    "luris": "Iuris",
    "lur": "Iur",
    "lustinianus": "Iustinianus",
    "lustinia": "Iustinia",
    "lustini": "Iustini",
    "ctiam": "etiam",
    "ctiamque": "etiamque",
    "quac": "quae",
    "codificabionis": "codificationis",
    "peculiareni": "peculiarem",
    "maxiniis": "maximis",
    "eademque": "eademque",
}

OCR_SUBS = (
    ("l", "I"), ("I", "l"), ("l", "i"), ("i", "l"),
    ("c", "e"), ("e", "c"), ("rn", "m"), ("m", "rn"),
    ("cl", "d"), ("d", "cl"), ("vv", "w"), ("w", "vv"),
    ("ii", "u"), ("u", "ii"),
)

TOKEN_RE = re.compile(
    r"^([^\w]*)([\w\u00ac\u00ad\-']+)([^\w]*)$",
    re.UNICODE,
)
ROMAN_RE = re.compile(r"^[IVXLCDMivxlcdm]+\.?$")
SKIP_EXACT = {"PP", "Pp", "pp", "IX", "II", "III", "IV", "VI", "VII", "VIII", "XI", "XII"}


def tag(el: ET.Element) -> str:
    return el.tag.split("}")[-1]


def find_dicts_root(explicit: str | None) -> Path:
    if explicit and Path(explicit).is_dir():
        return Path(explicit)
    env = os.environ.get("OCR_PDF_DICTS")
    if env and Path(env).is_dir():
        return Path(env)
    here = Path(__file__).resolve().parent / "dicts"
    for c in (
        here,
        Path.home() / "Developer/ocr-pdf-mac/share/ocr-pdf/dicts",
        Path("/opt/homebrew/share/ocr-pdf/dicts"),
        Path.home() / "Library/Application Support/pdf_inbox_pipeline/dicts",
    ):
        if c.is_dir():
            return c
    raise SystemExit("correct_alto: no dicts root found")


def resolve_dic(root: Path, code: str) -> Path | None:
    sub, dname = LANG_MAP[code]
    for name in (
        f"{dname}.dic",
        "la.dic",
        "en_US.dic",
        "de_DE_frami.dic",
        "de_DE.dic",
        "es_ES.dic",
        "it_IT.dic",
        "fr.dic",
    ):
        p = root / sub / name
        if p.is_file():
            return p
    return None


class HunspellDict:
    def __init__(self, hunspell: str, dic: Path, code: str):
        self.code = code
        self.stem = str(dic)[:-4] if dic.name.endswith(".dic") else str(dic)
        self._hunspell = hunspell
        self._ok: dict[str, bool] = {}
        self._sug: dict[str, list[str]] = {}
        self.words = self._load_stems(Path(self.stem + ".dic"))

    @staticmethod
    def _load_stems(dic: Path) -> set[str]:
        out: set[str] = set()
        try:
            with dic.open("r", encoding="utf-8", errors="replace") as f:
                next(f, None)
                for line in f:
                    w = line.strip().split("/", 1)[0]
                    if len(w) >= 4:  # ignore tiny stems — they cause false splits
                        out.add(w)
                        out.add(w.lower())
        except OSError:
            pass
        return out

    def check_many(self, words: list[str]) -> None:
        need = [w for w in dict.fromkeys(words) if w and w not in self._ok]
        if not need:
            return
        payload = "\n".join(need) + "\n"
        try:
            proc = subprocess.run(
                [self._hunspell, "-a", "-d", self.stem],
                input=payload,
                capture_output=True,
                text=True,
                timeout=180,
                env={**os.environ, "LANG": "en_US.UTF-8"},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"correct_alto: hunspell failed ({self.code}): {exc}", file=sys.stderr)
            for w in need:
                self._ok[w] = True
            return
        lines = [ln for ln in proc.stdout.splitlines() if ln and not ln.startswith("@")]
        i = 0
        for ln in lines:
            if i >= len(need):
                break
            w = need[i]
            if ln[0] in "*+-":
                self._ok[w] = True
                self._sug[w] = []
                i += 1
            elif ln[0] in "&#?":
                self._ok[w] = False
                if ln.startswith("&") and ":" in ln:
                    self._sug[w] = [s.strip() for s in ln.split(":", 1)[1].split(",") if s.strip()]
                else:
                    self._sug[w] = []
                i += 1

    def ok(self, w: str) -> bool:
        return self._ok.get(w, self._ok.get(w.lower(), False))

    def suggestions(self, w: str) -> list[str]:
        return self._sug.get(w, [])


def mirror_case(src: str, repl: str) -> str:
    if not src:
        return repl
    if src.isupper():
        return repl.upper()
    if src[0].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


def apply_confusion(core: str, confusions: dict[str, str]) -> str | None:
    hit = confusions.get(core) or confusions.get(core.lower())
    if not hit:
        return None
    return mirror_case(core, hit)


def _lev(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(cur[j - 1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def ocr_close(a: str, b: str) -> bool:
    """Strict: one OCR-substitution or Levenshtein ≤ 1."""
    if a == b:
        return True
    al, bl = a.lower(), b.lower()
    if al == bl:
        return True
    if abs(len(al) - len(bl)) > 1:
        return False
    for x, y in OCR_SUBS:
        if al.replace(x, y, 1) == bl:
            return True
    return _lev(al, bl) <= 1


def split_two(token: str, wordset: set[str]) -> str | None:
    """Only bipartition into two long dictionary hits."""
    n = len(token)
    if n < 16 or n > 48:
        return None
    low = token.lower()
    # prefer splits near the middle
    candidates = []
    for i in range(6, n - 5):
        left, right = low[:i], low[i:]
        if left in wordset and right in wordset:
            candidates.append((abs(i - n // 2), i))
    if not candidates:
        return None
    candidates.sort()
    i = candidates[0][1]
    return token[:i] + " " + token[i:]


def correct_token(raw: str, dicts: list[HunspellDict], confusions: dict[str, str]) -> tuple[str, str | None]:
    m = TOKEN_RE.match(raw)
    if not m:
        return raw, None
    pre, core, post = m.group(1), m.group(2), m.group(3)
    if not core or core.isdigit() or core in SKIP_EXACT or ROMAN_RE.match(core):
        return raw, None

    # Soft / line-end hyphen: confusion on stem only
    if core.endswith(("\u00ac", "\u00ad", "-")) and len(core) > 1:
        stem, hy = core[:-1], core[-1]
        if confusions:
            fixed = apply_confusion(stem, confusions)
            if fixed and fixed != stem:
                return f"{pre}{fixed}{hy}{post}", "confusion"
        return raw, None

    if confusions:
        fixed = apply_confusion(core, confusions)
        if fixed and fixed != core:
            return f"{pre}{fixed}{post}", "confusion"

    if len(core) < 5:
        return raw, None

    if any(d.ok(core) or d.ok(core.lower()) for d in dicts):
        return raw, None

    # Bipartite split for long unknowns (both parts must be long stem hits)
    for d in dicts:
        split = split_two(core, d.words)
        if split:
            return f"{pre}{split}{post}", "split"

    # Generate OCR-substitution variants and keep the first that hunspell accepts.
    # (Do NOT trust hunspell's own suggestion list — it rewrites valid Latin forms.)
    variants = []
    for x, y in OCR_SUBS:
        if x in core:
            variants.append(core.replace(x, y, 1))
        if x in core.lower() and core != core.lower():
            variants.append(mirror_case(core, core.lower().replace(x, y, 1)))
    # dedupe
    seen = set()
    uniq = []
    for v in variants:
        if v not in seen and v != core:
            seen.add(v)
            uniq.append(v)
    if uniq:
        for d in dicts:
            d.check_many(uniq + [u.lower() for u in uniq])
        for v in uniq:
            if any(ch.isdigit() for ch in v):
                continue
            if any(d.ok(v) or d.ok(v.lower()) for d in dicts):
                return f"{pre}{v}{post}", "ocr-subst"

    return raw, None


def process_alto(path: Path, dicts: list[HunspellDict], confusions: dict[str, str]) -> tuple[int, int]:
    tree = ET.parse(path)
    root = tree.getroot()
    nodes = []
    cores = []
    for el in root.iter():
        if tag(el) != "String":
            continue
        content = el.get("CONTENT")
        if not content:
            continue
        m = TOKEN_RE.match(content)
        core = m.group(2) if m else content
        nodes.append(el)
        cores.extend([core, core.lower()])
    for d in dicts:
        d.check_many(cores)

    changed = 0
    for el in nodes:
        old = el.get("CONTENT") or ""
        new, reason = correct_token(old, dicts, confusions)
        if reason and new != old:
            el.set("CONTENT", new)
            changed += 1
    if changed:
        tree.write(path, encoding="UTF-8", xml_declaration=True)
    return len(nodes), changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("alto_dir")
    ap.add_argument("langs")
    ap.add_argument("--dicts-root", default=None)
    ap.add_argument("--hunspell", default=os.environ.get("HUNSPELL", "hunspell"))
    args = ap.parse_args()

    codes = [c.strip().lower() for c in re.split(r"[+|,\s]+", args.langs) if c.strip()]
    codes = [c for c in codes if c in LANG_MAP]
    if not codes:
        print(f"correct_alto: no supported langs in {args.langs!r}; skip", file=sys.stderr)
        return 0

    root = find_dicts_root(args.dicts_root)
    hunspell = args.hunspell
    if not Path(hunspell).is_file():
        hunspell = shutil.which(hunspell) or shutil.which("hunspell") or hunspell
    if not Path(hunspell).is_file():
        print("correct_alto: hunspell binary not found; skip", file=sys.stderr)
        return 0

    dicts: list[HunspellDict] = []
    for code in codes:
        dic = resolve_dic(root, code)
        if not dic:
            print(f"correct_alto: missing dict for {code} under {root}", file=sys.stderr)
            continue
        dicts.append(HunspellDict(hunspell, dic, code))
    if not dicts:
        print("correct_alto: no dictionaries loaded; skip", file=sys.stderr)
        return 0

    confusions = dict(LATIN_CONFUSIONS) if "lat" in codes else {}
    alto_dir = Path(args.alto_dir)
    files = sorted(alto_dir.glob("*.xml"))
    total_n = total_ch = 0
    for f in files:
        n, ch = process_alto(f, dicts, confusions)
        total_n += n
        total_ch += ch
    print(
        f"correct_alto: langs={'+'.join(codes)} files={len(files)} "
        f"strings={total_n} changed={total_ch}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
