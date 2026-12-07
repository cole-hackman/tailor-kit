#!/usr/bin/env bash
# Assemble the single-file artifact page from src/. Usage: tracker/build.sh
set -euo pipefail
cd "$(dirname "$0")"
out=internship-desk.html
{
  cat src/head.html
  printf '<style>\n'; cat src/styles.css; printf '</style>\n'
  printf '<div id="root"><div class="boot">Loading your internship desk…</div></div>\n'
  printf '<script>\n"use strict";\n'
  cat src/01-core.js src/02-today.js src/03-pipeline.js src/04-outcomes.js src/05-tune.js
  printf '</script>\n'
} > "$out"
echo "built $out ($(wc -c < "$out") bytes)"
