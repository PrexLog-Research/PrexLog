"""Minimum cut around open.from in the worked example, with the capacities of the fitted instance."""
from style import *

HEIGHT = 104


def draw(results, folder):
    d = example(results)
    assert d['plans']['optimum_at_price_24']['reads'][1:3] == 'KN' and d['plans']['optimum_at_price_24']['reads'][7] == 'K'
    reward = {(r['reader'], r['supplier'], r['interface']): r['reward'] for r in d['relations']}
    f = lambda v: f'{v:,}'
    n, k, own = f(reward[2, 1, 'N']), f(reward[7, 1, 'K']), f(reward[1, 7, 'K'])
    price, fee = f(d['settings']['port_price']), f(d['settings']['class_fee'])
    fig, ax = canvas(HEIGHT)
    top, mid, low, edge = HEIGHT - 10, HEIGHT / 2, 10, 205
    ax.add_patch(Polygon([(0, 0), (0, HEIGHT), (edge, HEIGHT), (edge, 0)], closed=True, fc='#f3f3f3', ec='none', zorder=0))
    ax.plot([edge, edge], [0, HEIGHT], color=INK, lw=1.0, ls=(0, (4, 2)), zorder=1)
    nodes = {'s': (12, mid, 11, 's'), 'to': (78, mid, 15, 'z(to)'), 'l': (148, mid, 19, 'ℓ(from)'), 'u': (258, mid, 19, 'u(from)'),
             'ack': (324, mid, 17, 'z(ack)'), 't': (WIDTH - 12, mid, 11, 't'), 'from': (232, low, 19, 'z(from)'), 'A': (148, top, 15, 'A(to)')}
    for x, y, w, label in nodes.values():
        box(ax, x - w, y - 9, 2 * w, 18, INK, 'white', .8, 8.9, zorder=4)
        text(ax, x, y, label, zorder=5)

    def link(start, end, label, at, color=INK, lw=1.0, style='-'):
        arrow(ax, start, end, color, 0, style, lw, 7 if lw < 1.5 else 9)
        text(ax, *at, label, color)

    dash = (0, (3.2, 1.6))
    link((23, mid), (63, mid), n, (42, mid + 7.5), ORANGE)
    link((93, mid), (129, mid), n, (110, mid + 7.5), ORANGE)
    link((167, mid), (239, mid), f'price {price}', (186, mid + 8), INK, 1.9)
    link((277, mid), (307, mid), k, (291, mid + 7.5), BLUE, 1.0, dash)
    link((341, mid), (WIDTH - 23, mid), k, (351, mid - 7.5), BLUE, 1.0, dash)
    link((86, mid + 9), (133, top - 3), 'M', (99, (mid + top) / 2 + 5.5), GREY)
    link((163, top - 1), (WIDTH - 15, mid + 9.5), f'class fee {fee}', (292, (mid + top) / 2 + 12), INK, 1.9)
    link((252, mid - 9), (239, low + 9), 'M', (254, (mid + low) / 2 - 1), GREY)
    link((216, low + 8), (161, mid - 9), 'M', (183, (mid + low) / 2 - 5), GREY)
    link((251, low), (WIDTH - 13, mid - 9), own, (300, low + 3), BLUE, 1.0, dash)
    text(ax, 4, 8, 'source side, label 0', GREY, 'left')
    text(ax, WIDTH - 2, 8, 'sink side, label 1', GREY, 'right')
    save(fig, folder, 'cut')
