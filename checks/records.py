"""Consistency of the recorded measurements. Standard library only.

Recomputes every ratio from byte counts and external times, links repeated and derived tables to the
individual runs, and tests the invariants that the selection theory imposes on the recorded optima.
Usage: records.py [PACKAGE_ROOT]
"""
import csv
import itertools
import math
import statistics
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
SHORT = 192 * 2 ** 20
M = ('cr', 'cs', 'ds')


def load(name, folder='results'):
    with open(ROOT / folder / (name + '.csv'), newline='') as f:
        return list(csv.DictReader(f))


def check(condition, *what):
    if not condition:
        sys.exit('FAIL ' + ' '.join(map(str, what)))


def near(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-14)


def run_ok(r, exact):
    n, z, back = int(r['input']), int(r['archive']), int(r['restored'])
    check(near(r['cr'], n / z) and near(r['cs'], n / 2 ** 20 / float(r['encode_ext_s'])) and near(r['ds'], back / 2 ** 20 / float(r['decode_ext_s'])), 'ratios', r['dataset'])
    check(int(r['chunks']) == math.ceil(int(r['lines']) / 100000) and r['token_match'] == 'True', 'blocks or tokens', r['dataset'])
    if exact:
        check(r['byte_match'] == 'True' and n == back, 'byte equality', r['dataset'])


inputs = {r['dataset']: r for r in load('inputs', 'protocols')}
check(len(inputs) == 16 and sum(int(r['size']) for r in inputs.values()) == 65533532996 and sum(int(r['chunks']) for r in inputs.values()) == 3797, 'input panel')


def panel(records, summary, exact, repeated=True):
    """Runs of one method on the 16 files against its summary table."""
    groups = defaultdict(list)
    for r in records:
        run_ok(r, exact)
        check(r['input_id'] == inputs[r['dataset']]['sha256'] and r['input'] == inputs[r['dataset']]['size'], 'input identity', r['dataset'])
        groups[r['dataset']].append(r)
    check(set(groups) == set(inputs), 'files')
    for k, g in groups.items():
        want = 3 if repeated and int(g[0]['input']) <= SHORT else 1
        check(sorted(int(r['replicate']) for r in g) == list(range(1, want + 1)) and len({r['archive'] for r in g}) == 1, 'repetitions', k)
        if summary:
            for m in M:
                check(near(summary[k][m], statistics.median(float(r[m]) for r in g)), 'median', k, m)
    return len(records)


ours, base = load('replications'), load('reference_runs')
new, ref = ({r['dataset']: r for r in load(n)} for n in ('primary', 'reference'))
runs = panel(ours, new, True)
runs += panel([r for r in base if r['mode'] == 'LN'], ref, False) + panel([r for r in base if r['mode'] == 'LNP'], None, False, False)
arms, metrics = load('ablation_observations'), load('ablation_metrics')
for mode in ('private', 'rigid', 'onesided', 'icm', 'matched'):
    runs += panel([r for r in arms if r['mode'] == mode], {r['dataset']: r for r in metrics if r['mode'] == mode}, True, mode != 'matched')
print('PASS', runs, 'complete runs, repeated archives identical')

printed = {r['dataset']: r for r in load('published_rq1', 'protocols')}
wins = both = 0
for r in load('endpoints'):
    k, m = r['dataset'], r['metric']
    check(near(r['candidate'], new[k][m]) and near(r['replay'], ref[k][m]) and r['published'] == str(float(printed[k]['ln_' + m])), 'endpoint', k, m)
    a = float(new[k][m]) > float(ref[k][m])
    b = Fraction(float(new[k][m])) > Fraction(printed[k]['ln_' + m]) + Fraction(1, 2000)
    check(r['host_win'] == str(a) and r['joint'] == str(a and b), 'verdict', k, m)
    wins, both = wins + a, both + (a and b)
check((wins, both) == (45, 44), 'criterion', wins, both)
print('PASS 48 file and measure pairs,', wins, 'wins over the run and', both, 'over both references')

for name, count, ok in (('short', 11, True), ('timing', 15, True), ('join', 1, True), ('external', 16, True)):
    seen, pairs = defaultdict(dict), {r['id']: r for r in load(name + '_pairs')}
    for r in load(name + '_observations'):
        run_ok(r, r['mode'] == 'bind')
        seen[r['id']][r['mode']] = r
    check(len(pairs) == count and set(seen) == set(pairs), 'pairs', name)
    for i, p in pairs.items():
        for m in M:
            check(near(p[m + '_ratio'], float(seen[i]['bind'][m]) / float(seen[i]['LN'][m])), 'pair ratio', name, i)
for name, modes in (('centers', 12), ('transfer_controls', 13), ('trace_controls', 7)):
    rows = load(name)
    units = {r['dataset'] for r in rows}
    check(len({r['mode'] for r in rows}) == modes and len(rows) == modes * len(units), name)
    for r in rows:
        run_ok(r, True)
    for u in units:
        check(len({r['input_id'] for r in rows if r['dataset'] == u}) == 1, 'matched input', name, u)
scope = {r['dataset']: r for r in load('trace_scope')}
check({k for k, r in scope.items() if r['used_in_development'] == 'True'} == {'Trace00', 'Trace07'}, 'development partitions')
for r in load('trace_reference'):
    run_ok(r, False)
    check(scope[r['dataset']]['used_in_development'] == 'False' and r['input'] == scope[r['dataset']]['size'], 'evaluated partitions')
for name in ('gzip6', 'lz4', 'zstd3', 'zstd19', 'xz6'):
    for r in load(name + '_summary'):
        check(r['byte_match'] == 'True' and near(r['cr'], int(r['input']) / int(r['archive'])) and r['input_id'] == inputs[r['dataset']]['sha256'], name)
print('PASS alternating pairs, central blocks, LO2v2 runs, trace partitions, and general codecs')

price = {'free': 0, 'cheap': 4, 'fit': 24, 'sparse': 128}
for name in ('primary_ports', 'external_ports'):
    for raw in load(name):
        r = {k: int(v) for k, v in raw.items() if k != 'dataset'}
        check(r['ordinary'] + r['private'] + r['bitmap'] + r['script'] == r['scalars'] and r['direct'] + r['first'] + r['recent'] == r['switched'], 'channel formats', raw['dataset'])
        check(r['switched'] <= r['proposed'] and r['used_dual'] <= r['fit_dual'] and r['dual_contacts'] <= r['switched'] and r['rigid_dual'] == 0, 'use of exports', raw['dataset'])
        for (a, p), (b, q) in itertools.combinations(price.items(), 2):
            gone, loss = r[a + '_dual'] - r[b + '_dual'], r[a + '_reward'] - r[b + '_reward']
            check(gone >= 0 and p * gone <= loss <= q * gone, 'price response', raw['dataset'], a, b)
        for a, p in price.items():
            for b in (*price, 'rigid', 'icm'):
                check(r[a + '_reward'] - p * r[a + '_dual'] >= r[b + '_reward'] - p * r[b + '_dual'], 'optimality', raw['dataset'], a, b)
state = load('runtime_state')
check(len(state) == 64, 'state rows')
for raw in state:
    r = {k: int(v) for k, v in raw.items() if k not in ('dataset', 'mode')}
    check(r['entries'] == r['first'] + r['last'] + r['copy'] + r['implicit'] and r['peak_entries'] <= r['entries'], 'table entries', raw['dataset'])
series = defaultdict(list)
for r in load('rule_entries'):
    series[r['dataset']].append(r)
check(sum(map(len, series.values())) == 3797 and set(series) == set(inputs), 'block series')
recorded = {(r['mode'], r['dataset']): r for r in state}
for k, g in series.items():
    check([int(r['frame']) for r in g] == list(range(int(inputs[k]['chunks']))), 'block order', k)
    for mode in ('bind', 'onesided'):
        v = [int(r[mode + '_entries']) for r in g]
        want = [int(recorded[mode, k][c]) for c in ('entries', 'peak_entries', 'frames_nonempty')]
        check([sum(v), max(v), sum(x > 0 for x in v)] == want, 'block series against totals', k, mode)
print('PASS table entries of 3,797 blocks agree with every sum, maximum, and nonempty count')
encoder = {r['dataset']: r for r in load('primary_ports')}
split = {(r['mode'], r['dataset']): {k: int(v) for k, v in r.items() if k not in ('dataset', 'mode')} for r in load('decoder_options')}
check(len(split) == len(load('decoder_options')) == 32 and set(split) == {k for k in recorded if k[0] in ('bind', 'onesided')}, 'rows of the option split')
for (mode, k), r in split.items():
    check(all(r[c] == int(recorded[mode, k][c]) for c in ('entries', 'implicit')) and r['implicit'] == r['option_zero_entries'] + r['choice_entries'], 'option split against totals', k, mode)
    check(min(r.values()) >= 0 and max(r['choice_entries'], r['choice_substitutions']) <= r['choice_values'], 'choice channels', k, mode)
    check((r['choice_entries'] > 0) == (r['choice_substitutions'] > 0) == (r['choice_values'] > 0), 'empty choice channels', k, mode)
    if mode == 'bind':
        check(r['choice_values'] == int(encoder[k]['bitmap']) and r['choice_substitutions'] <= int(encoder[k]['switched']), 'choice symbols against the encoder', k)
print('PASS option split agrees with 32 recorded totals and with the encoder count of choice symbols on 16 files')
grid = {(int(r['receivers']), int(r['gain']), int(r['fee']), int(r['price'])) for r in load('crossovers')}
check(grid == set(itertools.product(range(1, 7), range(1, 65), (0, 24, 64), (0, 4, 24, 128))), 'crossover grid')
print('PASS recorded optima, price response, export use, table entries, and the grid of 4,608 instances')
