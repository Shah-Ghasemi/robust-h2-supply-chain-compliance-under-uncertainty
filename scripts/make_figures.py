"""Figures 2, 3 and 4 of the paper, generated from the result files (nothing is hard-coded).

Fig. 2: decomposition of the design cost (nominal-scenario cost, EUR/kg H2) into the nominal design,
        the price of reliability and the price of compliance (regime B). Values = Table 2
        (results/m2/*.json, nominal costs from the M1 runs; Andalusia ElecH compliance-robust from the Gurobi run).
Fig. 3: empirical distribution (ECDF) of life-cycle emission intensity over the 600 test scenarios, regime B,
        for the nominal, demand-robust and compliance-robust designs (results/oos/<Region>_<Tech>_<design>_v2wide.csv).
        Failed evaluations (NaN), if any, are counted as violations, as in oos.py. Revision 1: all failed evaluations were re-solved, so none remain.

Fig. 4: causes of uncoverable scenarios (results/decomp/*.csv, column `cause`).

Usage:  python scripts/make_figures.py [results_dir] [out_dir]      (defaults: results, figures)
"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RES = sys.argv[1] if len(sys.argv) > 1 else 'results'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'figures'
os.makedirs(OUT, exist_ok=True)
import json
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.spines.top': False,
                     'axes.spines.right': False, 'savefig.dpi': 300})

C_NOM, C_REL, C_COMP = '#9e9e9e', '#2b6cb0', '#d97706'          # grey, blue, orange
DESIGN_COL = {'nominal': '#9e9e9e', 'demand': '#2b6cb0', 'comply': '#d97706'}
DESIGN_LAB = {'nominal': 'Nominal', 'demand': 'Demand-robust', 'comply': 'Compliance-robust'}
# Revision 1 (Reviewer 1): every series is also told apart without colour (line style, marker, hatch)
DESIGN_LS = {'nominal': (0, (1.2, 1.4)), 'demand': (0, (5, 2)), 'comply': '-'}
DESIGN_MK = {'nominal': 'o', 'demand': 's', 'comply': '^'}
DESIGN_GLYPH = {'nominal': '\u25cb', 'demand': '\u25a1', 'comply': '\u25b3'}
HATCH = {'rel': '////', 'comp': '....'}

# ------------------------------------------------------------------ Fig. 2
def _m2(region, tech, design):
    return json.load(open(os.path.join(RES, 'm2', f'{region}_{tech}_{design}_v2wide.json')))


def _cases():
    out = []
    for reg, tech, lab in (('Ireland', 'ElecH', 'Ireland\nelectrolysis only'), ('Ireland', 'AllTech', 'Ireland\nall technologies'),
                           ('Andalusia', 'ElecH', 'Andalusia\nelectrolysis only'), ('Andalusia', 'AllTech', 'Andalusia\nall technologies')):
        d, c = _m2(reg, tech, 'demand'), _m2(reg, tech, 'comply')
        out.append((lab, d['log'][0]['cost_nominal_per_kg'], d['cost_nominal_per_kg'], c['cost_nominal_per_kg']))
    return out


CASES = _cases()


def fig2():
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    y = np.arange(len(CASES))[::-1]
    for yi, (lab, nom, dem, com) in zip(y, CASES):
        rel, cmp_ = dem - nom, com - dem
        ax.barh(yi, nom, color=C_NOM, height=0.55)
        ax.barh(yi, rel, left=nom, color=C_REL, height=0.55, hatch=HATCH['rel'], edgecolor='white', lw=0)
        ax.barh(yi, cmp_, left=dem, color=C_COMP, height=0.55, hatch=HATCH['comp'], edgecolor='white', lw=0)
        txt = f'reliability +{100 * rel / nom:.1f} %, compliance +{100 * cmp_ / dem:.1f} %'
        ax.text(com + 0.08, yi, txt, va='center', fontsize=8)
    ax.set_yticks(y, [c[0] for c in CASES])
    ax.set_xlabel('Design cost, nominal scenario (EUR/kg H$_2$)')
    ax.set_xlim(0, 13.5); ax.set_xticks(range(0, 11, 2)); ax.spines['bottom'].set_bounds(0, 10)
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=c, hatch=h, edgecolor='white', lw=0) for c, h in ((C_NOM, ''), (C_REL, HATCH['rel']), (C_COMP, HATCH['comp']))]
    ax.tick_params(axis='y', length=0)
    fig.legend(handles, ['Nominal design', 'Price of reliability', 'Price of compliance (regime B)'],
               loc='lower center', bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(OUT, f'fig2_cost_decomposition.{ext}'), bbox_inches='tight')
    return fig


# ------------------------------------------------------------------ Fig. 3
PANELS = [('Ireland', 'ElecH', 'Ireland, electrolysis only'), ('Ireland', 'AllTech', 'Ireland, all technologies'),
          ('Andalusia', 'ElecH', 'Western Andalusia, electrolysis only'), ('Andalusia', 'AllTech', 'Western Andalusia, all technologies')]


def load(region, tech, design):
    f = os.path.join(RES, 'oos', f'{region}_{tech}_{design}_v2wide.csv')
    if not os.path.exists(f):
        print('missing', f); return None
    return pd.read_csv(f).e_per_kg.to_numpy()


def fig3():
    fig, axs = plt.subplots(2, 2, figsize=(7.0, 5.4), sharex=True, sharey=True)
    for ax, letter, (reg, tech, title) in zip(axs.ravel(), 'abcd', PANELS):
        lines = []
        for d in ('nominal', 'demand', 'comply'):
            e = load(reg, tech, d)
            if e is None: continue
            n = len(e); ok = np.sort(e[~np.isnan(e)])
            yv = np.arange(1, len(ok) + 1) / n                # NaN (none after revision 1) = violation: curve ends below 1
            ax.step(np.r_[0, ok], np.r_[0, yv], where='post', color=DESIGN_COL[d], lw=1.4, ls=DESIGN_LS[d])
            lv = np.array([0.1, 0.3, 0.5, 0.7, 0.9])             # markers where each curve crosses these shares
            k = np.searchsorted(yv, lv); keep = k < len(ok)
            mx, my = ok[k[keep]], yv[k[keep]]
            ax.plot(mx, my, ls='none', marker=DESIGN_MK[d], ms=4, mfc='white', mec=DESIGN_COL[d], mew=1.1, zorder=3)
            share = (np.nan_to_num(e, nan=99) > 3.0 + 1e-6).mean() * 100
            lines.append(f'{DESIGN_GLYPH[d]} {share:.1f} %')
        ax.text(0.98, 0.04, 'Above 3.0:\n' + '\n'.join(lines), transform=ax.transAxes, ha='right', va='bottom', fontsize=8,
                linespacing=1.3)
        for thr, ls in ((3.0, '-'), (3.38, ':')):
            ax.axvline(thr, color='#555555', ls=ls, lw=0.8, zorder=0)
        ax.text(3.0, 1.01, '3.0', ha='center', va='bottom', fontsize=7.5, transform=ax.get_xaxis_transform())
        ax.text(3.38, 1.01, '  3.38', ha='left', va='bottom', fontsize=7.5, transform=ax.get_xaxis_transform())
        ax.set_title(f'({letter}) {title}', fontsize=9, loc='left', pad=12)
        ax.set_xlim(0, 8); ax.set_ylim(0, 1.0)
    for ax in axs[1]: ax.set_xlabel('Emission intensity (kg CO$_2$e/kg H$_2$)')
    for ax in axs[:, 0]: ax.set_ylabel('Share of test scenarios')
    h = [plt.Line2D([], [], color=DESIGN_COL[d], ls=DESIGN_LS[d], lw=1.4, marker=DESIGN_MK[d], ms=4, mfc='white', mec=DESIGN_COL[d])
         for d in ('nominal', 'demand', 'comply')]
    l = [f'{DESIGN_LAB[d]} ({DESIGN_GLYPH[d]})' for d in ('nominal', 'demand', 'comply')]
    h += [plt.Line2D([], [], color='#555555', ls='-', lw=0.8), plt.Line2D([], [], color='#555555', ls=':', lw=0.8)]
    l += ['3.0 (EU Taxonomy)', '3.38 (RED, 70 % saving)']
    fig.legend(h, l, loc='lower center', ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(OUT, f'fig3_emission_ecdf.{ext}'), bbox_inches='tight')
    return fig


# Fig. 4: causes of uncoverable scenarios, western Andalusia, regime B
STO = 'cyclicTrue_enforce_eq19False_storage_capex_per_kg30.0'


def _counts(tech, split, suffix=''):
    d = pd.read_csv(os.path.join(RES, 'decomp', f'Andalusia_{tech}_v2wide_{split}{suffix}.csv'))
    c = d.cause.value_counts()
    return (int(c.get('coverable', 0)), int(c.get('demand', 0)), int(c.get('emission', 0)))


FIG4 = {
    'a': ('(a) Electrolysis only', [('Training',) + _counts('ElecH', 'train'), ('Test',) + _counts('ElecH', 'test'),
                                     ('Training, storage',) + _counts('ElecH', 'train', '_' + STO),
                                     ('Test, storage',) + _counts('ElecH', 'test', '_' + STO)]),
    'b': ('(b) All technologies', [('Training',) + _counts('AllTech', 'train'), ('Test',) + _counts('AllTech', 'test')]),
}
CAUSE_COL = {'Coverable': '#d4d4d4', 'Weather-driven': '#2b6cb0', 'Emission-driven': '#c2410c'}
CAUSE_HATCH = {'Coverable': '', 'Weather-driven': '////', 'Emission-driven': '....'}


def fig4():
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.8), gridspec_kw={'width_ratios': [4, 2]}, sharey=True)
    for ax, key in zip(axs, ('a', 'b')):
        title, rows = FIG4[key]
        x = np.arange(len(rows))
        bottom = np.zeros(len(rows))
        for j, cause in enumerate(CAUSE_COL):
            v = np.array([r[1 + j] / sum(r[1:]) * 100 for r in rows])
            ax.bar(x, v, bottom=bottom, color=CAUSE_COL[cause], width=0.65, label=cause, hatch=CAUSE_HATCH[cause], edgecolor='white', lw=0.5)
            for xi, (vi, bi) in enumerate(zip(v, bottom)):
                if vi >= 6: ax.text(xi, bi + vi / 2, f'{vi:.0f}', ha='center', va='center', fontsize=7.5, color='black',
                                    bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.9))
            bottom += v
        ax.set_xticks(x); ax.set_xticklabels([r[0].replace(', ', ',\n') for r in rows], fontsize=8)
        ax.set_title(title, fontsize=9, loc='left'); ax.set_ylim(0, 100)
        ax.spines[['top', 'right']].set_visible(False)
    axs[0].set_ylabel('Share of scenarios (%)')
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(OUT, f'fig4_uncoverable.{ext}'), bbox_inches='tight')
    return fig


if __name__ == '__main__':
    for f in (fig2, fig3, fig4): plt.close(f())
    print('done')
