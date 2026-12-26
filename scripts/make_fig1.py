"""Figure 1: research design (schematic). No data needed.

Usage:  python scripts/make_fig1.py [out_dir]      (default: figures)
Output: fig1_research_design.png/.pdf/.svg (SVG keeps text as editable text, e.g. for Inkscape, draw.io or PowerPoint).
"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

OUT = sys.argv[1] if len(sys.argv) > 1 else 'figures'
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 7, 'svg.fonttype': 'none', 'savefig.dpi': 300})

INK, MUTED, LINE, PANEL = '#222222', '#5f6368', '#9aa0a6', '#f4f5f7'
C_NOM, C_REL, C_COMP = '#9e9e9e', '#2b6cb0', '#d97706'          # same as Figs 2-4
C_TRAIN, C_TEST = '#4a5568', '#c9ced6'

fig = plt.figure(figsize=(7.2, 3.3))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis('off')


def box(x, y, w, h, fc='white', ec=LINE, lw=0.6, r=0.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=lw))


def txt(x, y, s, size=7, color=INK, weight='normal', ha='center', va='center', **k):
    ax.text(x, y, s, fontsize=size, color=color, weight=weight, ha=ha, va=va, **k)


def arrow(x0, y0, x1, y1, color=MUTED, lw=0.8, style='-|>', ms=6, **k):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=ms, color=color, lw=lw, **k))


# ---- panels
PX = [(1, 24.5), (26.5, 22.5), (50, 24.5), (75.5, 23.5)]          # (x, width)
TITLES = ['(a) Supply-chain model', '(b) Scenarios', '(c) Designs', '(d) Evaluation']
for (x, w), t in zip(PX, TITLES):
    box(x, 1, w, 44, fc=PANEL, ec='none', r=1.2)
    txt(x + 1.2, 42.3, t, size=8, weight='bold', ha='left')
for (x0, w0), (x1, _) in zip(PX[:-1], PX[1:]):
    arrow(x0 + w0 + 0.1, 23, x1 - 0.1, 23, color=INK, lw=1.0, ms=8)

# ---- (a) superstructure
x, w = PX[0]
cols = [('Resources', ['Biomass', 'Water', 'Sun, wind']),
        ('Conversion', ['Pellets', 'Biogas', 'Power']),
        ('Hydrogen', ['Electrolysis', 'Gasification', 'Reforming'])]
cw, gap = 7.0, 0.7
for i, (head, items) in enumerate(cols):
    cx = x + 1.2 + i * (cw + gap)
    txt(cx + cw / 2, 38.6, head, size=6.5, color=MUTED)
    for j, it in enumerate(items):
        yy = 33.2 - j * 4.4
        box(cx, yy, cw, 3.4)
        txt(cx + cw / 2, yy + 1.7, it, size=5.4)
    if i < 2:
        arrow(cx + cw + 0.02, 30.5, cx + cw + gap - 0.02, 30.5, ms=3.5, lw=0.6)
box(x + 5, 18.0, w - 10, 3.6, fc='white', ec=INK, lw=0.7)
txt(x + w / 2, 19.8, 'Monthly H$_2$ demand', size=6.3)
arrow(x + w / 2, 24.2, x + w / 2, 21.7, ms=4, lw=0.6)
txt(x + w / 2, 16.0, 'Moreno et al. (2026)', size=6, color=MUTED, style='italic')
txt(x + 1.2, 13.3, 'Changes for evaluation', size=6.5, weight='bold', ha='left')
for j, s in enumerate(['first-stage capacities', 'capital cost per installed capacity',
                       'data corrections', r'compliance: ENV $\leq$ 3$\cdot$D']):
    txt(x + 1.6, 10.6 - j * 2.5, '• ' + s, size=6, ha='left')

# ---- (b) scenarios
x, w = PX[1]
txt(x + 1.2, 38.6, 'Weather years 2005–2023', size=6.2, color=MUTED, ha='left')
years = list(range(2005, 2024))
yw = (w - 2.4) / len(years)
for k, yr in enumerate(years):
    fc = C_TRAIN if yr <= 2017 else C_TEST
    ax.add_patch(Rectangle((x + 1.2 + k * yw, 34.0), yw * 0.86, 3.0, fc=fc, ec='none'))
txt(x + 1.2, 32.4, '2005', size=5.5, color=MUTED, ha='left')
txt(x + 1.2 + 13 * yw - 0.4, 32.4, '2017', size=5.5, color=MUTED, ha='right')
txt(x + w - 1.2, 32.4, '2023', size=5.5, color=MUTED, ha='right')
txt(x + w / 2, 29.3, '×', size=11)
txt(x + 1.2, 26.4, 'Life-cycle emission factors', size=6.2, color=MUTED, ha='left')
# a small right-skewed density sketch
import numpy as np
xs = np.linspace(0, 1, 60); ys = np.where(xs < 0.25, xs / 0.25, (1 - xs) / 0.75) * 4.2
ax.fill_between(x + 2 + xs * 8, 19.2, 19.2 + ys, color=C_TEST, lw=0)
ax.plot(x + 2 + xs * 8, 19.2 + ys, color=C_TRAIN, lw=0.7)
txt(x + 11.2, 23.0, 'split log-triangular,', size=5.6, ha='left')
txt(x + 11.2, 21.2, 'Latin hypercube', size=5.6, ha='left')
txt(x + 11.2, 19.4, 'regimes A and B', size=5.6, ha='left')
for j, (fc, ec, lab, sub) in enumerate([(C_TRAIN, C_TRAIN, 'Training: 650', '13 years × 50 draws'),
                                        (C_TEST, C_TEST, 'Test: 600', '6 years × 100 draws')]):
    yy = 11.0 - j * 7.6
    box(x + 1.2, yy, w - 2.4, 6.0, fc='white', ec=ec, lw=1.0)
    ax.add_patch(Rectangle((x + 1.2, yy), 1.1, 6.0, fc=fc, ec='none'))
    txt(x + 3.4, yy + 3.9, lab, size=6.8, weight='bold', ha='left')
    txt(x + 3.4, yy + 1.7, sub, size=6, color=MUTED, ha='left')

# ---- (c) designs
x, w = PX[2]
rows = [(C_NOM, 'Nominal', 'average year, most likely factors'),
        (C_REL, 'Demand-robust', 'demand in every training scenario'),
        (C_COMP, 'Compliance-robust', '+ emission limit in every scenario')]
for j, (c, name, sub) in enumerate(rows):
    yy = 33.5 - j * 6.6
    box(x + 1.2, yy, w - 2.4, 5.4, fc='white', ec=c, lw=1.2)
    txt(x + 2.2, yy + 3.6, name, size=6.8, weight='bold', ha='left', color=INK)
    txt(x + 2.2, yy + 1.5, sub, size=5.6, color=MUTED, ha='left')
# cutting-plane loop
txt(x + 1.2, 17.6, 'Scenario cutting plane', size=6.5, weight='bold', ha='left')
steps = ['solve for active scenarios', 'evaluate 650 training scenarios',
         'add ≤ 6 most violated', 'skip uncoverable scenarios']
for j, s in enumerate(steps):
    yy = 14.4 - j * 3.0
    txt(x + 2.0, yy, f'{j + 1}', size=5.8, weight='bold', color='white',
        bbox=dict(boxstyle='circle,pad=0.18', fc=MUTED, ec='none'))
    txt(x + 3.6, yy, s, size=5.8, ha='left')
txt(x + 2.0, 2.6, '\u21bb repeat until none is violated', size=5.6, color=MUTED, ha='left', style='italic')

# ---- (d) evaluation
x, w = PX[3]
box(x + 1.2, 33.0, w - 2.4, 6.2, fc='white', ec=C_TEST, lw=1.0)
txt(x + w / 2, 37.0, '600 test scenarios', size=6.5, weight='bold')
txt(x + w / 2, 34.8, 'shortfall; share above 3.0 / 3.38', size=5.8, color=MUTED)
# small cost decomposition bar
by, bh = 22.5, 4.0
x0 = x + 1.6; s = (w - 3.2) / 8.0
for lo, hi, c in ((0, 5.0, C_NOM), (5.0, 5.9, C_REL), (5.9, 8.0, C_COMP)):
    ax.add_patch(Rectangle((x0 + lo * s, by), (hi - lo) * s, bh, fc=c, ec='white', lw=0.5))
txt(x + 1.2, 29.6, 'Price of robustness', size=6.5, weight='bold', ha='left')
txt(x0 + 5.45 * s, by - 1.6, 'reliability', size=5.6, color=C_REL)
txt(x0 + 6.95 * s, by + bh + 1.4, 'compliance', size=5.6, color=C_COMP)
txt(x0 + 2.5 * s, by + bh / 2, 'nominal', size=5.6, color='white')
txt(x + 1.2, 15.6, 'Uncoverable scenarios', size=6.5, weight='bold', ha='left')
for j, (c, lab, sub) in enumerate([(C_REL, 'weather-driven', 'no design meets demand'),
                                   (C_COMP, 'emission-driven', 'no design stays below 3')]):
    yy = 9.8 - j * 6.0
    box(x + 1.2, yy, w - 2.4, 4.8, fc='white', ec=c, lw=1.0)
    txt(x + 2.2, yy + 3.1, lab, size=6.2, weight='bold', ha='left')
    txt(x + 2.2, yy + 1.3, sub, size=5.6, color=MUTED, ha='left')

for ext in ('png', 'pdf', 'svg'):
    fig.savefig(os.path.join(OUT, f'fig1_research_design.{ext}'))
print('done')
