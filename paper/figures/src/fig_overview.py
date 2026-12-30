"""Overview: row 15 of the worked example on its way through the complete codec and back."""
from style import *

HEIGHT = 237.5
TINT, STORED, BAND = '#f3f3f3', '#c3e2d5', '#44505c'
DASH, FINE = (0, (3.2, 1.6)), (0, (2.2, 1.4))


def draw(results, folder):
    d = example(results)
    assert d['trace_fields'] == ['row', 'hole', 'channel', 'site', 'value', 'predictor', 'private', 'proposed', 'emitted']
    rows, proposed = {}, [0] * 5
    for t, _, channel, _, value, predictor, _, _, emitted in d['trace']:
        rows.setdefault(t, []).append((value, emitted))
        proposed[channel] += predictor > 0
    reward = {(r['reader'], r['supplier'], r['interface']): r['reward'] for r in d['relations']}
    plans, coded, chosen = d['plans'], d['decoder'], d['plans']['optimum_at_price_24']
    fee, price = d['settings']['class_fee'], d['settings']['port_price']
    f = '{:,}'.format
    # Sites 1 and 2 are open.from and open.to, 7 is ack.from, 4 and 5 are stat.rtt and stat.wait. Rows are zero-based.
    a, b, c = 4, 10, 14
    (req, _), (start, _), (end, _) = rows[a]
    assert rows[b][0][0] == rows[c][0][0] == req and rows[b][1][0] == start and rows[c][1][0] == end
    assert (chosen['reads'][1], chosen['reads'][2], chosen['reads'][7], chosen['exports_both']) == ('K', 'N', 'K', '010000000')
    # Channels are req, from, to, rtt with the duration after "in", and wait. Modes are 0 original, 1 private, 3 references with codes.
    assert [q['mode'] for q in d['channels']] == [0, 3, 3, 1, 0] and proposed[0] == 0
    assert sum(proposed) == d['proposed_references'] and proposed[1] + proposed[2] == d['stored_references'] == coded['bind']['substitutions']
    fig, ax = canvas(HEIGHT)
    left, right = (0, 209), (224, WIDTH)
    low, high = (24, 124), (137, HEIGHT)

    def extent(t):
        fig.canvas.draw()
        q = t.get_window_extent()
        return q.x0 / fig.dpi * 72, q.x1 / fig.dpi * 72

    def measured(x, y, s, color=INK, **k):
        return extent(text(ax, x, y, s, color, 'left', **k))[1]

    def chip(x0, x1, y, kind, h=12):
        """Filled boxes are stored, dashed boxes are inferred by the decoder."""
        stored = kind == 'stored'
        box(ax, x0, y - h / 2, x1 - x0, h, INK if stored else GREY, STORED if stored else 'white', .6, 1.5, ls='-' if stored else FINE, zorder=1)

    def label(x, y, s, kind='stored'):
        """A chip as wide as its text, starting at x. Returns its right edge."""
        x1 = measured(x + 3, y, s, zorder=5) + 3
        chip(x, x1, y, kind)
        return x1

    def phase(span, lane, s):
        """A stage with its name in a dark band."""
        box(ax, span[0], lane[0], span[1] - span[0], lane[1] - lane[0], 'none', TINT, 0, 3, zorder=-2)
        ax.add_patch(plt.Rectangle((span[0], lane[1] - 14), span[1] - span[0], 14, fc=BAND, ec='none', zorder=-1))
        text(ax, sum(span) / 2, lane[1] - 7.4, s, 'white')
    phase(left, high, '(a) Parse rows into field sites')
    phase(right, high, '(b) Select by minimum cut')
    phase(right, low, '(c) Choose one format per channel')
    phase(left, low, '(d) Restore row 15')

    # (a) Three rows, their sites, and the two kinds of supplier.
    ys, xs, spot = [HEIGHT - 30, HEIGHT - 53.5, HEIGHT - 80.5], [41, 81, 147.5], {}
    lines = [('open', [('req=', req), ('from=', start), ('to=', end)], ''), ('ack', [('req=', req), ('from=', start), ('in ', rows[b][2][0])], ' us'),
             ('open', [('req=', req), ('from=', end), ('to=', rows[c][2][0])], '')]

    def log_row(y, t, verb, fields, tail):
        text(ax, 4, y, f'{t + 1}', GREY, 'left')
        text(ax, 18.5, y, verb, ha='left')
        for x, (key, value) in zip(xs, fields):
            x0 = measured(x, y, key)
            spot[t, key] = (x0, measured(x0, y, str(value) + (tail if key == 'in ' else ''), zorder=5))
    printed = low[1] - 23.5
    for y in (ys[2], printed):
        box(ax, 1.5, y - 7.5, 206, 15, INK, 'white', .9, 3, zorder=0)
    for y, t, line in zip(ys, (a, b, c), lines):
        log_row(y, t, *line)
    mid = lambda key: sum(spot[c, key]) / 2
    for y in (ys[0], ys[2]):
        arrow(ax, (mid('from=') + 6, y + 5), (mid('to='), y + 5), ORANGE, -.17)
    for p, q in ((0, 1), (1, 2)):
        arrow(ax, (mid('from=') - 4, ys[p] - 5), (mid('from=') - 4, ys[q] + 5), BLUE, 0, DASH)
        text(ax, mid('from=') - 9, (ys[p] + ys[q]) / 2 + .5, 'keyed', BLUE, 'right')
    text(ax, (mid('from=') + mid('to=')) / 2 + 3, ys[2] + 16, 'neighbor', ORANGE)
    for key, name in (('req=', 'open.req'), ('from=', 'open.from'), ('to=', 'open.to')):
        text(ax, mid(key), ys[2] - 13.5, name, GREY)

    # (b) Rewards, the two second exports in question, and the score of the selection.
    def site(x, y, name, w):
        box(ax, x, y - 7, w, 14, INK, 'white', .8)
        text(ax, x + w / 2, y - .2, name)

    def port(x, y, opened):
        ax.add_patch(Circle((x, y), 2.7, ec=ORANGE, fc=ORANGE if opened else 'white', lw=1.1, zorder=6))
    x0, x1 = right[0] + 5, right[1] - 5
    top, middle, bottom = HEIGHT - 24, HEIGHT - 60, HEIGHT - 86.5
    site(x0, top, 'ack.from', 47), site(x0, middle, 'open.from', 47)
    site(x1 - 40, middle, 'open.to', 40), site(x0, bottom, 'stat.rtt', 41), site(x1 - 42, bottom, 'stat.wait', 42)
    arrow(ax, (x0 + 25.5, top - 7), (x0 + 25.5, middle + 7), BLUE, 0, DASH)
    arrow(ax, (x0 + 34.5, middle + 7), (x0 + 34.5, top - 7), BLUE, 0, DASH)
    text(ax, x0 + 22, (top + middle) / 2, f(reward[1, 7, 'K']), BLUE, 'right')
    text(ax, x0 + 38.5, (top + middle) / 2, f(reward[7, 1, 'K']), BLUE, 'left')
    for y, cells in ((top, ('PrexLog', 'Rigid')), (top - 11, (f(chosen['score_at_price_24']), f(plans['rigid']['score_at_price_24'])))):
        text(ax, x1 - 29, y, cells[0], ha='right'), text(ax, x1, y, cells[1], ha='right')
    text(ax, x1 - 91, top - 11, 'score', ha='left')
    extra, base = reward[5, 4, 'N'] - reward[5, 5, 'K'], reward[2, 1, 'N']
    assert extra - fee == plans['optimum_at_price_0']['reward_U'] - chosen['reward_U'] < price < base - fee
    assert not any(s == 2 and v for (s, _, side), v in reward.items() if side == 'K')
    arrow(ax, (x0 + 49, middle), (x1 - 40, middle), ORANGE)
    ax.plot([x0 + 44, x1 - 42], [bottom] * 2, color=GREY, lw=.9, ls=(0, (1.2, 1.6)))
    port(x0 + 47, middle, True), port(x0 + 41, bottom, False)
    for x, y, gain, verdict in (((x0 + x1 + 7) / 2, middle, base, 'opens'), ((x0 + x1 - 1) / 2, bottom, extra, 'stays closed')):
        text(ax, x, y + 6.8, f'{f(gain)} {">" if gain > fee + price else "<"} {fee} + {price}', ORANGE if gain == base else INK)
        text(ax, x, y - 6.8, f'export {verdict}')

    # (c) The choice that each channel makes after the cut: proposed references by channel, and how many the format keeps.
    # Choices are outlined and not filled. Only the streams below them are fields of the archive.
    centre = sum(right) / 2
    columns = [(x0, 52), (x0 + 58, 49), (x0 + 113, 47.4)]
    members = ((('from', 1), ('to', 2)), (('rtt, in', 3),), (('wait', 4), ('req', 0)))
    y0, down = low[1] - 30, lambda k: low[1] - 42.3 - (10.8 * k if k < 2 else 11.3 * k)
    for (x, w), kind, channels in zip(columns, ('reference', 'private', 'original'), members):
        arrow(ax, (centre, low[1] - 14), (x + w / 2, y0 + 6), GREY, 0, '-', .9, 6)
        box(ax, x, y0 - 5.7, w, 11.4, INK, 'white', .6, 5.6, zorder=1)
        text(ax, x + w / 2, y0 - .2, kind, zorder=5)
        kept = sum(proposed[channel] for _, channel in channels if d['channels'][channel]['mode'] > 1)
        for k, (name, count) in enumerate([(name, proposed[channel]) for name, channel in channels] + [('', None)] * (2 - len(channels)) + [('kept', kept)]):
            if name:
                text(ax, x + 3, down(k), name, ha='left'), text(ax, x + w - 3, down(k), f(count), ha='right')
        ax.plot([x + 3, x + w - 3], [down(1.5) - .9] * 2, color=INK, lw=.5)
    text(ax, x0, down(3), f'numeric part {coded["bind"]["program_bytes"]} bytes, Rigid {coded["rigid"]["program_bytes"]}', ha='left')

    def streams(x, y):
        """Plans are the reader, export, and private predictor settings of each site."""
        for s in ('plans', 'modes', 'codes', 'values', 'layouts'):
            x = label(x, y, s) + 2.5
        return x
    streams(x0 - 1.5, low[0] + 8)

    # (d) The field req is literal. The other two are supplier + offset + residual.
    log_row(printed, c, *lines[2])
    lanes = [printed - 17.5 - 14 * k for k in range(3)]
    for y, name in zip(lanes, ('= supplier', '+ offset', '+ residual')):
        text(ax, 4, y, name, ha='left')
    for key, supplier, offset, (value, residual), color in (('from=', start, 0, rows[c][1], BLUE), ('to=', end, end - start, rows[c][2], ORANGE)):
        assert supplier + offset + residual == value
        edge = spot[c, key][1]
        for y, s, look, kind in ((lanes[0], str(supplier), color, 'inferred'), (lanes[1], str(offset), INK, 'inferred'), (lanes[2], str(residual), INK, 'stored')):
            chip(extent(text(ax, edge, y, s, look, 'right', zorder=5))[0] - 3, edge + 3, y, kind)
    text(ax, spot[c, 'from='][0] - 6, lanes[0], f'row {b + 1}', BLUE, 'right')
    assert rows[c][0][0] == rows[c][0][1]
    text(ax, mid('req='), lanes[1], 'literal', GREY)
    edge = spot[c, 'req='][1]
    text(ax, edge, lanes[2], str(rows[c][0][1]), ha='right', zorder=5)
    chip(spot[c, 'req='][0] - 3, edge + 3, lanes[2], 'stored')
    # The supplier of open.to is the value of open.from that the decoder has just printed in the same row.
    arrow(ax, (spot[c, 'from='][1] - 5, printed - 4.5), (spot[c, 'to='][0] - 3.5, lanes[0] + 2.5), ORANGE, .22, z=7)
    streams(18, low[0] + 8)

    # Archive lane, from right to left.
    lane = (('pack', 32), ('LZMA2', 42), ('compressed archive', 88), ('inverse LZMA2', 72), ('unpack', 40))
    y, x, step = 8, WIDTH - .5, (WIDTH - 1 - sum(w for _, w in lane)) / (len(lane) - 1)
    for s, w in lane:
        solid = s == 'compressed archive'
        box(ax, x - w, y - 7, w, 14, INK, INK if solid else 'white', .8, 2)
        text(ax, x - w / 2, y - .2, s, 'white' if solid else INK)
        x -= w
        if s != 'unpack':
            arrow(ax, (x, y), (x - step, y), GREY, 0, '-', 1.8, 10)
            x -= step
    # Path of the record.
    arrow(ax, (left[1], 178), (right[0] + 1, 178), GREY, 0, '-', 2.8, 14)
    arrow(ax, (centre + 60, high[0]), (centre + 60, low[1] - .5), GREY, 0, '-', 2.8, 14)
    text(ax, centre + 50, (high[0] + low[1]) / 2, f'{d["proposed_references"]} references proposed', ha='right')
    arrow(ax, (WIDTH - 16, low[0]), (WIDTH - 16, 15), GREY, 0, '-', 1.8, 10)
    arrow(ax, (20, 15), (20, low[0]), GREY, 0, '-', 1.8, 10)
    x = 30
    for kind, name in (('stored', 'stored'), ('inferred', 'inferred by the decoder')):
        chip(x, x + 13, sum((low[1], high[0])) / 2, kind, 9)
        x = measured(x + 17, sum((low[1], high[0])) / 2, name) + 13
    save(fig, folder, 'overview')
