"""Archive saving of every unit in three workloads over LogNexus and over private coding, each panel with its own range."""
from style import *

HEIGHT = 151


def draw(results, folder):
    def sizes(name, mode=None):
        return {r['dataset']: int(r['archive']) for r in read(results, name) if mode in (None, r.get('mode'))}
    work = [('Loghub', sizes('primary'), sizes('reference'), sizes('ablation_metrics', 'private'), 'o', BLUE),
            ('LO2v2', sizes('transfer_controls', 'bind'), sizes('external_observations', 'LN'), sizes('transfer_controls', 'private'), '^', ORANGE),
            ('TraceBench', sizes('trace_controls', 'bind'), sizes('trace_reference'), sizes('trace_controls', 'private'), 's', GREEN)]
    limits = {(0, 0): (-45, 35, (-40, -20, 0, 20)), (0, 1): (-9.7, -5.9, (-9, -8, -7, -6)), (0, 2): (38.4, 43.4, (39, 40, 41, 42, 43)),
              (1, 0): (-.8, 10.6, (0, 5, 10)), (1, 1): (-1.45, .75, (-1, -.5, 0, .5)), (1, 2): (15.8, 19.2, (16, 17, 18, 19))}
    height, side, gap, tall, floor = HEIGHT, 98, 33, (HEIGHT - 58.5) / 2, 35
    boxes = [(34 + c * (side + gap - 1), floor if r else floor + tall + 23, side, tall) for r in (0, 1) for c in range(3)]
    fig, axes = panels(height, boxes)
    for r, name in enumerate(('LogNexus', 'Private')):
        for c, (title, ours, *base, shape, color) in enumerate(work):
            ax, (lo, hi, ticks) = axes[3 * r + c], limits[r, c]
            saving = sorted(100 * (1 - ours[k] / base[r][k]) for k in ours)
            assert lo < saving[0] and saving[-1] < hi, (title, name, saving[0], saving[-1])
            total = 100 * (1 - sum(ours.values()) / sum(base[r][k] for k in ours))
            if lo < 0 < hi:
                ax.axvline(0, color=GREY, lw=.8, zorder=0)
            ax.axvline(total, color=INK, lw=1.6, zorder=1)
            ax.plot(saving, range(len(saving)), ls='', marker=shape, ms=3.8, mfc='white', mec=color, mew=.9, zorder=3, clip_on=False)
            ax.set_xlim(lo, hi)
            ax.set_ylim(-1.2, len(saving) + .2)
            ax.set_yticks([])
            ax.set_xticks(ticks, [f'{v:g}'.replace('-', '−') for v in ticks])
            ax.spines['left'].set_visible(False)
            if not c:
                ax.set_ylabel(name, labelpad=4)
            if r:
                p = ax.get_position()
                ax.set_xlabel('Saving (%)', labelpad=2)
                fig.text((p.x0 + p.x1) / 2, (floor - 26.5) / height, f'({"abc"[c]}) {title}', ha='center', va='top')
    save(fig, folder, 'transfer')
