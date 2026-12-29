"""Shared drawing rules. Print size equals drawing size, so a point here is a point on paper."""
import os
os.environ.setdefault('SOURCE_DATE_EPOCH', '1798675200')
import csv
import json
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Circle, Polygon

FAMILY = 'Times New Roman'
SIZE = 9.4                      # between the 9 pt captions and the 10 pt body
WIDTH = 395.8225 / 72.27 * 72   # text width in big points
INK, GREY, PALE = '#1b1b1b', '#6d6d6d', '#ececec'
BLUE, ORANGE, GREEN, VIOLET = '#1f5a93', '#c2560c', '#1d7a5f', '#6b4c9a'
SKY, PEACH, MINT = '#dbe8f4', '#fbe3d0', '#d9eee6'
SVG = False                     # set by make_figures.py --svg
NAMES = {'bind': 'PrexLog', 'private': 'Private', 'rigid': 'Rigid', 'onesided': 'Unrestricted', 'icm': 'ICM'}


def setup(font_dir=None):
    if font_dir:
        for path in sorted(Path(font_dir).rglob('*')):
            if path.suffix.lower() in ('.ttf', '.otf', '.ttc'):
                font_manager.fontManager.addfont(str(path))
    found = font_manager.findfont(font_manager.FontProperties(family=FAMILY, style='normal', weight='normal'), fallback_to_default=False)
    if font_manager.FontProperties(fname=found).get_name() != FAMILY:
        raise SystemExit('Times New Roman is missing. Name a directory that holds it with --font-dir')
    mpl.rcParams.update({
        'font.family': FAMILY, 'font.size': SIZE, 'axes.labelsize': SIZE, 'xtick.labelsize': SIZE, 'ytick.labelsize': SIZE,
        'legend.fontsize': SIZE, 'mathtext.fontset': 'custom', 'mathtext.default': 'regular', 'mathtext.rm': FAMILY, 'mathtext.it': FAMILY,
        'mathtext.bf': FAMILY, 'pdf.fonttype': 42, 'svg.fonttype': 'none', 'svg.hashsalt': 'prexlog', 'text.color': INK,
        'axes.edgecolor': INK, 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'axes.linewidth': .6,
        'xtick.major.width': .6, 'ytick.major.width': .6, 'xtick.major.size': 2.6, 'ytick.major.size': 2.6, 'xtick.minor.size': 0, 'ytick.minor.size': 0,
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': False, 'legend.frameon': False, 'legend.handlelength': 1.2,
        'legend.handletextpad': .4, 'legend.columnspacing': 1.4, 'legend.borderaxespad': 0, 'axes.unicode_minus': True})


def read(results, name):
    with open(Path(results) / (name + '.csv'), newline='') as f:
        return list(csv.DictReader(f))


def example(results):
    return json.loads((Path(results) / 'worked_example.json').read_text())


def canvas(height):
    """A page strip whose data units are big points."""
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, WIDTH), ylim=(0, height))
    ax.set_axis_off()
    return fig, ax


def panels(height, boxes):
    """Axes from (left, bottom, width, height) boxes in big points."""
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    return fig, [fig.add_axes([x / WIDTH, y / height, w / WIDTH, h / height]) for x, y, w, h in boxes]


def text(ax, x, y, s, color=INK, ha='center', va='center', **k):
    return ax.text(x, y, s, color=color, ha=ha, va=va, **k)


def box(ax, x, y, w, h, edge=INK, fill='white', lw=.7, round_=2.5, **k):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={round_}', ec=edge, fc=fill, lw=lw, **k))


def arrow(ax, a, b, color=INK, bend=0, style='-', lw=1.0, head=7, shrink=0, z=3):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', connectionstyle=f'arc3,rad={bend}', shrinkA=shrink, shrinkB=shrink,
                                 mutation_scale=head, lw=lw, ls=style, color=color, zorder=z, joinstyle='miter', capstyle='butt'))


def mark(fig, ax, label, below):
    """Panel marker under the x label, `below` points under the axes."""
    p = ax.get_position()
    fig.text((p.x0 + p.x1) / 2, p.y0 - below / 72 / fig.get_figheight(), label, ha='center', va='top')


def save(fig, folder, name):
    folder = Path(folder)
    fig.canvas.draw()
    for t in fig.findobj(mpl.text.Text):
        if t.get_visible() and t.get_text().strip():
            q = t.get_window_extent()
            if min(q.x0, q.y0) < -.5 or q.x1 > fig.bbox.x1 + .5 or q.y1 > fig.bbox.y1 + .5:
                raise SystemExit(f'{name}: the text {t.get_text()!r} leaves the page')
    fig.savefig(folder / (name + '.pdf'), metadata={'Creator': None, 'Producer': None, 'CreationDate': None})
    if SVG:
        fig.savefig(folder / (name + '.svg'), metadata={'Date': None, 'Creator': None})
    plt.close(fig)
