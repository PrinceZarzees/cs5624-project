#!/bin/bash
# Push this report folder to the team's Overleaf project via Overleaf's Git integration.
# Usage: bash scripts/push_to_overleaf.sh
# When git asks:  Username = git   Password = your Overleaf Git token
#   (Overleaf -> Account Settings -> Git integration -> Generate token)
set -e
ID=6b18d3cc95fb4da4914b53ac
SRC="$(cd "$(dirname "$0")/.." && pwd)"
W="$HOME/.overleaf_sync/$ID"

bash "$SRC/scripts/sync_tables.sh"
if [ -d "$W/.git" ]; then git -C "$W" pull -q; else mkdir -p "$(dirname "$W")"; git clone -q "https://git.overleaf.com/$ID" "$W"; fi

cp "$SRC"/{report.tex,acl.sty,acl_natbib.bst,yourbib.bib} "$W"/
mkdir -p "$W/figs" "$W/tables"
cp "$SRC"/figs/* "$W/figs/"; cp "$SRC"/tables/* "$W/tables/"

cd "$W"; git add -A
echo; echo "Changes that will be sent to Overleaf:"; git status --short
if git diff --cached --quiet; then echo "Nothing to update."; exit 0; fi
echo; echo "WARNING: this overwrites report.tex etc. on Overleaf. Edits made on Overleaf since the"
echo "last sync are replaced (they stay in Overleaf's history)."
read -r -p "Push to Overleaf? [y/N] " ok
[ "$ok" = "y" ] || { echo "Cancelled; nothing pushed."; git reset -q; exit 1; }
git commit -q -m "Update report from cs5624-zarzees/latex_final_report"
git push -q && echo "Done: https://www.overleaf.com/project/$ID"
