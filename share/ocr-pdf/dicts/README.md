# OCR PDF hunspell dictionaries

Used by `share/ocr-pdf/correct_alto.py` after Kraken, when the language
picker includes the matching code. Kraken/CATMuS-Print does **not** take a
language flag; these dictionaries only post-correct ALTO `String` CONTENT.

| Picker | Folder | Source |
|--------|--------|--------|
| lat | `la/` | Karl Zeiler / Jean-Pierre Sutto Latin (universal), GPL — LibreOffice extension 2013-03-31 |
| eng | `en/` | LibreOffice `en_US` |
| deu | `de/` | LibreOffice `de_DE_frami` |
| spa | `es/` | LibreOffice `es_ES` |
| ita | `it/` | LibreOffice `it_IT` |
| fra | `fr/` | LibreOffice `fr_FR` (`fr.aff` / `fr.dic`) |

Requires the `hunspell` binary (`brew install hunspell`). Symlinks are also
installed under `~/Library/Spelling/` so the system hunspell finds them.

`OCR_PDF_DICTS` overrides the dicts root. `POSTCORRECT=0` disables the pass.
