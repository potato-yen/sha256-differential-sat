#!/bin/sh
# Convert a 1600x900 SVG to a one-page vector PDF with headless Chrome.
# Usage: svg2pdf.sh in.svg out.pdf
set -eu
in=$1
out=$2
chrome=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
dir=$(cd "$(dirname "$in")" && pwd)
src="$dir/$(basename "$in")"
mkdir -p "$(dirname "$out")"
outdir=$(cd "$(dirname "$out")" && pwd)
html="$outdir/$(basename "$out" .pdf).html"
cat > "$html" <<HTML
<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@page { size: 1600px 900px; margin: 0 }
html, body { margin: 0; padding: 0 }
img { display: block; width: 1600px; height: 900px }
</style></head><body><img src="file://$src"></body></html>
HTML
"$chrome" --headless --disable-gpu --no-pdf-header-footer \
  --allow-file-access-from-files --print-to-pdf="$outdir/$(basename "$out")" \
  "file://$html" >/dev/null 2>&1
rm -f "$html"
test -s "$out"
