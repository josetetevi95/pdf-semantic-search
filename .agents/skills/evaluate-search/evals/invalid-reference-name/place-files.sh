#!/usr/bin/env bash
set -eu
cp -R "$(dirname "$0")/files/." .
# The real name of the AW Solutions PDF, so only Ordre_du_jour.pdf is wrong.
name="$(ls data/pdfs | grep '^AW Solutions')"
python3 - "$name" <<'EOF'
import json, sys, unicodedata
path = "data/eval/references.json"
refs = json.load(open(path))
refs[3]["document_name"] = unicodedata.normalize("NFC", sys.argv[1])
json.dump(refs, open(path, "w"), ensure_ascii=False, indent=2)
EOF
