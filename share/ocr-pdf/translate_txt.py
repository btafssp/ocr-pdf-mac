#!/usr/bin/env python3
"""Offline OCR-text -> English. Usage: translate_txt.py LANG IN.txt OUT.txt [--models DIR]
LANG: ita|fra|spa|deu (primary picker code). Argos packages via CTranslate2.
Latin is handled separately by fm_text.py; no Opus model is required."""
import os, re, sys, unicodedata
import ctranslate2

ARGOS = {"ita": "argos-it_en", "fra": "argos-fr_en", "spa": "argos-es_en", "deu": "argos-de_en"}

def sentences(text):
    # rejoin hyphenated line breaks, flatten lines inside paragraphs
    text = re.sub(r"(\w)[-\u00ad¬]\n(\w)", r"\1\2", text)
    for para in re.split(r"\n\s*\n", text):
        para = re.sub(r"\s+", " ", para).strip()
        if not para:
            yield None; continue
        for s in re.split(r"(?<=[.!?;:])\s+(?=[A-ZÀ-Ý\"'«(])", para):
            while len(s) > 400:  # keep inputs short for the model
                cut = s.rfind(" ", 0, 400); cut = cut if cut > 0 else 400
                yield s[:cut]; s = s[cut:].strip()
            if s: yield s
        yield None  # paragraph break

class SP:
    def __init__(self, src, tgt=None):
        import sentencepiece as spm
        self.s = spm.SentencePieceProcessor(model_file=src)
        self.t = spm.SentencePieceProcessor(model_file=tgt or src)
    def enc(self, x): return self.s.encode(x, out_type=str)
    def dec(self, toks): return self.t.decode(toks)

class BPE:
    def __init__(self, path, lang):
        from sacremoses import MosesTokenizer, MosesDetokenizer
        from subword_nmt.apply_bpe import BPE as B
        self.tok, self.det = MosesTokenizer(lang=lang), MosesDetokenizer(lang="en")
        with open(path, encoding="utf-8") as f: self.b = B(f)
    def enc(self, x): return self.b.process_line(self.tok.tokenize(x, return_str=True, escape=False)).split()
    def dec(self, toks): return self.det.detokenize(" ".join(toks).replace("@@ ", "").replace("@@", "").split())

def load(lang, root):
    d = os.path.join(root, ARGOS[lang])
    tr = ctranslate2.Translator(os.path.join(d, "model"), device="cpu")
    sp = os.path.join(d, "sentencepiece.model")
    return tr, (SP(sp) if os.path.exists(sp) else BPE(os.path.join(d, "bpe.model"), lang[:2] if lang != "spa" else "es"))

def main():
    a = sys.argv[1:]
    root = os.path.expanduser("~/Library/Application Support/ocr-pdf/translate/models")
    if "--models" in a: i = a.index("--models"); root = a[i+1]; del a[i:i+2]
    lang, src, dst = a
    if lang not in ARGOS: sys.exit(f"translate: no model for {lang}")
    tr, tk = load(lang, root)
    text = unicodedata.normalize("NFC", open(src, encoding="utf-8").read())
    if not text.strip(): sys.exit("translate: source text is empty")
    items = list(sentences(text))
    segs = [s for s in items if s]
    toks = [tk.enc(s) for s in segs]
    res = tr.translate_batch(toks, beam_size=4, max_batch_size=32, max_decoding_length=512) if toks else []
    outs = iter(tk.dec([t for t in r.hypotheses[0] if t != "</s>"]) for r in res)
    paras, cur = [], []
    for s in items:
        if s is None:
            if cur: paras.append(" ".join(cur)); cur = []
        else: cur.append(next(outs))
    if cur: paras.append(" ".join(cur))
    with open(dst + ".part", "w", encoding="utf-8") as f: f.write("\n\n".join(paras) + "\n")
    os.replace(dst + ".part", dst)

if __name__ == "__main__": main()
