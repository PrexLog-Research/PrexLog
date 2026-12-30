"""Rebuild every table body and every quoted number from the recorded measurements.

Usage: make_tables.py RESULTS_DIR PUBLISHED_CSV [MAIN_TEX] [--check] [--out DIR]
  --check   compare with the reference copies paper/tables.tex and paper/reported_numbers.csv or, if MAIN_TEX is
            given, with that manuscript. Exit status 1 on any difference
  --out     write tables.tex and reported_numbers.csv to DIR
A table body stands between the lines "%% begin NAME" and "%% end NAME". A manuscript quotes a number as
\\val{NAME}{VALUE}. Standard library and NumPy only.
"""
import argparse
import csv
import json
import math
import re
import statistics as st
import sys
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

import numpy as np

METRICS = ('cr', 'cs', 'ds')
NAMES = {'bind': 'PrexLog', 'private': 'Private', 'rigid': 'Rigid', 'onesided': 'Unrestricted', 'icm': 'ICM'}
ARMS = ('private', 'icm', 'rigid', 'onesided')


def rows(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def gm(values):
    values = list(values)
    return math.exp(sum(map(math.log, values)) / len(values))


def sign_test(wins, n):
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, n - wins) + 1)) / 2 ** n) if n else 1.0


def holm(p):
    out, bound = [0.0] * len(p), 0.0
    for rank, i in enumerate(sorted(range(len(p)), key=p.__getitem__)):
        bound = max(bound, min(1.0, p[i] * (len(p) - rank)))
        out[i] = bound
    return out


def interval(ratios, seed=268317, draws=32768):
    """Percentile interval of the geometric mean over resampled sources."""
    d = np.log(np.asarray(ratios, float))
    index = np.random.default_rng(seed).integers(0, len(d), size=(draws, len(d)))
    return tuple(np.exp(np.quantile(d[index].mean(axis=1), [.025, .975])))


def body(lines):
    return '\n'.join(r if isinstance(r, str) else ' & '.join(map(str, r)) + r' \\' for r in lines) + '\n'


def pvalue(p):
    return '$<$0.0001' if p < 1e-4 else f'{p:.4f}'


def two(v):
    """Two decimals, half up on the shortest decimal form, so 25.165 prints as 25.17."""
    return f'{Decimal(repr(float(v))).quantize(Decimal("0.01"), ROUND_HALF_UP):,}'


def minus(text):
    return text.replace('-', '$-$')


class Study:
    def __init__(self, results, published):
        self.dir = Path(results)
        self.pub = {r['dataset']: r for r in rows(published)}
        self.ours = self.medians(self.load('replications'))
        ref = self.load('reference_runs')
        self.ref = self.medians([r for r in ref if r['mode'] == 'LN'])
        self.par = self.medians([r for r in ref if r['mode'] == 'LNP'], False)
        self.reference = {r['dataset']: r for r in self.load('reference')}
        self.names = sorted(self.ours, key=lambda k: self.ours[k]['input'])
        self.order = [r['dataset'] for r in self.load('reference')]
        runs = self.load('ablation_observations')
        self.arm = {m: self.medians([r for r in runs if r['mode'] == m], m != 'matched') for m in (*ARMS, 'matched')}
        self.ports = {'Loghub': self.load('primary_ports'), 'LO2v2': self.load('external_ports')}
        self.state = {(r['mode'], r['dataset']): r for r in self.load('runtime_state')}
        self.split = {(r['mode'], r['dataset']): r for r in self.load('decoder_options')}
        self.lo = self.sizes('transfer_controls')
        self.lo['LN'] = {r['dataset']: int(r['archive']) for r in self.load('external_observations') if r['mode'] == 'LN'}
        self.trace = self.sizes('trace_controls')
        self.trace['LN'] = {r['dataset']: int(r['archive']) for r in self.load('trace_reference')}
        self.center = self.sizes('centers')
        self.log = {m: {k: v['archive'] for k, v in t.items()} for m, t in {**self.arm, 'bind': self.ours, 'LN': self.ref}.items()}

    def load(self, name):
        return rows(self.dir / (name + '.csv'))

    def sizes(self, name):
        out = defaultdict(dict)
        for r in self.load(name):
            out[r['mode']][r['dataset']] = int(r['archive'])
        return out

    @staticmethod
    def medians(records, repeated=True):
        """Component medians over full runs, three for files up to 192 MiB where the method was repeated. Ratios come from byte counts and external times, not from stored ratios."""
        groups = defaultdict(list)
        for r in records:
            groups[r['dataset']].append(r)
        out = {}
        for k, g in groups.items():
            assert len({r['archive'] for r in g}) == 1 and len(g) == (3 if repeated and int(g[0]['input']) <= 192 * 2 ** 20 else 1), k
            n, a = int(g[0]['input']), int(g[0]['archive'])
            out[k] = dict(input=n, archive=a, lines=int(g[0]['lines']), chunks=int(g[0]['chunks']), runs=len(g), cr=n / a,
                          cs=st.median(n / 2 ** 20 / float(r['encode_ext_s']) for r in g),
                          ds=st.median(int(r['restored']) / 2 ** 20 / float(r['decode_ext_s']) for r in g),
                          bytes=all(r['byte_match'] == 'True' for r in g), tokens=all(r['token_match'] == 'True' for r in g),
                          encode_mib=max(int(r['encode_rss_kib']) for r in g) / 1024, decode_mib=max(int(r['decode_rss_kib']) for r in g) / 1024)
        return out

    def ratios(self, base, metric):
        return [self.ours[k][metric] / base[k][metric] for k in self.order]

    def published(self, column):
        return {k: float(r[column]) for k, r in self.pub.items() if r[column] not in ('', 'nan')}

    def ports_sum(self, work, column):
        return sum(int(r[column]) for r in self.ports[work])

    def entries(self, mode, sources=None):
        """Entries with a declared predictive rule, and entries without one."""
        pick = [self.state[mode, k] for k in (sources or self.names)]
        return sum(int(r[c]) for r in pick for c in ('copy', 'first', 'last')), sum(int(r['implicit']) for r in pick)

    # Table bodies -------------------------------------------------------------------------------
    def table_ratio(self):
        cols = [self.published(c + '_cr') for c in ('zip', 'reducer', 'shrink', 'denum', 'ln')]
        cols += [{k: v['cr'] for k, v in t.items()} for t in (self.ref, self.ours)]
        out = []
        for k in self.names:
            best = max(c[k] for c in cols[5:])      # the two systems measured here
            out.append([k] + ['--' if k not in c else rf'\textbf{{{two(c[k])}}}' if j > 4 and c[k] == best else two(c[k]) for j, c in enumerate(cols)])
        return body(out + [r'\midrule', ['Mean'] + [two(st.mean(c.values())) for c in cols]])

    def table_speed(self):
        cols = []
        for m in ('cs', 'ds'):
            cols += [self.published('denum_' + m), self.published('ln_' + m), {k: v[m] for k, v in self.ref.items()}, {k: v[m] for k, v in self.ours.items()}]
        out = []
        for k in self.names:
            line = [k]
            for j, c in enumerate(cols):
                pair = cols[j // 4 * 4 + 2:j // 4 * 4 + 4]      # LogNexus and PrexLog on the same host
                line.append(rf'\textbf{{{two(c[k])}}}' if j % 4 > 1 and c[k] == max(g[k] for g in pair) else two(c[k]))
            out.append(line)
        small = sum(v['input'] <= 192 * 2 ** 20 for v in self.ours.values())      # names are in order of size
        out.insert(small, r'\midrule')
        return body(out + [r'\midrule', ['Mean'] + [two(st.mean(c.values())) for c in cols]])

    def table_systems(self):
        n = len(self.names)
        out = [r'\multicolumn{8}{@{}l}{\textit{Reported, 100,000-line blocks}}\\']
        for name, key, token in (('LogZip~\\cite{logzip}', 'zip', '--'), ('LogReducer~\\cite{reducer}', 'reducer', None), ('LogShrink~\\cite{logshrink}', 'shrink', None),
                                 ('Denum~\\cite{denum}', 'denum', None), ('LogNexus~\\cite{lognexus}', 'ln', None)):
            values = [self.published(f'{key}_{m}') if f'{key}_{m}' in next(iter(self.pub.values())) else {} for m in METRICS]
            if token is None:
                verdict = [r[key + '_fidelity'] for r in self.pub.values()]
                token = f'{verdict.count("PASS")}/{verdict.count("PASS") + verdict.count("FAIL")}'
            out.append([name, token, '--', '--'] + [f'{st.mean(v.values()):.2f}' if v else '--' for v in values] + ['--'])
        out.append(r'\multicolumn{8}{@{}l}{\textit{Reported, single archive}}\\')
        out.append(['LogNexus', '--', '--', '--', f'{st.mean(self.published("ln_single_cr").values()):.2f}', f'{st.mean(self.published("ln_single_cs").values()):.2f}', '--', '--'])
        out.append(r'\midrule')
        out.append(r'\multicolumn{8}{@{}l}{\textit{Measured, 100,000-line blocks}}\\')

        def line(name, t, own=False):
            v = [st.mean(t[k][m] for k in self.names) for m in METRICS]
            w = '--' if own else '/'.join(str(sum(self.ours[k][m] > t[k][m] for k in self.names)) for m in METRICS)
            return [name, f"{sum(t[k]['tokens'] for k in self.names)}/{n}", f"{sum(t[k]['bytes'] for k in self.names)}/{n}", f'{sum(t[k]["archive"] for k in self.names) / 1e6:,.2f}'] + [f'{x:,.2f}' for x in v] + [w]
        out += [line('LogNexus', self.ref), line('LogNexus, 16 cores', self.par)]
        d = {r['dataset']: r for r in self.load('Denum4_summary')}
        out.append(['Denum, encoder', '--', '--', f'{sum(int(r["archive"]) for r in d.values()) / 1e6:,.2f}', f'{st.mean(int(r["input"]) / int(r["archive"]) for r in d.values()):.2f}',
                    f'{st.mean(int(r["input"]) / 2 ** 20 / float(r["encode_ext_s"]) for r in d.values()):.2f}', '--',
                    '/'.join([str(sum(self.ours[k]['archive'] < int(d[k]['archive']) for k in self.names)),
                              str(sum(self.ours[k]['cs'] > int(d[k]['input']) / 2 ** 20 / float(d[k]['encode_ext_s']) for k in self.names)), '--'])])
        for name, key in (('gzip 6~\\cite{gzip}', 'gzip6'), ('LZ4', 'lz4'), ('Zstandard 3~\\cite{zstd}', 'zstd3'), ('Zstandard 19', 'zstd19'), ('XZ 6', 'xz6')):
            t = {r['dataset']: dict(archive=int(r['archive']), cr=int(r['input']) / int(r['archive']), cs=float(r['cs']), ds=float(r['ds']), tokens=r['token_match'] == 'True',
                                    bytes=r['byte_match'] == 'True') for r in self.load(key + '_summary')}
            out.append(line(name, t))
        out += [line('XZ, our settings', self.arm['matched']), line('PrexLog', self.ours, True), r'\midrule']
        out.append(r'\multicolumn{8}{@{}l}{\textit{Measured, lower central block}}\\')
        lite = defaultdict(list)
        for r in self.load('lite_center'):
            lite[r['method']].append(r)
        ours = {r['dataset']: int(r['archive']) for r in self.load('centers') if r['mode'] == 'bind'}
        for name, key in (('LogLite-b~\\cite{loglite}', 'LogLite-b'), ('LogLite-B', 'LogLite-B'), ('LogLite-B, Zstandard 3', 'LogLite-BZ'), ('LogLite-B, XZ 6', 'LogLite-BL')):
            t = [r for r in lite[key] if r['archive']]
            out.append([name, f"{sum(r['token_match'] == 'True' for r in t)}/{n}", f"{sum(r['byte_match'] == 'True' for r in t)}/{n}", f'{sum(int(r["archive"]) for r in t) / 1e6:.2f}',
                        f'{st.mean(int(r["bytes"]) / int(r["archive"]) for r in t):.2f}', '--', '--', f'{sum(ours[r["dataset"]] < int(r["archive"]) for r in t)}/--/--'])
        c = [r for r in self.load('centers') if r['mode'] == 'bind']
        out.append(['PrexLog', f'{n}/{n}', f'{n}/{n}', f'{sum(ours.values()) / 1e6:.2f}', f'{st.mean(int(r["input"]) / int(r["archive"]) for r in c):.2f}', '--', '--', '--'])
        return body(out)

    def tests(self):
        family = [float(r['p_sign']) for r in self.load('panel_tests')]
        wide = dict(zip(family, holm(family)))
        out, p = {}, []
        for m in METRICS:
            q = self.ratios(self.ref, m)
            w = sum(x > 1 for x in q)
            out[m] = dict(win=w, loss=sum(x < 1 for x in q), gm=gm(q), ci=interval(q), p=sign_test(w, len(q)), low=min(q), high=max(q))
            p.append(out[m]['p'])
        for m, h in zip(METRICS, holm(p)):
            out[m].update(holm3=h, holm21=wide[out[m]['p']])
        assert len(family) == 21
        return out

    def table_tests(self):
        t = self.tests()
        return body([[{'cr': 'Compression ratio', 'cs': 'Encoding speed', 'ds': 'Decoding speed'}[m], f'{v["win"]}/{v["loss"]}', f'{v["gm"]:.3f}', f'[{v["ci"][0]:.3f}, {v["ci"][1]:.3f}]',
                      pvalue(v['p']), pvalue(v['holm3']), pvalue(v['holm21'])] for m, v in t.items()])

    def contrasts(self):
        out, p = {}, []
        for m in ARMS:
            a, b = self.log['bind'], self.log[m]
            w, t = sum(a[k] < b[k] for k in a), sum(a[k] == b[k] for k in a)
            total, own = sum(b.values()), sum(a.values())
            q = [b[k] / a[k] for k in self.order]
            out[m] = dict(total=total, diff=total - own, saving=100 * (1 - own / total), win=w, tie=t, loss=16 - w - t, gm=gm(q), ci=interval(q), p=sign_test(w, 16 - t),
                          rest=sum(b[k] - a[k] for k in a if k != 'Thunderbird'))
            p.append(out[m]['p'])
        for m, h in zip(ARMS, holm(p)):
            out[m]['holm'] = h
        return out

    def table_controls(self):
        c, out = self.contrasts(), []
        for m in ARMS:
            v = c[m]
            out.append([NAMES[m], f'{v["total"] / 1e6:.3f}', minus(f'{v["diff"]:,}'), minus(f'{v["rest"]:,}'), f'{v["win"]}/{v["tie"]}/{v["loss"]}', f'{v["gm"]:.5f}', f'[{v["ci"][0]:.5f}, {v["ci"][1]:.5f}]', f'{v["holm"]:.4f}'])
        # Private stores no references, the other controls change their selection.
        return body(out[:1] + [r'\midrule'] + out[1:] + [r'\midrule', ['PrexLog', f'{sum(self.log["bind"].values()) / 1e6:.3f}'] + ['--'] * 6])

    def table_price(self):
        out = []
        for key, name, arm in (('free', '0', None), ('cheap', '4', 'cheap'), ('fit', '24, PrexLog', 'bind'), ('sparse', '128', 'sparse'), ('rigid', 'Rigid', 'rigid'), ('icm', 'ICM', 'icm')):
            line = [name]
            for w in ('Loghub', 'LO2v2'):
                x, u, u0 = (self.ports_sum(w, c) for c in (key + '_dual', key + '_reward', 'free_reward'))
                line += [f'{x:,}', f'{100 * u / u0:.3f}', f'{(u - 24 * x) / 1e6:,.2f}' if w == 'Loghub' else f'{(u - 24 * x) / 1e3:,.1f}']
            out.append(line + [f'{sum(self.center[arm].values()):,}' if arm else 'not encoded'])
        # The archive control without exports is a different program from the optimum at price zero.
        return body(out + [r'\midrule', ['Unrestricted'] + ['--'] * 6 + [f'{sum(self.center["onesided"].values()):,}']])

    def example(self):
        return json.loads((self.dir / 'worked_example.json').read_text())

    def table_walk(self):
        """Selected rows of the from channel. Predictions follow from values and residuals, checks/trace.py derives both."""
        d, out, latest, table, left = self.example(), [], {}, set(), None
        side = [s['reads'] for s in d['sites']]
        rule = {(r['reader'], r['supplier'], r['interface']): r['rule'] for r in d['relations']}
        names = {1: r'\texttt{open.from}', 7: r'\texttt{ack.from}'}
        for t, j, p, i, x, predictor, private, proposed, emitted in d['trace']:
            left = left if j else None
            source = latest.get((left, p)) if left is not None else None
            if p == 1:
                code = '--'
                if predictor:
                    key = (i, source[0], side[i])
                    code = '--' if key in table else rule[key]
                    table.add(key)
                if t + 1 in (2, 5, 8, 11, 15, 28):
                    out.append([t + 1, names[i], x, source[1] if predictor else '--', code, x - emitted, minus(f'{emitted:,}'), len(table)])
            if j:
                latest[left, p] = (i, t + 1)
            left = x
        return body(out)

    def table_funnel(self):
        spec = [('Field sites', 'sites', None), ('\\quad reading the keyed interface', 'right', 'sites'), ('Distinct relations with a contact', 'links', None), ('\\quad with a positive reward', 'profitable', 'links'),
                ('Second exports, minimum at price zero', 'free_dual', None), ('Second exports at price 24', 'fit_dual', 'free_dual'), ('\\quad read at least once', 'used_dual', 'fit_dual'),
                ('References proposed', 'proposed', None), ('\\quad stored', 'switched', 'proposed'), ('\\quad\\quad across a second export', 'dual_contacts', 'switched'),
                ('Field values', 'scalars', None), ('\\quad stored as a reference', 'switched', 'scalars')]
        out = []
        for label, column, base in spec:
            line = [label]
            for w in ('Loghub', 'LO2v2'):
                v = self.ports_sum(w, column)
                line += [f'{v:,}', f'{100 * v / self.ports_sum(w, base):.2f}' if base else '--']
            out.append(line)
        return body(out)

    def table_transfer(self):
        out = []
        for name, t in (('Loghub', self.log), ('LO2v2', self.lo), ('TraceBench', self.trace)):
            own, line = t['bind'], [name, len(t['bind']), f'{sum(t["bind"].values()) / 1e6:.3f}']
            for m in ('LN', *ARMS):
                s = 100 * (1 - sum(own.values()) / sum(t[m][k] for k in own))
                line.append(minus(f'{s:.2f}') + f' ({sum(own[k] < t[m][k] for k in own)})')
            out.append(line)
        return body(out)

    def pairs(self, name):
        by, wins = defaultdict(lambda: defaultdict(list)), defaultdict(int)
        records = self.load(name + '_pairs')
        for r in records:
            for m in METRICS:
                by[m][r['dataset']].append(float(r[m + '_ratio']))
                wins[m] += float(r[m + '_ratio']) > 1
        return len(records), len(by['cr']), {m: (wins[m], gm(st.median(v) for v in by[m].values())) for m in METRICS}

    def table_pairs(self):
        out = []
        for label, name in (('Loghub files up to 192~MiB', 'short'), ('Loghub windows of larger files', 'timing'), ('Hadoop, joined directly', 'join'), ('LO2v2 runs', 'external')):
            n, units, v = self.pairs(name)
            first = [r['first'] for r in self.load(name + '_pairs')]
            assert first.count('LN') + first.count('trial') == n
            out.append([label, units, f'{n} ({first.count("LN")}/{first.count("trial")})'] + [x for m in METRICS for x in (v[m][0], f'{v[m][1]:.2f}')])
        return body(out)

    def tables(self):
        return {k[6:]: getattr(self, k)() for k in sorted(dir(self)) if k.startswith('table_')}

    # Quoted numbers -------------------------------------------------------------------------------
    def numbers(self):
        """Name and printed form of every quoted number."""
        out, n = {}, '{:,}'.format

        def put(name, value):
            assert name not in out, name
            out[name] = str(value)
        own, ref, names = self.log['bind'], self.log['LN'], self.names
        total, base = sum(own.values()), sum(ref.values())
        rest = [k for k in names if k != 'Thunderbird']
        share = lambda a, b: 100 * a / b
        # RQ1
        put('input-bytes', n(sum(v['input'] for v in self.ours.values()))), put('input-lines', n(sum(v['lines'] for v in self.ours.values())))
        put('blocks', n(sum(v['chunks'] for v in self.ours.values()))), put('block-reconstructions', n(sum(v['chunks'] * v['runs'] for v in self.ours.values())))
        put('archive-prexlog', n(total)), put('archive-lognexus', n(base)), put('saving-lognexus-pct', f'{100 - share(total, base):.2f}')
        put('saved-total', n(base - total)), put('saved-thunderbird', n(ref['Thunderbird'] - own['Thunderbird']))
        put('saving-lognexus-other15-pct', f'{100 - share(sum(own[k] for k in rest), sum(ref[k] for k in rest)):.2f}')
        losses = [k for k in names if own[k] > ref[k]]
        assert sorted(losses) == ['OpenSSH', 'OpenStack', 'Zookeeper']
        put('loss-openstack', n(own['OpenStack'] - ref['OpenStack']))
        for k in losses:
            assert self.log['private'][k] > own[k]
            put('private-' + k.lower(), n(self.log['private'][k] - own[k]))
        put('replay-deviation-pct', f"{100 * max(abs(self.ref[k]['cr'] / float(self.pub[k]['ln_cr']) - 1) for k in names):.2f}")
        put('shrink-hdfs', two(self.pub['HDFS']['shrink_cr']))
        assert float(self.pub['HDFS']['shrink_cr']) == max(float(self.pub['HDFS'][c]) for c in ('zip_cr', 'reducer_cr', 'shrink_cr', 'denum_cr', 'ln_cr')) > self.ours['HDFS']['cr']
        t = self.tests()
        put('gm-cr-3', f"{t['cr']['gm']:.3f}"), put('gm-cs-2', f"{t['cs']['gm']:.2f}"), put('gm-ds-2', f"{t['ds']['gm']:.2f}")
        put('cr-ratio-max', f"{t['cr']['high']:.2f}"), put('cs-ratio-min', f"{t['cs']['low']:.2f}")
        put('sign-p-cr', f"{t['cr']['p']:.4f}"), put('holm21-cr', f"{t['cr']['holm21']:.4f}")
        pairs = [(k, m) for k in names for m in METRICS]
        win = [self.ours[k][m] > self.ref[k][m] for k, m in pairs]
        both = [w and Fraction(self.ours[k][m]) > Fraction(self.pub[k]['ln_' + m]) + Fraction(1, 2000) for w, (k, m) in zip(win, pairs)]
        lift = gm(self.ours[k][m] / self.ref[k][m] for k, m in pairs)
        assert sum(win) >= 44 and sum(both) >= 44 and lift > 1 and all(st.mean(self.ours[k][m] for k in names) > st.mean(self.ref[k][m] for k in names) for m in METRICS)
        put('wins-run', sum(win)), put('wins-both', sum(both)), put('gm-48', f'{lift:.2f}')
        q = {k: self.ours[k]['cr'] / self.ref[k]['cr'] for k in names}
        loo = {drop: gm(v for k, v in q.items() if k != drop) for drop in q}
        assert max(loo, key=loo.get) == 'OpenStack'
        put('loo-cr-low', f'{min(loo.values()):.3f}'), put('loo-cr-high', f'{max(loo.values()):.3f}')
        some = [k for k in names if k != 'Windows']
        put('mean-cr-nowindows', f"{st.mean(self.ours[k]['cr'] for k in some):.2f}"), put('mean-cr-nowindows-ln', f"{st.mean(self.ref[k]['cr'] for k in some):.2f}")
        fid = self.load('physical_rows')
        s = lambda c: sum(int(r[c]) for r in fid)
        assert s('pairs') == s('token_rows') == s('rows') - s('blank')
        put('tokens', n(sum(int(r['tokens']) for r in self.reference.values()))), put('nonempty-lines', n(s('pairs'))), put('blank-lines', n(s('blank')))
        put('lines-exact', n(s('exact_line'))), put('lines-same-offset', n(s('exact_span'))), put('lines-same-offset-pct', f"{share(s('exact_span'), s('pairs')):.2f}")
        general = {k: self.load(k + '_summary') for k in ('gzip6', 'lz4', 'zstd3', 'zstd19', 'xz6')}
        put('general-size-factor', f"{min(sum(int(r['archive']) for r in g) for g in general.values()) / total:.1f}")
        put('general-ds-max', f"{max(st.mean(float(r['ds']) for r in g) for g in general.values()):,.0f}")
        put('reported-single-cr', two(st.mean(self.published('ln_single_cr').values())))
        put('mb-raw-xz', f"{sum(self.log['matched'].values()) / 1e6:,.2f}"), put('mb-private', f"{sum(self.log['private'].values()) / 1e6:.2f}"), put('mb-prexlog', f'{total / 1e6:.2f}')
        lite = lambda m: sum(int(r['archive']) for r in self.load('lite_center') if r['method'] == m) / 1e6
        put('mb-lite-zstd', f"{lite('LogLite-BZ'):.2f}"), put('mb-lite-xz', f"{lite('LogLite-BL'):.2f}"), put('mb-center', f"{sum(self.center['bind'].values()) / 1e6:.2f}")
        # RQ2
        c = self.contrasts()
        for m in ('private', 'icm', 'rigid'):
            put('extra-' + m, n(c[m]['diff'])), put(f'saving-{m}-pct', f"{c[m]['saving']:.2f}")
        put('unrestricted-gap', n(-c['onesided']['diff'])), put('unrestricted-gap-pct', f"{-100 * c['onesided']['diff'] / c['onesided']['total']:.4f}")
        for k in ('HDFS', 'Thunderbird'):
            put('unrestricted-gap-' + k.lower(), n(own[k] - self.log['onesided'][k]))
        back = {(m, k): own[k] - self.log[m][k] for m in ('private', 'icm', 'rigid') for k in names}
        assert max(back, key=back.get) == ('icm', 'Windows')
        put('loss-icm-windows', n(back['icm', 'Windows']))
        put('extra-icm-thunderbird', n(c['icm']['diff'] - c['icm']['rest'])), put('saving-icm-other15-pct', f"{share(c['icm']['rest'], sum(self.log['icm'][k] for k in rest)):.2f}")
        rigid = self.log['rigid']
        assert (sum(own[k] < rigid[k] for k in rest), [k for k in rest if own[k] == rigid[k]], sum(own[k] > rigid[k] for k in rest)) == (9, ['Apache'], 5)
        put('extra-rigid-thunderbird', n(rigid['Thunderbird'] - own['Thunderbird'])), put('loss-rigid-other15', n(-c['rigid']['rest']))
        put('other15-prexlog', n(sum(own[k] for k in rest))), put('other15-rigid', n(sum(rigid[k] for k in rest)))
        for k in ('HDFS', 'Windows', 'BGL'):
            put('loss-rigid-' + k.lower(), n(own[k] - rigid[k]))
        speed = [self.ours[k]['cs'] / self.arm['private'][k]['cs'] for k in self.order]
        low, high = interval(speed)
        put('speed-private', f'{gm(speed):.3f}'), put('speed-private-low', f'{low:.3f}'), put('speed-private-high', f'{high:.3f}')
        center = {m: sum(v.values()) for m, v in self.center.items()}
        put('center-neighbor', n(center['left'])), put('center-keyed', n(center['right'])), put('center-both', n(center['bind']))
        near = [center[m] for m in ('cheap', 'bind', 'sparse')]
        assert max(near) / min(near) < 1.0002
        against, sizes = 0, {'Loghub': self.log, 'LO2v2': self.lo}

        def advantage(work, m):
            nonlocal against
            score = {r['dataset']: int(r['fit_reward']) - 24 * int(r['fit_dual']) - (0 if m == 'private' else int(r[m + '_reward']) - 24 * int(r[m + '_dual'])) for r in self.ports[work]}
            assert min(score.values()) >= 0
            if work == 'Loghub':
                against += sum(sizes[work][m][k] < sizes[work]['bind'][k] for k in score)
            return sum(score.values())
        for m in ('rigid', 'icm', 'private'):
            put(f'score-{m}-million', f"{advantage('Loghub', m) / 1e6:,.1f}")
            put(f'lo-larger-{m}', sum(self.lo['bind'][k] > self.lo[m][k] for k in self.lo['bind']))
        assert against == 9
        # RQ3
        P = lambda col, w='Loghub': self.ports_sum(w, col)
        put('relations-million', f"{P('links') / 1e6:.1f}"), put('relations-without-reward-pct', f"{100 - share(P('profitable'), P('links')):.0f}")
        put('exports', n(P('fit_dual'))), put('exports-price0', n(P('free_dual'))), put('exports-saved-pct', f"{100 - share(P('fit_dual'), P('free_dual')):.2f}")
        put('reward-kept-pct', f"{share(P('fit_reward'), P('free_reward')):.3f}"), put('reward-lost', n(P('free_reward') - P('fit_reward'))), put('reward-bound', n(24 * (P('free_dual') - P('fit_dual'))))
        assert P('free_reward') - P('fit_reward') <= 24 * (P('free_dual') - P('fit_dual'))
        big = next(r for r in self.ports['Loghub'] if r['dataset'] == 'Thunderbird')
        put('exports-thunderbird', n(int(big['fit_dual']))), put('exports-read', n(P('used_dual'))), put('exports-read-thunderbird', n(int(big['used_dual']))), put('exports-read-pct', f"{share(P('used_dual'), P('fit_dual')):.2f}")
        put('stored-share-pct', f"{share(P('switched'), P('proposed')):.2f}"), put('references-across-million', f"{P('dual_contacts') / 1e6:.0f}"), put('references-across-pct', f"{share(P('dual_contacts'), P('switched')):.2f}")
        e = {m: self.entries(m) for m in ('bind', 'onesided', 'rigid', 'icm')}
        size = {m: sum(v) for m, v in e.items()}
        gap = {k: sum(self.entries('onesided', [k])) - sum(self.entries('bind', [k])) for k in names}
        before = {k: sum(self.entries('onesided', [k])) for k in names}
        saved = sum(gap.values())
        put('entries-saved', n(saved)), put('entries-saved-pct', f"{share(saved, size['onesided']):.2f}"), put('entries-saved-thunderbird', n(gap['Thunderbird']))
        put('entries-saved-thunderbird-pct', f"{share(gap['Thunderbird'], before['Thunderbird']):.2f}"), put('entries-saved-other15-pct', f"{share(sum(gap[k] for k in rest), sum(before[k] for k in rest)):.2f}")
        put('rules-prexlog', n(e['bind'][0])), put('rules-unrestricted', n(e['onesided'][0])), put('rules-saved', n(e['onesided'][0] - e['bind'][0]))
        def fall(column, sources):
            return sum(int(self.split['onesided', k][column]) - int(self.split['bind', k][column]) for k in sources)
        # Net differences of totals. The three classes partition the entries of each configuration.
        assert all(int(r[c]) == int(self.state[key][c]) for key, r in self.split.items() for c in ('entries', 'implicit'))
        zero, choice, rules = fall('option_zero_entries', names), fall('choice_entries', names), e['onesided'][0] - e['bind'][0]
        assert zero + choice + rules == saved
        put('zero-saved', n(zero)), put('zero-saved-share-pct', f'{share(zero, saved):.2f}'), put('zero-saved-share-other15-pct', f"{share(fall('option_zero_entries', rest), sum(gap[k] for k in rest)):.2f}")
        put('choice-saved', n(choice)), put('choice-saved-share-pct', f'{share(choice, saved):.2f}'), put('rules-saved-share-pct', f'{share(rules, saved):.2f}')
        put('entries-below-rigid-pct', f"{100 - share(size['bind'], size['rigid']):.2f}"), put('entries-below-icm-pct', f"{100 - share(size['bind'], size['icm']):.2f}")
        put('rules-icm-factor', f"{e['icm'][0] / e['bind'][0]:.1f}"), put('reward-icm-pct', f"{share(P('icm_reward'), P('free_reward')):.2f}")
        put('relations-icm', n(P('icm_active_clauses'))), put('relations-prexlog', n(P('fit_active_clauses')))
        less = [share(saved - gap[k], size['onesided'] - before[k]) for k in rest]
        put('loo-entries-low', f'{min(less):.2f}'), put('loo-entries-high', f'{max(less):.2f}')
        block = [(r['dataset'], int(r['onesided_entries']) - int(r['bind_entries'])) for r in self.load('rule_entries')]
        assert sum(v for _, v in block) == saved
        for tag, part in (('blocks', block), ('blocks-other15', [b for b in block if b[0] != 'Thunderbird'])):
            v = [x for _, x in part]
            put(tag + '-fewer', n(sum(x > 0 for x in v))), put(tag + '-equal', n(sum(x == 0 for x in v))), put(tag + '-more', n(sum(x < 0 for x in v)))
            if tag == 'blocks':
                put('blocks-median', f'{st.median(v):g}')
            else:
                assert st.median(v) == 1
        assert before['Apache'] == gap['Apache'] == 0 and sum(v < 0 for v in gap.values()) == 3
        peak = {m: max(int(self.state[m, k]['peak_entries']) for k in names) for m in e}
        put('peak-prexlog', n(peak['bind'])), put('peak-unrestricted', n(peak['onesided'])), put('peak-icm', n(peak['icm']))
        for tag, runs in (('prexlog', self.ours), ('unrestricted', self.arm['onesided']), ('rigid', self.arm['rigid'])):
            put('rss-' + tag, f"{max(v['decode_mib'] for v in runs.values()):.2f}")
        # RQ4
        lo = {m: sum(v.values()) for m, v in self.lo.items()}
        worse = [self.lo['bind'][k] / self.lo['LN'][k] - 1 for k in self.lo['LN']]
        assert min(worse) > 0
        put('lo-prexlog', n(lo['bind'])), put('lo-lognexus', n(lo['LN'])), put('lo-loss-low', f'{100 * min(worse):.1f}'), put('lo-loss-high', f'{100 * max(worse):.1f}'), put('lo-loss-pct', f"{share(lo['bind'], lo['LN']) - 100:.2f}")
        put('lo-deficit', n(lo['bind'] - lo['LN'])), put('lo-deficit-private', n(lo['private'] - lo['LN'])), put('lo-deficit-private-pct', f"{share(lo['private'] - lo['LN'], lo['bind'] - lo['LN']):.1f}")
        put('lo-loss-private', n(lo['bind'] - lo['private'])), put('lo-loss-rigid', n(lo['bind'] - lo['rigid'])), put('lo-gap-unrestricted', n(lo['bind'] - lo['onesided']))
        put('lo-score-private-million', f"{advantage('LO2v2', 'private') / 1e6:.2f}"), put('lo-score-rigid', n(advantage('LO2v2', 'rigid')))
        put('lo-stored-share-pct', f"{share(P('switched', 'LO2v2'), P('proposed', 'LO2v2')):.2f}"), put('lo-reference-share-pct', f"{share(P('switched', 'LO2v2'), P('scalars', 'LO2v2')):.2f}")
        put('lo-values-per-relation', f"{P('scalars', 'LO2v2') / P('links', 'LO2v2'):.0f}"), put('values-per-relation', f"{P('scalars') / P('links'):.0f}")
        tb = {m: sum(v.values()) for m, v in self.trace.items()}
        fast = {r['dataset']: r for r in self.load('trace_reference')}
        lead = {m: [float(r[m]) / float(fast[r['dataset']][m]) for r in self.load('trace_controls') if r['mode'] == 'bind'] for m in ('cs', 'ds')}
        assert min(lead['cs'] + lead['ds']) > 1 and all(self.trace['bind'][k] < self.trace[m][k] for k in fast for m in ('LN', 'private', 'rigid', 'icm'))
        put('tb-prexlog', n(tb['bind'])), put('tb-lognexus', n(tb['LN'])), put('tb-gm-cs', f"{gm(lead['cs']):.2f}"), put('tb-gm-ds', f"{gm(lead['ds']):.2f}"), put('tb-saving-lognexus-pct', f"{100 - share(tb['bind'], tb['LN']):.2f}")
        for m in ('private', 'rigid', 'icm'):
            put(f'tb-saving-{m}-pct', f"{100 - share(tb['bind'], tb[m]):.2f}")
        put('tb-gap-unrestricted', n(tb['bind'] - tb['onesided']))
        for work, t in (('loghub', self.log), ('lo', self.lo), ('tb', self.trace)):
            spread = [100 * (1 - t['bind'][k] / t['LN'][k]) for k in t['bind']]
            put(f'spread-{work}-low', minus(f'{min(spread):.1f}')), put(f'spread-{work}-high', minus(f'{max(spread):.1f}'))
        # Theory and worked example
        x = self.load('crossovers')
        margin = [int(r['receivers']) * (int(r['gain']) - 8) - int(r['fee']) - int(r['price']) for r in x]
        assert all(int(r['optimal']) - int(r['rigid']) == max(0, v) and r['rigid'] == r['local'] == r['after_expansion'] for r, v in zip(x, margin))
        put('gap-instances', n(len(x))), put('gap-strict', n(sum(v > 0 for v in margin)))
        d = self.example()
        plan, zero, chosen = d['plans'], d['plans']['optimum_at_price_0'], d['plans']['optimum_at_price_24']
        assert plan['icm']['score_at_price_24'] == plan['rigid']['score_at_price_24'] and len(d['optima_at_price_24']) == 2 and zero['second_exports'] == 2
        put('example-score', n(chosen['score_at_price_24'])), put('example-rigid', n(plan['rigid']['score_at_price_24']))
        put('example-free-reward', n(zero['reward_U'])), put('example-free-score', n(zero['score_at_price_24'])), put('example-selections', n(d['enumerated']))
        put('example-body', n(d['decoder']['bind']['program_bytes'])), put('example-body-rigid', n(d['decoder']['rigid']['program_bytes']))
        put('example-values', n(len(d['trace']))), put('example-contacts', n(sum(r['contacts'] for r in d['relations']))), put('example-proposed', n(d['proposed_references'])), put('example-stored', n(d['stored_references']))
        assert sorted(c['mode'] for c in d['channels']) == [0, 0, 1, 3, 3]
        put('example-channel-values', n(sum(v[2] == 1 for v in d['trace']))), put('example-channel-nonzero', n(sum(v[2] == 1 and v[8] != 0 for v in d['trace'])))
        return out


PAPER = Path(__file__).resolve().parents[1]


def region(tex, name):
    found = re.findall(rf'%% begin {name}\n(.*?)%% end {name}\n', tex, re.S)
    return found[0] if len(found) == 1 else None


def compare(tables, numbers, tex, quoted, every):
    """Differences between the records and a set of table bodies and (name, value) pairs."""
    wrong = [f'table {k}' for k, v in tables.items() if region(tex, k) != v]
    wrong += [f'table {k} is unknown' for k in re.findall(r'%% begin (\w+)\n', tex) if k not in tables]
    wrong += [f'number {k}: {v} instead of {numbers.get(k)}' for k, v in quoted if numbers.get(k) != v]
    return wrong + [f'number {k} is missing' for k in sorted(set(numbers) - {k for k, _ in quoted})] * every


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('results'), a.add_argument('published'), a.add_argument('tex', nargs='?')
    a.add_argument('--check', action='store_true'), a.add_argument('--out', type=Path)
    a = a.parse_args()
    study = Study(a.results, a.published)
    tables, numbers = study.tables(), study.numbers()
    text = '\n'.join(f'%% begin {k}\n{v}%% end {k}\n' for k, v in tables.items())
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / 'tables.tex').write_text(text)
        with open(a.out / 'reported_numbers.csv', 'w', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['name', 'value'])
            w.writerows(numbers.items())
    if a.check:
        if a.tex:
            tex = Path(a.tex).read_text()
            quoted = [q for q in re.findall(r'\\val\{([^{}]*)\}\{([^{}]*)\}', tex) if q != ('NAME', 'VALUE')]
        else:
            tex = (PAPER / 'tables.tex').read_text()
            quoted = [(r['name'], r['value']) for r in rows(PAPER / 'reported_numbers.csv')]
        wrong = compare(tables, numbers, tex, quoted, True)
        for w in wrong:
            print('DIFFERS', w)
        if wrong:
            sys.exit(1)
        print(f'PASS {len(tables)} table bodies and {len(numbers)} numbers agree with the records')
    elif not a.out:
        print(text)
        print('\n'.join(f'{k},{v}' for k, v in numbers.items()))


if __name__ == '__main__':
    main()
