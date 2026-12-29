#!/usr/bin/env bash
# Rebuild tables, reported numbers, and figures from the recorded data and compare the first two with the reference copies.
# Usage: reproduce.sh OUTPUT_DIR [--pdf] [--font-dir DIR]
set -euo pipefail
refuse(){ echo "$1. No file was written" >&2; exit 2; }
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
python="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
[[ $# -ge 1 ]] || refuse 'usage: reproduce.sh OUTPUT_DIR [--pdf] [--font-dir DIR]'
given="$1"; shift
pdf=0; fonts=''
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pdf) pdf=1; shift;;
    --font-dir) [[ $# -ge 2 && -d "$2" ]] || refuse 'the font directory does not exist'
                fonts="$(cd "$2" && pwd -P)"; shift 2;;
    *) refuse "unknown option $1";;
  esac
done
out="$("$python" "$root/paper/scripts/output_dir.py" "$root" "$given")" || refuse 'the output directory cannot be used'
mkdir -p "$out"
"$python" "$root/paper/scripts/make_tables.py" "$root/results" "$root/protocols/published_rq1.csv" --out "$out" --check
if [[ $pdf == 1 ]]; then
  cache="$(mktemp -d "${TMPDIR:-/tmp}/prexlog.XXXXXX")"; trap 'rm -rf "$cache"' EXIT
  export MPLCONFIGDIR="$cache"
  args=("$root/results" "$out/figures")
  if [[ -n "$fonts" ]]; then args+=(--font-dir "$fonts"); fi
  "$python" "$root/paper/figures/src/make_figures.py" "${args[@]}"
fi
echo "PASS results written to $out"
