"""Minimum cut around open.from in the worked example, with the capacities of the fitted instance."""
from style import *


def draw(results, folder):
    d = example(results)
    assert d['plans']['optimum_at_price_24']['reads'][1:3] == 'KN' and d['plans']['optimum_at_price_24']['reads'][7] == 'K'
    reward = {(r['reader'], r['supplier'], r['interface']): r['reward'] for r in d['relations']}
    f = lambda v: f'{v:,}'
    n, k, own = f(reward[2, 1, 'N']), f(reward[7, 1, 'K']), f(reward[1, 7, 'K'])
    price, fee = f(d['settings']['port_price']), f(d['settings']['class_fee'])
    fig, ax = canvas(126.5)
    top, mid, low, edge = 106.5, 62, 12, 207
    ax.add_patch(Polygon([(0, 42), (0, 126.5), (edge, 126.5), (edge, 42)], closed=True, fc=PEACH, ec='none', alpha=.55, zorder=0))
    ax.plot([edge, edge], [0, 126.5], color=GREY, lw=.9, ls=(0, (4, 2)), zorder=1)
    nodes = {'s': (12, mid, 11, 's'), 'to': (88, mid, 15, 'z(to)'), 'l': (164, mid, 19, 'ℓ(from)'), 'u': (249, mid, 19, 'u(from)'),
             'ack': (317, mid, 17, 'z(ack)'), 't': (WIDTH - 12, mid, 11, 't'), 'from': (232, low, 19, 'z(from)'), 'A': (164, top, 15, 'A(to)')}
    for x, y, w, label in nodes.values():
        box(ax, x - w, y - 9, 2 * w, 18, INK, 'white', .8, 8.9, zorder=4)
        text(ax, x, y, label, zorder=5)

    def link(start, end, label, at, color=INK, lw=1.0):
        arrow(ax, start, end, color, 0, '-', lw)
        text(ax, *at, label, color)

    link((23, mid), (73, mid), n, (47, mid + 8), ORANGE)
    link((103, mid), (145, mid), n, (122, mid + 8), ORANGE)
    link((183, mid), (230, mid), price, (194, mid + 8), INK, 1.7)
    link((268, mid), (300, mid), k, (283, mid + 8), BLUE)
    link((334, mid), (WIDTH - 23, mid), k, (349, mid - 8), BLUE)
    link((97, mid + 9), (149, top - 3), 'M', (113, mid + 26), GREY)
    link((179, top - 1), (WIDTH - 16, mid + 10), fee, (272, top - 5), INK, 1.7)
    link((243, mid - 9), (238, low + 9), 'M', (250, low + 24), GREY)
    link((217, low + 8), (177, mid - 9), 'M', (187, low + 18), GREY)
    link((251, low + 1), (WIDTH - 17, mid - 10), own, (330, low + 11), BLUE)
    text(ax, 4, 114, 'source side, label 0', GREY, 'left')
    text(ax, WIDTH - 2, 114, 'sink side, label 1', GREY, 'right')
    save(fig, folder, 'cut')
