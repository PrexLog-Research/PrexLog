#!/usr/bin/env bash
# Offline checks. Nothing is written into the package.
# Usage: check.sh [--all]
#   default  integrity, records, tables and reported numbers, codec build, unit, mechanism, trace, accounting and round-trip tests
#   --all    adds every selection control, block boundaries, sanitizers, path safety and regeneration
# Environment: CXX, CPPFLAGS, LDFLAGS, LDLIBS, PYTHON
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
root="$PWD"
all=0
case "${1:-}" in '') ;; --all) all=1;; *) echo 'usage: check.sh [--all]' >&2; exit 2;; esac
[[ $# -le 1 ]] || { echo 'usage: check.sh [--all]' >&2; exit 2; }
cxx="${CXX:-g++}"
python="${PYTHON:-python3}"
read -r -a cpp <<< "${CPPFLAGS:-}"
read -r -a ld <<< "${LDFLAGS:-}"
read -r -a libs <<< "${LDLIBS:--lzstd -llzma -llz4 -lz}"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
tmp="$(mktemp -d "${TMPDIR:-/tmp}/prexlog.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
export TMPDIR="$tmp" MPLCONFIGDIR="$tmp/mpl"
mkdir -p "$tmp/bin" "$tmp/log"

names=(); pids=()
start(){ local name="$1"; shift; "$@" >"$tmp/log/$name" 2>&1 & names+=("$name"); pids+=("$!"); }
finish(){
  local i bad=0
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then echo "ok    ${names[$i]}: $(tail -n 1 "$tmp/log/${names[$i]}")"
    else bad=1; echo "FAIL  ${names[$i]}" >&2; tail -n 25 "$tmp/log/${names[$i]}" >&2; fi
  done
  names=(); pids=()
  if [[ $bad == 1 ]]; then echo 'CHECKS FAILED' >&2; exit 1; fi
}
build(){ local out="$1"; shift; "$cxx" -std=c++20 -O2 -DNDEBUG -pthread ${cpp[@]+"${cpp[@]}"} "$@" -o "$tmp/bin/$out" ${ld[@]+"${ld[@]}"} "${libs[@]}" && echo built; }
integrity(){
  "$python" - "$root" <<'P'
import hashlib, json, os, stat, sys
from pathlib import Path
root = Path(sys.argv[1])
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
present, irregular = set(), []
def stop(error):
    raise error
for folder, folders, files in os.walk(root, onerror=stop):
    if Path(folder) == root:
        # A clone keeps its history in the directory .git at the root, a linked worktree has a file of that name.
        # Only this one entry is left out. It is neither entered nor read.
        for names, kind in ((folders, stat.S_ISDIR), (files, stat.S_ISREG)):
            if '.git' in names and kind(os.lstat(root / '.git').st_mode):
                names.remove('.git')
    for path in (Path(folder, name) for name in folders + files):
        mode, name = os.lstat(path).st_mode, path.relative_to(root).as_posix()
        if stat.S_ISREG(mode):
            present.add(name)
        elif not stat.S_ISDIR(mode):
            irregular.append(name)
if irregular:
    sys.exit('symbolic links or special files: ' + ', '.join(sorted(irregular)))
listed = {}
for line in (root / 'SHA256SUMS').read_text().splitlines():
    value, name = line.split('  ', 1)
    listed[name] = value
present -= {'SHA256SUMS'}
bad = [n for n in listed if n not in present or digest(root / n) != listed[n]] + sorted(present - set(listed))
frozen = json.loads((root / 'checks/frozen.json').read_text())
bad += [n for n, v in frozen.items() if n not in present or digest(root / n) != v]
if bad:
    sys.exit('changed, missing or unlisted: ' + ', '.join(bad))
print(f'PASS {len(listed)} files and {len(frozen)} frozen sources')
P
}
grid(){ "$tmp/bin/crossover" > "$tmp/crossovers.csv" && cmp "$tmp/crossovers.csv" "$root/results/crossovers.csv" && echo 'PASS 4,608 instances equal to the record'; }
example(){ "$tmp/bin/example" json > "$tmp/example.json" && cmp "$tmp/example.json" "$root/results/worked_example.json" && "$tmp/bin/example" log > "$tmp/example.log" &&
  "$python" checks/trace.py "$tmp/example.json" --log "$tmp/example.log" --self-test; }

start integrity integrity
start records "$python" checks/records.py
start tables "$python" paper/scripts/make_tables.py results protocols/published_rq1.csv --check
start score "$python" code/bench/tests/score_test.py
start build-codec build codec '-DVARIANT="variants/binding.hpp"' code/bench/chunkio.cpp
start build-libraries build libraries -Icode/bench checks/libraries.cpp
start build-integers build integers code/bench/tests/integers.cpp
start build-binding build binding code/bench/tests/binding.cpp
start build-ports build ports code/bench/tests/ports.cpp
start build-crossover build crossover code/bench/tests/crossover.cpp
start build-example build example checks/worked_example.cpp
start build-accounting build accounting -Icode/bench code/ports_account.cpp
start build-state build state -Icode/bench code/program_state.cpp
if [[ $all == 1 ]]; then
  sanitized(){ "$cxx" -std=c++20 -O1 -g -pthread -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer ${cpp[@]+"${cpp[@]}"} \
    '-DVARIANT="variants/binding.hpp"' code/bench/chunkio.cpp -o "$tmp/bin/sanitized" ${ld[@]+"${ld[@]}"} "${libs[@]}" && echo built; }
  start build-sanitized sanitized
fi
finish

start libraries "$tmp/bin/libraries"
start integers "$tmp/bin/integers"
start rigid-cut "$tmp/bin/binding"
start export-cut "$tmp/bin/ports"
start sequential-gap grid
start example example
start entry-options "$python" checks/entry_options.py "$tmp/bin/codec" "$tmp/bin/state"
start roundtrip-bind "$python" code/bench/tests/roundtrip.py "$tmp/bin/codec" bind
if [[ $all == 1 ]]; then
  for mode in private rigid onesided icm matched; do start "roundtrip-$mode" "$python" code/bench/tests/roundtrip.py "$tmp/bin/codec" "$mode"; done
  for mode in bind onesided; do start "blocks-$mode" "$python" code/bench/tests/boundaries.py "$tmp/bin/codec" "$mode"; done
  start roundtrip-sanitized "$python" code/bench/tests/roundtrip.py "$tmp/bin/sanitized" bind
  start paths "$python" checks/path_safety.py "$root"
  start reproduce bash reproduce.sh "$tmp/reproduced"
fi
finish
if [[ $all == 1 ]]; then echo 'PASS all checks'; else echo 'PASS default checks. Run check.sh --all for the complete set'; fi
