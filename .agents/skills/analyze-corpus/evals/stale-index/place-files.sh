#!/usr/bin/env bash
set -eu
# A new PDF that the index does not contain yet: the index is really stale.
cp "data/pdfs/Ordre_du_jour_18-06-2026.pdf" "data/pdfs/Ordre_du_jour_02-07-2026.pdf"
# A date-only change: the text is the same, so it must not count as stale.
touch "data/pdfs/260520_TABLEAU_DELIBERATIONS_SIGNE.pdf"
