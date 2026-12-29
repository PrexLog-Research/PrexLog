"""Replay the worked example from the definitions of the paper, without the codec.

The script generates the log from its seed, reads the numbers, and derives channels, sites, private predictors,
contacts, rewards, both optima, and for each of the 720 values the private residual, the proposed residual, and the
emitted number. It compares all of them with results/worked_example.json, which the frozen codec produced.
The format of each channel is taken from the record, since it depends on compressed sample sizes.

Usage: trace.py WORKED_EXAMPLE_JSON [--log FILE] [--self-test]
  --log FILE    also compare the generated log with FILE
  --self-test   alter the record in several ways, each of which must be detected
Standard library and NumPy only.
"""
import argparse
import copy
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

D, FEE, PRICE, ADMISSION, TOLL, FLAG = 10 ** 18, 24, 24, 8, 6, 1
FIELDS = ['row', 'hole', 'channel', 'site', 'value', 'predictor', 'private', 'proposed', 'emitted']


class Mismatch(Exception):
    pass


def same(what, ours, record):
    if ours != record:
        raise Mismatch(f'{what}: derived {str(ours)[:160]}, recorded {str(record)[:160]}')


def fixture():
    state = 1

    def draw(n):
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) % 2 ** 64
        return (state >> 33) % n
    live = []
    for _ in range(12):
        number, start = 100 + draw(900), 4096 * (1 + draw(4000))
        live.append([number, start, 20 + draw(70), False])
    rows = []
    for _ in range(240):
        t = live[draw(12)]
        if draw(100) < 16:
            rows.append(f'stat req={t[0]} rtt {t[2]} wait {t[2] + draw(40)} ms')
        elif not t[3]:
            rows.append(f'open req={t[0]} from={t[1]} to={t[1] + 64}')
            t[3] = True
        else:
            rows.append(f'ack req={t[0]} from={t[1]} in {200 + draw(700)} us')
            t[1], t[3] = t[1] + 64, False
    return '\n'.join(rows) + '\n'


def delta(x, y):
    return (x - y + D // 2) % D - D // 2


def length(x, y):
    d = delta(x, y)
    return 2 * (1 + (2 * d if d >= 0 else -2 * d - 1)).bit_length() - 1


def parse(log):
    """Layouts by first use, one site per hole, and channels from the characters around each hole."""
    kind = lambda c: 'letter' if c.isalpha() else 'blank' if c <= ' ' else c
    layouts, rows, count = {}, [], Counter()
    for line in log.splitlines():
        text = re.split(r'\d+', line)
        key = tuple(text)
        layouts.setdefault(key, len(layouts))
        count[key] += 1
        rows.append((key, [int(v) for v in re.findall(r'\d+', line)]))
    context, weight = {}, Counter()
    for key in layouts:
        seen, context[key] = Counter(), []
        for j in range(len(key) - 1):
            pair = (kind(key[j][-1]), kind(key[j + 1][0]) if key[j + 1] else 'end')
            context[key].append((*pair, seen[pair]))
            seen[pair] += 1
            weight[context[key][-1]] += count[key]
    enough = max(32, len(rows) // 150)
    channel, number, site, sites = {}, {}, {}, []
    for key in layouts:
        assert count[key] >= 16
        for j, c in enumerate(context[key]):
            name = c if weight[c] >= enough else j
            channel[key, j] = number.setdefault(name, len(number))
            site[key, j] = len(sites)
            sites.append((channel[key, j], len(key) - 2 - j))
    return [(t, j, channel[k, j], site[k, j], v) for t, (k, values) in enumerate(rows) for j, v in enumerate(values)], sites


def replay(log, record):
    values, sites = parse(log)
    same('input', dict(rows=log.count('\n'), bytes=len(log), scalars=len(values)), record['input'])
    same('site classes', sites, [(s['channel'], s['reverse']) for s in record['sites']])
    n = len(sites)

    # Private predictors: last value of the site, last value of the channel, or zero.
    sums, at_site, at_channel = [[0, 0, 0] for _ in sites], defaultdict(int), defaultdict(int)
    for _, _, p, i, x in values:
        for k, y in enumerate((at_site[i], at_channel[p], 0)):
            sums[i][k] += length(x, y)
        at_site[i] = at_channel[p] = x
    basis = [2 if s[2] + 12 < min(s[:2]) else int(s[1] < s[0]) for s in sums]
    same('private predictors', basis, [s['private'] for s in record['sites']])

    # Contacts in row order. A keyed supplier is the last value of the channel after the same left value.
    contacts, private, latest, left = [], [], {}, None
    at_site, at_channel = defaultdict(int), defaultdict(int)
    for t, j, p, i, x in values:
        left = left if j else None
        private.append((at_site[i], at_channel[p], 0)[basis[i]])
        contacts.append({'N': left, 'K': latest.get((left[1], p)) if left else None})
        if left:
            latest[left[1], p] = (i, x)
        at_site[i] = at_channel[p] = x
        left = (i, x)

    # Rewards of the three predictors, always or selectively applied. Offsets start at zero.
    gain, offsets, seen = defaultdict(lambda: [[0] * 3, [0] * 3]), {}, Counter()
    for (t, j, p, i, x), base, both in zip(values, private, contacts):
        for d, supplier in both.items():
            if supplier:
                r, y = (i, supplier[0], d), supplier[1]
                first, last = offsets.get(r, (0, 0))
                for k, guess in enumerate((y, y + first, y + last)):
                    g = length(x, base) - length(x, guess)
                    gain[r][0][k] += g
                    gain[r][1][k] += max(0, g - TOLL)
                offsets[r] = (first if r in offsets else delta(x, y), delta(x, y))
                seen[r] += 1
    reward, rule = {}, {}
    for r, (always, selective) in gain.items():
        options = [v for k in range(3) for v in (always[k], selective[k] - FLAG * seen[r])]
        best = max(options)
        rule[r] = 1 + options.index(best) if best > ADMISSION else 0
        reward[r] = max(0, best - ADMISSION)
    recorded = {(r['reader'], r['supplier'], r['interface']): (r['contacts'], r['rule'], r['reward']) for r in record['relations']}
    same('relations', {r: (seen[r], rule[r], reward[r]) for r in sorted(seen)}, dict(sorted(recorded.items())))

    # Every reading (z) with every set of second exports (x).
    code = np.arange(2 ** (2 * n), dtype=np.int64)
    z = [(code >> i) & 1 for i in range(n)]
    x = [(code >> (n + i)) & 1 for i in range(n)]
    total = np.zeros(len(code), np.int64)
    for (i, j, d), w in reward.items():
        side = int(d == 'K')
        total += w * ((z[i] == side) & ((z[j] == side) | (x[j] == 1)))
    for index, side in ((0, 0), (1, 1)):
        for c in {s[index] for s in sites}:
            total -= FEE * np.logical_or.reduce([z[i] == side for i in range(n) if sites[i][index] == c])
    exports = sum(x)
    score = total - PRICE * exports
    word = lambda k: ''.join('NK'[int(z[i][k])] for i in range(n)) + ' ' + ''.join(str(int(x[i][k])) for i in range(n))
    same('enumeration', len(code), record['enumerated'])
    same('optima at price 24', sorted(word(k) for k in np.flatnonzero(score == score.max())), sorted(record['optima_at_price_24']))
    plan = record['plans']
    top = np.flatnonzero(total == total.max())
    fewest = int(exports[top].min())
    same('optimum at price 0', (int(total.max()), fewest, int(total.max()) - PRICE * fewest), tuple(plan['optimum_at_price_0'][k] for k in ('reward_U', 'second_exports', 'score_at_price_24')))
    same('score at price 24', int(score.max()), plan['optimum_at_price_24']['score_at_price_24'])
    same('one export per site', int(total[exports == 0].max()), plan['rigid']['reward_U'])

    # Residuals before the channel decision and emitted numbers after it, for the recorded selection.
    reads, second = plan['optimum_at_price_24']['reads'], plan['optimum_at_price_24']['exports_both']
    same('selection', [(s['reads'], str(s['second'])) for s in record['sites']], list(zip(reads, second)))
    formats = {c['channel']: c for c in record['channels']}
    same('trace fields', FIELDS, record['trace_fields'])
    same('trace length', len(values), len(record['trace']))
    table, stream, table_size = {}, defaultdict(list), Counter()
    for (t, j, p, i, x), base, both, got in zip(values, private, contacts, record['trace']):
        own = delta(x, base)
        supplier, predictor, proposed, r = both[reads[i]], 0, own, None
        if supplier and (reads[supplier[0]] == reads[i] or second[supplier[0]] == '1'):
            r, y = (i, supplier[0], reads[i]), supplier[1]
            first, last = table.get((p, r), (0, 0))
            k = rule[r]
            if (p, r) not in table:
                stream[p].append(k)
                table_size[p] += 1
            if k:
                guess = y + (0, first, last)[(k - 1) // 2]
                if k % 2 or length(x, base) > length(x, guess) + TOLL:
                    predictor, proposed = 1 + (k - 1) // 2, delta(x, guess)
                if k % 2 == 0:
                    stream[p].append(int(predictor > 0))
            table[p, r] = (first if (p, r) in table else delta(x, y), delta(x, y))
        mode = formats[p]['mode']
        same(f'row {t}, hole {j}', [t, j, p, i, x, predictor, own, proposed, x if mode == 0 else own if mode == 1 else proposed], got)
    for p, c in formats.items():
        if c['mode'] == 3:
            same(f'rule stream of channel {p}', (stream[p], table_size[p]), (c['rule_stream'], c['entries']))
        else:
            same(f'tables of channel {p}', (c['mode'] in (0, 1), c['rule_stream'], c['entries']), (True, [], 0))
    use = [(v[5] != 0, formats[v[2]]['mode'] >= 2) for v in record['trace']]
    same('references', (sum(a for a, _ in use), sum(a and b for a, b in use)), (record['proposed_references'], record['stored_references']))
    return len(values), sum(seen.values())


def altered(record):
    """Named changes of the record. The first one is the exchange of private and proposed residuals after a private win."""
    def swap_after_decision(d):
        changed = 0
        for v in d['trace']:
            if v[2] in (3, 4) and v[6] != v[7]:
                v[6], v[7] = v[7], v[6]
                changed += 1
        assert changed == 22

    def one_pair(d):
        v = next(v for v in d['trace'] if v[0] == 77 and v[1] == 1)
        assert v[6:8] == [7, 0]
        v[6], v[7] = 0, 7

    def emitted_proposal(d):
        v = next(v for v in d['trace'] if v[2] == 3 and v[8] != v[7])
        v[8] = v[7]

    def first_contact(d):
        v = next(v for v in d['trace'] if v[0] == 14 and v[1] == 1)
        assert v[7] == 64
        v[7] = v[8] = 0

    def single_optimum(d):
        d['optima_at_price_24'].pop()

    def score_of_free(d):
        d['plans']['optimum_at_price_0']['score_at_price_24'] = d['plans']['optimum_at_price_0']['reward_U']
    for f in (swap_after_decision, one_pair, emitted_proposal, first_contact, single_optimum, score_of_free):
        d = copy.deepcopy(record)
        f(d)
        yield f.__name__, d


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('record', type=Path), a.add_argument('--log', type=Path), a.add_argument('--self-test', action='store_true')
    a = a.parse_args()
    record, log = json.loads(a.record.read_text()), fixture()
    try:
        if a.log:
            same('generated log', log, a.log.read_text())
        n, contacts = replay(log, record)
    except Mismatch as e:
        sys.exit(f'FAIL {e}')
    done = 0
    if a.self_test:
        for name, d in altered(record):
            try:
                replay(log, d)
            except Mismatch:
                done += 1
                continue
            sys.exit(f'FAIL the change {name} was not detected')
    print(f'PASS {n} values, {contacts} contacts, {record["enumerated"]:,} selections' + (f', {done} altered records rejected' if done else ''))


if __name__ == '__main__':
    main()
