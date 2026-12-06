#!/bin/sh
# share/ocr-pdf/VERSION is the only place the version lives. Fail if a script
# hard-codes one again or the in-repo formula copy comes back.
status=0
if grep -nE '^[[:space:]]*VERSION=[0-9]' bin/*; then
  echo "error: hard-coded VERSION= in bin/ above; read share/ocr-pdf/VERSION instead" >&2
  status=1
fi
if [ -e packaging/homebrew/ocr-pdf.rb ]; then
  echo "error: packaging/homebrew/ocr-pdf.rb is back; the formula lives only in btafssp/homebrew-tap" >&2
  status=1
fi
if ! grep -qxE '[0-9]+\.[0-9]+\.[0-9]+' share/ocr-pdf/VERSION; then
  echo "error: share/ocr-pdf/VERSION must hold one X.Y.Z line" >&2
  status=1
fi
exit $status
