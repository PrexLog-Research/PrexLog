"""Score advantage against realized archive saving, one point per file or run, for three selection controls."""
from style import *
import numpy as np

HEIGHT = 184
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
    fig, axes = panels(HEIGHT, [(x, 35, 150, HEIGHT - 47) for x in (46, 242)])
    handles = []
    # The scales are linear up to the thresholds, in units and in bytes, and logarithmic beyond them.
    for ax, ports, archives, units, size, xlim, ylim, xt, yt in (
            (axes[0], 'primary_ports', ('primary', 'ablation_metrics'), 10, 100, (-4, 1e10), (-3e5, 1.2e8), (0, 10, 1e3, 1e5, 1e7, 1e9), (-1e5, -1e3, 0, 1e3, 1e5, 1e7)),
            (axes[1], 'external_ports', ('transfer_controls',), 100, 10, (-20, 4e5), (-1.2e4, 4e3), (0, 100, 1e3, 1e4, 1e5), (-1e4, -1e3, -100, 0, 100, 1e3))):
        first = ax is axes[0]
        ax.set_xscale('symlog', linthresh=units, linscale=.7)
        ax.set_yscale('symlog', linthresh=size, linscale=.5)
        ax.axhline(0, color=GREY, lw=.7)
        t = np.concatenate([[0], np.geomspace(1, xlim[1], 300)])
        line, = ax.plot(t, t / 8, color=GREY, lw=.9, ls=(0, (4, 2)))
        ax.text(.03, .97, 'W/T/L', transform=ax.transAxes, ha='left', va='center')
        for k, (m, (shape, color)) in enumerate(STYLE.items()):
            data = points(results, ports, archives)[m]
            assert len(data) == 16
            h, = ax.plot([x for _, x, _ in data], [y for _, _, y in data], ls='', marker=shape, ms=4.4, mfc='none', mec=color, mew=.9, clip_on=False, zorder=3)
            # Exact counts of runs with a smaller, an equal, and a larger archive, because some points coincide.
            count = [sum(y > 0 for _, _, y in data), sum(y == 0 for _, _, y in data), sum(y < 0 for _, _, y in data)]
            ax.text(.03, .97 - 10.6 * (k + 1) / (HEIGHT - 47), f'{NAMES[m]} ' + '/'.join(map(str, count)), color=color, transform=ax.transAxes, ha='left', va='center')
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
    handles.append((line, 'eight units per byte'))
    fig.legend([h for h, _ in handles], [n for _, n in handles], loc='upper center', bbox_to_anchor=(.55, 1 + 3 / HEIGHT), ncol=4)
    mark(fig, axes[0], '(a) Loghub, 16 files', 26.5)
    mark(fig, axes[1], '(b) LO2v2, 16 runs', 26.5)
    save(fig, folder, 'gain')
