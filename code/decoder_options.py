"""Split the decoder table entries without a declared rule by channel format.

Decodes the archives of `bind` and `onesided` with the accounting program and its argument `options`, and writes
program_state/decoder_options.csv in the study directory. All original columns have to equal the summaries of
program_state.py. The symbols of choice channels of `bind` have to equal the count that ports_account.py makes on
the encoder side. No timing is taken.
"""
from pathlib import Path
import argparse
import csv
import os
import subprocess

ORIGINAL = 'dataset frame input records channels used entries buckets first last copy implicit'.split()
SPLIT = 'option_zero_entries choice_entries choice_substitutions choice_values'.split()
FIELDS = ['dataset', 'mode', 'entries', 'implicit', *SPLIT]


def decode(exe, archives, sources, key, workers=1):
    """One row per block. The program compares every restored block with the source."""
    text = subprocess.run([str(exe), str(archives), str(sources), key, str(workers), 'options'], stdout=subprocess.PIPE, text=True, check=True).stdout
    rows = [dict(zip(ORIGINAL + SPLIT, line.split(','), strict=True)) for line in text.splitlines()]
    rows = [{k: v if k == 'dataset' else int(v) for k, v in r.items()} for r in rows]
    assert rows and [r['frame'] for r in rows] == list(range(len(rows)))
    return rows


def total(rows):
    return {k: sum(r[k] for r in rows) for k in ORIGINAL[2:] + SPLIT}


def report(exe, study, workers):
    def table(path):
        with open(study / path, newline='') as f:
            return {r['dataset']: r for r in csv.DictReader(f)}
    known = {m: table(f'program_state/{m}/summary.csv') for m in ('bind', 'onesided')}
    encoder = table('usage/primary/counts.csv')
    out = []
    for key in sorted(encoder):
        for mode, folder in (('bind', 'primary'), ('onesided', 'ablation')):
            t = total(decode(exe, study / folder / mode / 'run1', 'inputs/Logs', key, workers))
            assert all(t[c] == int(known[mode][key][c]) for c in ORIGINAL[2:]), (key, mode)
            assert t['implicit'] == t['option_zero_entries'] + t['choice_entries'], (key, mode)
            assert mode != 'bind' or t['choice_values'] == int(encoder[key]['bitmap']), key
            out.append([key, mode, *(t[c] for c in FIELDS[2:])])
            print(mode, key, flush=True)
    with open(study / 'program_state/decoder_options.csv', 'x', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(FIELDS)
        w.writerows(out)


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('exe', type=Path), a.add_argument('study', type=Path)
    a = a.parse_args()
    cores = len(os.sched_getaffinity(0))
    assert __debug__ and 1 <= cores <= 8
    report(a.exe, a.study, cores)
