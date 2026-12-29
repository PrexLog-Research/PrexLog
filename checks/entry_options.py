"""Test the accounting of decoder entries on genuine archives whose counts follow from the input.

Usage: entry_options.py CODEC ACCOUNTING_PROGRAM

Every log is encoded with `bind` and `onesided`, decoded by the accounting program, and compared with counts derived
here. The default output of the program has to be the beginning of its output with `options`.
"""
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'code')]
from decoder_options import ORIGINAL, SPLIT, decode     # noqa: E402
from trace import fixture                               # noqa: E402

COUNTS = ('records', 'used', 'entries', 'copy', 'first', 'last', 'implicit', *SPLIT)


def choice_log():
    """The field b copies its neighbor in two of three rows and otherwise repeats its last value.

    Its only relation, b reading a, needs a selective rule. In rule format, 40 rows cost 41 bytes and a charge of two,
    in choice format 40 bytes. The channel therefore stores 40 symbols, and 27 of them name the reference.
    """
    g, b, lines = random.Random(1), 0, []
    for t in range(40):
        a = g.randrange(10 ** 8, 10 ** 9)
        b = a if t % 3 != 2 else b
        lines.append(f'a#{a} b#{b}\n')
    return ''.join(lines), dict(records=40, used=1, entries=1, implicit=1, choice_entries=1, choice_substitutions=27, choice_values=40)


def rule_log():
    """The first `get` of a key prints the value of `put` plus 64, the second one prints a digit.

    A `get` therefore has two keyed suppliers. The relation with `put` has the constant offset 64, hence code 3. In the
    relation of `get` with itself, a digit follows a large number, so no predictor gains and the code is zero. Each `put`
    prints a new key and has no keyed contact. Its first value is 1, so its neighbor plus the first offset is a small
    number and gains nothing either. The two codes are shorter than one symbol per value.
    """
    g, lines = random.Random(2), []
    keys = g.sample(range(100, 1000), 96)
    for i in range(0, 96, 8):
        batch = [(k, g.randrange(10 ** 14, 10 ** 15) if k != keys[0] else 1) for k in keys[i:i + 8]]
        lines += [f'put id={k} val={v}\n' for k, v in batch] + [f'get id={k} val={v + 64}\n' for k, v in batch] + [f'get id={k} val={g.randrange(1, 10)}\n' for k, _ in batch]
    return ''.join(lines), dict(records=288, used=1, entries=2, first=1, implicit=1, option_zero_entries=1)


def example_log():
    """The running example. Its entries were derived by trace.py, and every admitted relation has a rule."""
    d = json.loads((HERE.parent / 'results/worked_example.json').read_text())
    stored = {c['channel'] for c in d['channels'] if c['mode'] == 3}
    reads = [s['reads'] for s in d['sites']]
    site_channel = [s['channel'] for s in d['sites']]
    rules = [r['rule'] for r in d['relations'] if site_channel[r['reader']] in stored and reads[r['reader']] == r['interface']
             and (reads[r['supplier']] == r['interface'] or d['sites'][r['supplier']]['second'])]
    assert len(rules) == sum(c['entries'] for c in d['channels'])
    return fixture(), dict(records=240, used=len(stored), entries=len(rules), copy=sum(r in (1, 2) for r in rules), first=sum(r in (3, 4) for r in rules),
                           last=sum(r in (5, 6) for r in rules), implicit=rules.count(0), option_zero_entries=rules.count(0))


def main():
    codec, program = map(Path, sys.argv[1:3])
    (choice, c), (rule, r), (example, e) = choice_log(), rule_log(), example_log()
    both = {k: c.get(k, 0) + r.get(k, 0) for k in COUNTS}
    # One block with both formats, and a log of three blocks with different contents and equal length.
    size = len((choice + rule).splitlines())
    plain = ''.join(f'line {i}\n' for i in range(size))
    cases = {'choice': (choice, 10 ** 5, [c]), 'rule': (rule, 10 ** 5, [r]), 'example': (example, 10 ** 5, [e]),
             'mixed': (choice + rule, 10 ** 5, [both]), 'blocks': (choice + rule + plain + choice + rule, size, [both, dict(records=size), both])}
    blocks = 0
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name, (log, lines, expected) in cases.items():
            (root / 'logs' / name).mkdir(parents=True)
            source = root / 'logs' / name / (name + '.log')
            source.write_text(log)
            for mode in ('bind', 'onesided'):
                (root / mode / name).mkdir(parents=True)
                subprocess.run([codec, 'enc', mode, '2', str(lines), source, root / mode / name / 'frames'], check=True, stdout=subprocess.DEVNULL)
                rows = decode(program, root / mode, root / 'logs', name, 2)
                got = [{k: row[k] for k in COUNTS} for row in rows]
                want = [{k: x.get(k, 0) for k in COUNTS} for x in expected]
                if got != want:
                    sys.exit(f'FAIL {name}, {mode}: counted {got}, derived {want}')
                original = subprocess.run([program, root / mode, root / 'logs', name, '2'], check=True, capture_output=True, text=True).stdout.splitlines()
                if original != [','.join(str(row[k]) for k in ORIGINAL) for row in rows]:
                    sys.exit(f'FAIL {name}, {mode}: the original columns changed')
                blocks += len(rows)
            source.write_text(log[:-2] + 'x\n')
            if subprocess.run([program, root / 'bind', root / 'logs', name, '1', 'options'], capture_output=True).returncode == 0:
                sys.exit(f'FAIL {name}: a changed source was accepted')
    print(f'PASS entries of both formats in {blocks} blocks as derived, original columns unchanged, changed sources refused')


if __name__ == '__main__':
    main()
