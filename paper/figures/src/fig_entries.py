"""Decoder table entries of Unrestricted and PrexLog by content, and their difference by file."""
from style import *

HEIGHT = 221
CLASSES = ('code zero', 'choice format', 'declared rule')


def split(row):
    """Entries with code zero in rule format, entries of channels in choice format, and entries with a code from one to six."""
    zero, choice = int(row['option_zero_entries']), int(row['choice_entries'])
    return zero, choice, int(row['entries']) - zero - choice


def draw(results, folder):
    rows = {(r['mode'], r['dataset']): r for r in read(results, 'decoder_options')}
    sources = sorted({k for _, k in rows})
    fig, (left, right) = panels(HEIGHT, [(58, 35, 118, HEIGHT - 50), (246, 35, 112, HEIGHT - 36)])
    for m, shift, look in (('onesided', .2, dict(color=SKY, hatch='////')), ('bind', -.2, dict(color=BLUE))):
        for c in range(3):
            v = sum(split(rows[m, s])[c] for s in sources) / 1e3
            y = 2 - c + shift
            left.barh(y, v, .34, ec=INK, lw=.6, label=NAMES[m] if not c else None, **look)
            left.text(v + 60, y - .02, f'{v:,.0f}', ha='left', va='center')
    left.set_yticks((2, 1, 0), CLASSES)
    left.tick_params(axis='y', length=0)
    left.set_ylim(-.5, 2.5)
    left.set_xlim(0, 3600)
    left.set_xticks((0, 1000, 2000, 3000), ['0', '1,000', '2,000', '3,000'])
    left.set_xlabel('Table entries (thousands)', labelpad=2)
    h, l = left.get_legend_handles_labels()
    fig.legend(h, l, loc='upper center', bbox_to_anchor=(108 / WIDTH, 1), ncol=2, columnspacing=1)
    gap = {s: int(rows['onesided', s]['entries']) - int(rows['bind', s]['entries']) for s in sources}
    names = sorted(sources, key=gap.get)
    right.set_xscale('symlog', linthresh=10, linscale=.9)
    right.axvline(0, color=GREY, lw=.7)
    for y, s in enumerate(names):
        v = gap[s]
        color, shape = (BLUE, 'o') if v >= 0 else (ORANGE, 'D')
        right.plot([0, v], [y, y], color=color, lw=1, solid_capstyle='butt')
        empty = int(rows['onesided', s]['entries']) == int(rows['bind', s]['entries']) == 0
        assert empty == (s == 'Apache')
        right.annotate(f'{v:,}'.replace('-', '−'), (max(v, 0), y), (6, -.3), textcoords='offset points', ha='left', va='center')
        right.plot(v, y, marker=shape, ms=4.2, mfc='white' if empty else color, mec=color, mew=.9, clip_on=False, zorder=3)
    right.set_yticks(range(16), names)
    right.tick_params(axis='y', length=0, pad=3)
    right.set_ylim(-.7, 15.6)
    right.set_xlim(-60, 1.2e6)
    right.set_xticks((-10, 0, 10, 1e3, 1e5), ['−10', '0', '10', '1k', '100k'])
    right.set_xlabel('Entries avoided against Unrestricted', labelpad=2)
    mark(fig, left, '(a) By content', 26.5)
    mark(fig, right, '(b) By file', 26.5)
    save(fig, folder, 'entries')
