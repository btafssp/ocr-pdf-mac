# Changelog

## 0.2.17

- Monthly updater smoke test looks for the in-place output `smoketest.pdf`
  (the pipeline no longer writes `smoketest_lat.pdf`), so a successful
  OCR is no longer reported as a failure.
- Rollback of a failed Kraken upgrade now uses `pip install --no-deps -r`
  (as the venv rebuild path already does), so kraken 7.1.1 can be
  reinstalled next to scipy 1.16.3.

## 0.2.16

- After a successful in-place replace, run `/usr/bin/chflags nohidden` on the
  OCR'd PDF so Finder will show it.
- Write the sibling work file as `name.ocr-tmp.pdf` instead of a leading-dot
  name. macOS marks dotfiles hidden, and `mv` was keeping that flag, so the
  finished file disappeared from Finder (seen on an iCloud Preview folder).

## 0.2.15

- Latin → English now uses on-device Apple `/usr/bin/fm respond --model system`,
  replacing Opus-MT. No Latin model download or translation venv is required.
  Italian / French / Spanish / German keep their offline Argos packages.
- Abstracts now use fm on the successful English sidecar, not extractive sentence
  scoring. Prompts require facts from the input only. Long texts are summarized
  in parts and hierarchically merged to stay within the model context.
- Bounded text chunks run concurrently through a real bash worker (default: all
  CPU cores; `FM_JOBS` overrides). Context-limit errors retry smaller chunks;
  results retain source order. `FM_CHUNK_CHARS` and `FM_TIMEOUT` tune batching.
- Missing fm / sidecar errors are logged without failing OCR. `TRANSLATE=0` and
  `ABSTRACT=0` still skip their stages. `abstract_txt.py` remains a manual fallback.

## 0.2.14

- After a successful offline `.en.txt`, also write `Name.abstract.txt` beside
  the PDF: an extractive English abstract of the `.en.txt` (stdlib only —
  sentence scoring by term frequency; no extra models). `ABSTRACT=0` skips;
  an abstract failure is logged/notified and never fails the OCR or the
  translation. Script: `share/ocr-pdf/abstract_txt.py`.

## 0.2.13

- Text-layer spacing: stop the invisible-text scale from making a word's
  trailing space overlap the next word (Preview/poppler were gluing tokens
  such as `DecretalesGregorii`). ALTO word boxes were already split; the
  glue was in the text-layer step.

## 0.2.12

- Offline English translation: after a successful OCR whose first picker
  language is lat/ita/fra/spa/deu, write `<output>.en.txt` (UTF-8) next to
  the PDF from the PDF's text layer. Latin uses Helsinki-NLP opus-mt-itc-en
  (CTranslate2 int8); ita/fra/spa/deu use Argos Translate packages run
  directly in CTranslate2. Models + venv live in
  `~/Library/Application Support/ocr-pdf/translate/`. `TRANSLATE=0` skips;
  a translation failure is logged/notified and never fails the OCR.

## 0.2.11

- Auto mode: when Auto picks Spectre/Gray/etc., notifications say so —
  short "Auto chose Spectre" after the decision, and the Starting banner
  becomes "Starting: N page(s), Auto→Spectre, languages …". Direct
  Spectre/Gray picks keep the old Starting text (no Auto→).
- Dictionary ALTO post-pass (`correct_alto.py`): after Kraken, when the
  language picker includes lat/eng/deu/spa/ita/fra, run hunspell over ALTO
  String CONTENT. Latin also gets a small OCR-confusion map (luris→Iuris,
  ctiam→etiam, …) and conservative split/suggest. Dicts live under
  `share/ocr-pdf/dicts/` (Karl Zeiler Latin; LibreOffice en/de/es/it/fr).
  `POSTCORRECT=0` skips. Kraken/CATMuS itself has no lexicon — langs never
  switch the recognizer.

## 0.2.10

- Image-mode dialog (like the language picker): Auto (default, preselected),
  Spectre, Gray, Black & white, Dither. Arrow keys / Return. Skipped when
  `MODE` is already a concrete value, when `OCR_MODE=…` is set, with
  `--mode=…`, or `NO_UI=1`. Batch asks once.
- Gray mode softened: no `autocontrast`; mild paper flatten (gentler than
  `graywhite`) so show-through does not read as gray “highlight” bars;
  default `JPEG_QUALITY` raised 32 → 55.

## 0.2.9

- `MODE=auto` (new default): samples a few pages and picks `spectre` (dark /
  high-contrast ink → 1-bit) or `gray` (light / washed / show-through → JPEG).
  Logs the metrics. Explicit `MODE=…` still overrides. Quick Action now runs
  `MODE=auto`. When auto chooses gray, `BLACKFILTER` is turned off so unpaper
  does not eat faint type.


## 0.2.0

- Smaller files: the invisible text layer embeds only the characters used on the page, in every mode.
- Optional `MODE=graywhite`: clean and OCR at 300 dpi, and save the page image at 260 dpi.
