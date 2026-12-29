"""Score advantage against realized archive saving, one point per file or run, for three selection controls."""
from style import *
import numpy as np

STYLE = {'private': ('s', VIOLET), 'icm': ('o', BLUE), 'rigid': ('^', ORANGE)}


def points(results, ports, archives):
    """Difference of the scores at price 24 in units, and archive bytes saved. Private has score zero by definition."""
    size = {(r['mode'], r['dataset']): int(r['archive']) for name in archives for r in read(results, name)}
    score = lambda r, m: 0 if m == 'private' else int(r[m + '_reward']) - 24 * int(r[m + '_dual'])
    return {m: [(r['dataset'], score(r, 'fit') - score(r, m), size[m, r['dataset']] - size['bind', r['dataset']]) for r in read(results, ports)] for m in STYLE}


def short(v):
    a = abs(v)
    s = f'{a / 1e9:g}G' if a >= 1e9 else f'{a / 1e6:g}M' if a >= 1e6 else f'{a / 1e3:g}k' if a >= 1e3 else f'{a:g}'
    return ('−' if v < 0 else '') + s


def draw(results, folder):
    fig, axes = panels(182, [(46, 37, 150, 128), (242, 37, 150, 128)])
    handles = []
    for ax, ports, archives, xlim, ylim, xt, yt in (
            (axes[0], 'primary_ports', ('primary', 'ablation_metrics'), (-4, 1e10), (-3e5, 1.2e8), (0, 10, 1e3, 1e5, 1e7, 1e9), (-1e5, -1e3, 0, 1e3, 1e5, 1e7)),
            (axes[1], 'external_ports', ('transfer_controls',), (-20, 4e5), (-1.2e4, 4e3), (0, 100, 1e3, 1e4, 1e5), (-1e4, -1e3, -100, 0, 100, 1e3))):
        first = ax is axes[0]
        ax.set_xscale('symlog', linthresh=10 if first else 100, linscale=.7)
        ax.set_yscale('symlog', linthresh=100 if first else 10, linscale=.5)
        ax.axhline(0, color=GREY, lw=.7)
        t = np.concatenate([[0], np.geomspace(1, xlim[1], 300)])
        ax.plot(t, t / 8, color=GREY, lw=.8, ls=(0, (4, 2)))
        for m, (shape, color) in STYLE.items():
            data = points(results, ports, archives)[m]
            h, = ax.plot([x for _, x, _ in data], [y for _, _, y in data], ls='', marker=shape, ms=4.4, mfc='none' if m != 'icm' else color, mec=color, mew=.9, clip_on=False, zorder=3)
            if first:
                handles.append((h, 'over ' + NAMES[m]))
        ax.set_xlim(*xlim), ax.set_ylim(*ylim)
        ax.set_xticks(xt, [short(v) for v in xt]), ax.set_yticks(yt, [short(v) for v in yt])
        ax.minorticks_off()
        ax.set_xlabel('Score advantage (units)', labelpad=2)
    axes[0].set_ylabel('Archive saving (bytes)', labelpad=1)
    tie = [(x, y) for k, x, y in points(results, 'primary_ports', ('primary', 'ablation_metrics'))['rigid'] if k == 'Apache']
    assert tie == [(0, 0)]
    axes[0].annotate('Apache', (0, 0), (8, 13), textcoords='offset points', ha='left', va='center', arrowprops=dict(arrowstyle='-', lw=.5, color=GREY, shrinkA=0, shrinkB=2))
    fig.legend([h for h, _ in handles], [n for _, n in handles], loc='upper center', bbox_to_anchor=(.55, 1), ncol=3)
    mark(fig, axes[0], '(a) Loghub, 16 files', 27)
    mark(fig, axes[1], '(b) LO2v2, 16 runs', 27)
    save(fig, folder, 'gain')
