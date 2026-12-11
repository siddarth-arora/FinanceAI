#!/bin/sh
# Build main.pdf with pdfLaTeX and BibTeX (the journal's toolchain).
# Usage: sh build.sh [path-to-TeX-bin-directory]
set -e
B="${1:-}"
[ -n "$B" ] && B="$B/"
"${B}pdflatex" -interaction=nonstopmode main.tex > /dev/null || true
"${B}bibtex" main
"${B}pdflatex" -interaction=nonstopmode main.tex > /dev/null || true
"${B}pdflatex" -interaction=nonstopmode main.tex > /dev/null || true
echo "errors:   $(grep -c '^!' main.log || true)"
echo "overfull: $(grep -c 'Overfull' main.log || true)"
echo "undefined: $(grep -c 'undefined' main.log || true)"
grep 'Output written' main.log
