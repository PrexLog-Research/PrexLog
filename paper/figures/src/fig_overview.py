"""Overview: three rows of the worked example, its rewards, the scores of four selections, and the residuals."""
from style import *


def draw(results, folder):
    d = example(results)
    assert d['trace_fields'] == ['row', 'hole', 'channel', 'site', 'value', 'predictor', 'private', 'proposed', 'emitted']
    rows = {}
    for t, _, _, site, value, _, private, _, emitted in d['trace']:
        rows.setdefault(t, []).append(dict(site=site, value=value, private=private, stored=emitted))
    reward = {(r['reader'], r['supplier'], r['interface']): r['reward'] for r in d['relations']}
    plans, coded = d['plans'], d['decoder']
    fee, price = d['settings']['class_fee'], d['settings']['port_price']
    f = '{:,}'.format
    # Sites 1 and 2 are open.from and open.to, 7 is ack.from, 4 and 5 are stat.rtt and stat.wait. Rows are zero-based.
    a, b, c = 4, 10, 14
    req, start, end = (rows[a][k]['value'] for k in range(3))
    assert rows[b][0]['value'] == rows[c][0]['value'] == req and rows[b][1]['value'] == start and rows[c][1]['value'] == end
    fig, ax = canvas(221)

    # Panel (a): log rows with the two kinds of reference.
    ys = [196.5, 164.5, 132.5]
    lines = [('open', [('req=', req), ('from=', start), ('to=', end)], ''), ('ack', [('req=', req), ('from=', start), ('in ', rows[b][2]['value'])], ' us'),
             ('open', [('req=', req), ('from=', end), ('to=', rows[c][2]['value'])], '')]
    xs, spot = [43, 82, 149], {}
    for y, t, (verb, fields, tail) in zip(ys, (a, b, c), lines):
        text(ax, 0, y, f'{t + 1}', GREY, 'left')
        text(ax, 18, y, verb, ha='left')
        for x, (key, value) in zip(xs, fields):
            label = text(ax, x, y, key, ha='left')
            fig.canvas.draw()
            number = text(ax, label.get_window_extent().x1 / fig.dpi * 72 + 1.5, y, str(value), ha='left')
            fig.canvas.draw()
            q = number.get_window_extent()
            x0, x1 = q.x0 / fig.dpi * 72 - 1.6, q.x1 / fig.dpi * 72 + 1.6
            box(ax, x0, y - 6.3, x1 - x0, 12.6, 'none', PALE if key == 'req=' else 'white' if key == 'in ' else MINT if key == 'to=' else SKY, zorder=0)
            spot[t, key] = (x0, x1, y)
            if tail and key == 'in ':
                text(ax, x1 + .5, y, tail, ha='left')
    mid = lambda k: sum(spot[a, k][:2]) / 2
    for t in (a, c):
        y = spot[t, 'from='][2]
        arrow(ax, (mid('from='), y + 6.6), (mid('to='), y + 6.6), ORANGE, -.2)
    for p, q in ((a, b), (b, c)):
        arrow(ax, (mid('from='), spot[p, 'from='][2] - 6.6), (mid('from='), spot[q, 'from='][2] + 6.6), BLUE, 0, (0, (3.2, 1.6)))
        ax.plot([mid('req=')] * 2, [spot[p, 'req='][2] - 7, spot[q, 'req='][2] + 7], color=GREY, lw=.6, ls=':')
    text(ax, mid('req=') - 5, ys[0] - 15.5, 'key', GREY, 'right')
    text(ax, (mid('from=') + mid('to=')) / 2, ys[0] + 17.5, 'neighbor', ORANGE)
    for y in (ys[0], ys[1] + 4):
        text(ax, mid('from=') + 5, y - 15.5, 'keyed', BLUE, 'left')
    text(ax, 103, 109, '(a) Three rows of one transfer')

    # Panel (b): sites, rewards, and exports.
    def site(x, y, name, w=50):
        box(ax, x, y, w, 15, INK, 'white')
        text(ax, x + w / 2, y + 7.2, name)
    site(228, 190, 'open.from')
    site(344, 190, 'open.to')
    site(228, 140, 'ack.from')
    site(303, 155, 'stat.rtt', 38)
    site(356, 155, 'stat.wait', 38)
    arrow(ax, (278, 197.5), (344, 197.5), ORANGE)
    text(ax, 311, 205.5, f(reward[2, 1, 'N']), ORANGE)
    text(ax, 311, 189, f'opens for {price}', ORANGE)
    arrow(ax, (243, 190), (243, 155), BLUE, 0, (0, (3.2, 1.6)))
    arrow(ax, (263, 155), (263, 190), BLUE, 0, (0, (3.2, 1.6)))
    text(ax, 239, 172.5, f(reward[7, 1, 'K']), BLUE, 'right')
    text(ax, 267, 172.5, f(reward[1, 7, 'K']), BLUE, 'left')
    ax.plot([341, 356], [162.5] * 2, color=GREY, lw=.8, ls=(0, (1.2, 1.6)))
    extra = reward[5, 4, 'N'] - reward[5, 5, 'K']
    assert extra - fee == plans['optimum_at_price_0']['reward_U'] - plans['optimum_at_price_24']['reward_U'] < price
    text(ax, WIDTH, 145, f'gain {reward[5, 4, "N"]} − {reward[5, 5, "K"]} = {extra}', GREY, 'right')
    text(ax, WIDTH, 132.5, f'fee {fee}: {extra - fee} left, below {price}', GREY, 'right')
    text(ax, 311, 109, '(b) Rewards and exports')

    # Panel (c): scores at price 24.
    unit = 82 / plans['optimum_at_price_24']['score_at_price_24']
    for k, (name, label) in enumerate((('rigid', 'Rigid'), ('icm', 'ICM'), ('optimum_at_price_0', 'Price 0'), ('optimum_at_price_24', 'PrexLog'))):
        y, value = 87 - 14.5 * k, plans[name]['score_at_price_24']
        text(ax, 42, y, label, ha='right')
        box(ax, 47, y - 4.8, value * unit, 9.6, INK, SKY if k == 3 else PALE, .6, .01)
        text(ax, 51 + value * unit, y, f(value), ha='left')
    text(ax, 0, 24, f'{len(d["optima_at_price_24"])} of {d["enumerated"]:,} selections score {f(plans["optimum_at_price_24"]["score_at_price_24"])}.', ha='left')
    text(ax, 84, 6, '(c) Score at price 24')

    # Panel (d): the reference prediction of each field and its residuals.
    head, left = 89, 184
    for x, s, ha in ((left, 'Row and field', 'left'), (left + 63, 'Prediction', 'left'), (358, 'Private', 'right'), (WIDTH, 'Stored', 'right')):
        text(ax, x, head, s, ha=ha)
    ax.plot([left, WIDTH], [head - 7.5] * 2, color=INK, lw=.6)
    offset = end - start
    table = [(b, 1, 'ack.from', f'{start}', BLUE), (c, 1, 'open.from', f'{start} + 0', BLUE), (c, 2, 'open.to', f'{end} + {offset}', ORANGE)]
    for k, (t, hole, name, guess, color) in enumerate(table):
        y, q = head - 16.5 - 14.5 * k, rows[t][hole]
        assert q['value'] - eval(guess, {}) == q['stored']
        text(ax, left, y, f'{t + 1}  {name}', ha='left')
        text(ax, left + 63, y, guess, color, 'left')
        text(ax, 358, y, f(q['private']), ha='right')
        text(ax, WIDTH, y, f(q['stored']), ha='right')
    ax.plot([left, WIDTH], [head - 52] * 2, color=INK, lw=.6)
    text(ax, left, 24, f'Numeric part before XZ: {coded["bind"]["program_bytes"]} bytes, {coded["rigid"]["program_bytes"]} for Rigid.', ha='left')
    text(ax, 289, 6, '(d) Predictions and residuals')
    save(fig, folder, 'overview')
