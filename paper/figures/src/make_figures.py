"""Draw every figure of the paper from the recorded data.

Usage: make_figures.py RESULTS_DIR OUTPUT_DIR [--svg] [--font-dir DIR] [--compare DIR]
  --svg        also write editable SVG files with text as text
  --compare    tell whether each PDF equals the file of the same name in DIR
Needs Times New Roman, found by its family name or in the directory given by --font-dir.
"""
import argparse
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style

FIGURES = ('overview', 'cut', 'gain', 'entries', 'transfer')
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('results', type=Path), p.add_argument('output', type=Path)
p.add_argument('--svg', action='store_true'), p.add_argument('--font-dir', type=Path), p.add_argument('--compare', type=Path)
a = p.parse_args()
style.SVG = a.svg
style.setup(a.font_dir)
a.output.mkdir(parents=True, exist_ok=True)
for name in FIGURES:
    importlib.import_module('fig_' + name).draw(a.results, a.output)
    note = ''
    if a.compare:
        same = (a.output / (name + '.pdf')).read_bytes() == (a.compare / (name + '.pdf')).read_bytes()
        note = ', identical' if same else ', file bytes differ (another font or library version)'
    print(f'{name}.pdf{note}')
