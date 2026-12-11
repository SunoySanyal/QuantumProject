"""Charts and explanatory figures for the final presentation (reproduction of arXiv:2302.05493).

Every number is read from the repository, never typed in:
  data/instances/{fig3,table2,biqmac}/*.json        graphs, exact C_max / C_min
  data/results/table2/lp_cache/*.npz                 LP correlations b_uv
  data/results/table1/*.csv                          Table 1 deviations
  data/results/table2/table2.csv, fig5_curves.csv    Table 2 / Fig. 5
  data/results/table2/runs.jsonl                     shots, LP times, shrunk sizes
  data/results/fig6/fig6_curves.csv                  Fig. 6 (placeholder until it exists)
The QAOA landscape and the shrinking steps use the project's own package (src/qshrink).
Also writes assets/numbers.tex: \newcommand macros for every number quoted on the slides.
Style follows templateSlides/make_assets.py (Arial, RPI red #d6001c, gray #54585a).
"""
from pathlib import Path
import csv
import itertools
import json
import math
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'src'))
from qshrink.instances import load_instance  # noqa: E402
from qshrink import qaoa_analytic as qa  # noqa: E402
from qshrink.qaoa_params import estimate_parameters, paper_grid  # noqa: E402
from qshrink.shrinking import shrink  # noqa: E402

DATA = ROOT / 'data'
RES = DATA / 'results'
OUT = HERE / 'assets'
OUT.mkdir(exist_ok=True)
RED, GRAY, LIGHT, PALE = '#d6001c', '#54585a', '#a7a8aa', '#ef8a96'
plt.rcParams.update({'font.family': ['Arial', 'Liberation Sans', 'DejaVu Sans'], 'font.size': 12,
                     'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42})
HW = 'qaoa_ibm:ibm_rensselaer'


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches='tight')
    plt.close(fig)


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def inst(name):
    for p in [DATA / 'instances' / s / f'{name}.json' for s in ('table2', 'fig3', 'biqmac')] + \
            sorted((DATA / 'instances' / 'er100').glob(f'*/{name}.json')):
        if p.exists():
            return load_instance(p)
    raise FileNotFoundError(name)


def lp_b(name):
    # lp_cache/ is gitignored: on a fresh clone, recompute (same call and file format as
    # exp_table2.py's LPCache; the two 100-vertex instances take about a minute each).
    path = RES / 'table2' / 'lp_cache' / f'{name}.npz'
    if not path.exists():
        from qshrink.relaxation import solve_cycle_relaxation
        print(f'  LP cache missing for {name}: solving the cycle relaxation', flush=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, b=solve_cycle_relaxation(inst(name)).correlations())
    return np.load(path)['b']


def ratio(g, c):
    return (c - g.cmin) / (g.cmax - g.cmin)


def best_cut(g):
    """Brute-force maximum cut (small graphs only): (value, assignment)."""
    best = (-math.inf, None)
    for bits in itertools.product((0, 1), repeat=g.n - 1):
        x = np.array((0,) + bits)
        best = max(best, (g.cut_value(x), tuple(x)), key=lambda t: t[0])
    return best[0], np.array(best[1])


def draw_graph(ax, g, pos, side=None, merges=(), wlabels=True, node_r=.17, lw_scale=1.0):
    """Vertices coloured by cut side (red / white); +w solid, -w dashed; cut edges red."""
    for u, v, w in g.edges:
        (x0, y0), (x1, y1) = pos[u], pos[v]
        cut = side is not None and side[u] != side[v]
        ax.plot([x0, x1], [y0, y1], ls='-' if w > 0 else (0, (3, 2)),
                color=RED if cut else LIGHT, lw=(2.6 if cut else 1.6) * lw_scale, zorder=1)
        if wlabels:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, f'{w:+.0f}' if float(w).is_integer() else f'{w:+.1f}',
                    ha='center', va='center', fontsize=8.5, color=GRAY,
                    bbox=dict(fc='white', ec='none', pad=.6), zorder=2)
    for u, v, *_ in merges:
        (x0, y0), (x1, y1) = pos[u], pos[v]
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), connectionstyle='arc3,rad=.35',
                                     arrowstyle='-', lw=2.2, color='black', ls=(0, (1, 1.5)), zorder=3))
    for v, (x, y) in pos.items():
        fc = 'white' if side is None else (RED if side[v] else 'white')
        ax.add_patch(Circle((x, y), node_r, fc=fc, ec=GRAY if fc == 'white' else RED, lw=1.6, zorder=4))
        ax.text(x, y, str(v), ha='center', va='center', fontsize=9, zorder=5,
                color='white' if fc == RED else GRAY, weight='bold')
    ax.set_aspect('equal'); ax.axis('off')


def grid_pos(rows, cols, dx=1.0):
    return {r * cols + c: (c * dx, -r * dx) for r in range(rows) for c in range(cols)}


def circle_pos(n, rad=1.0):
    return {v: (rad * math.sin(2 * math.pi * v / n), rad * math.cos(2 * math.pi * v / n)) for v in range(n)}


# ------------------------------------------------------------------ numbers used on the slides
runs = [json.loads(line) for line in (RES / 'table2' / 'runs.jsonl').open(encoding='utf-8')][1:]
hw_runs = [r for r in runs if r.get('solver') == HW]
sim_qaoa = [r for r in runs if r.get('solver') in ('qaoa_exact', 'qaoa_ideal', 'qaoa_noisy:FakeSherbrooke')]
lp_time = {r['instance']: r['seconds'] for r in runs if r.get('solver') == 'lp_time'}
t1_hw = read_csv(RES / 'table1' / 'table1_ibm-ibm_rensselaer.csv')
t1_log = [json.loads(line) for line in (RES / 'table1' / 'ibm-ibm_rensselaer.jsonl').open(encoding='utf-8')][1:]
t1_hw_shots = sum(len(r['C']) * r['shots'] for r in t1_log)
t2 = read_csv(RES / 'table2' / 'table2.csv')
t2hw = {r['instance']: r for r in t2 if r['solver'] == HW}
big = ['t2g10_5555', 'ising2.5-100_5555']
small = ['2x3b', 'k6b', 'k6n', '3x3b', 'k10b', 'k10n', '4x4b']
order = small + big
cols = ['r0', 'r1', 'r_n/2', 'r_n-6', 'r_n-4', 'r_n-2']
cells = [(i, c) for i in order for c in cols if t2hw[i][c] != '–']
beat = sum(int(t2hw[i][c]) > int(t2hw[i]['paper_' + c]) for i, c in cells)
tie = sum(int(t2hw[i][c]) == int(t2hw[i]['paper_' + c]) for i, c in cells)
lp_tight = sum(abs(np.abs(lp_b(i)[np.triu_indices(inst(i).n, 1)]) - 1).max() < 1e-9 for i in order)
nums = {
    'NHwShots': f"{(sum(r['shots'] for r in hw_runs) + t1_hw_shots) / 1e6:.1f}",  # million
    'NHwCircuits': f"{len(hw_runs) + sum(len(r['C']) for r in t1_log):,}",
    'NSimRuns': f"{len(sim_qaoa):,}",
    'MaxQubits': str(max(r['shrunk_n'] for r in hw_runs)),
    'DeviceQubits': str(hw_runs[0]['meta']['num_qubits']),
    'BigN': str(inst(big[0]).n),
    'BigQubits': str(min(r['shrunk_n'] for r in hw_runs if r['instance'] in big and r['k'] == inst(r['instance']).n - 6)),
    'BigR': f"{min(int(t2hw[i]['r_n-6']) for i in big)}--{max(int(t2hw[i]['r_n-6']) for i in big)}",
    'RTop': f"{min(int(t2hw[i]['r_n-2']) for i in order)}",
    'NInst': str(len(order)),
    'LPTime': f"{min(lp_time[i] for i in big):.0f}--{max(lp_time[i] for i in big):.0f}",
    'BeatCells': str(beat), 'TieCells': str(tie), 'AllCells': str(len(cells)),
    'LPTight': str(lp_tight),
    'TOneHwMax': f"{max(float(r['ours']) for r in t1_hw if r['instance'] in 'abcdef'):.2f}",
}
(OUT / 'numbers.tex').write_text(
    '% generated by make_assets.py from data/ -- do not edit\n'
    + ''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k, v in nums.items()), encoding='utf-8')

# ------------------------------------------------------------------ slide 2: MaxCut / QUBO
g = inst('3x3b')
cmax, x = best_cut(g)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.2, 3.3), gridspec_kw={'width_ratios': [1, 1.25], 'wspace': .35})
draw_graph(a1, g, grid_pos(3, 3), side=x, node_r=.16)
a1.set_xlim(-.4, 2.4); a1.set_ylim(-2.75, .4)
a1.text(1, -2.6, f'best cut = {cmax:.0f}: red edges are cut\ndashed edges have weight −1', ha='center', va='top', fontsize=10, color=GRAY)
a1.set_title('(a) Weighted MaxCut: split vertices in two', fontsize=12, loc='left', color=GRAY)
names = ['2x3b', '3x3b', '4x4b', 't2g10_5555']
labels = ['2×3 grid', '3×3 grid', '4×4 grid', '100-vertex\n(Biq Mac)']
ns = [inst(i).n for i in names]
a2.barh(range(4), ns, .6, color=LIGHT)
for i, n in enumerate(ns):
    a2.text(n + 1.5, i, f'{n} qubits', va='center', fontsize=10.5, bbox=dict(fc='white', ec='none', pad=.5), zorder=5)
a2.axvline(int(nums['MaxQubits']), color=RED, lw=2, ls='--')
a2.text(int(nums['MaxQubits']) + 1.5, 3.55, f"≤ {nums['MaxQubits']} qubits after shrinking", color=RED, fontsize=10.5, va='center')
a2.set_yticks(range(4), labels, fontsize=10.5); a2.invert_yaxis()
a2.set_xlim(0, 125); a2.set_ylim(3.85, -.6); a2.set_xlabel('qubits for depth-1 QAOA (1 per vertex)')
a2.set_title('(b) One qubit per vertex', fontsize=12, loc='left', color=GRAY)
save(fig, 'maxcut.pdf')

# ------------------------------------------------------------------ slide 3: closed-form parameters; backup: the circuit
gc = inst('c')
gam = np.linspace(0, math.pi / 2, 161); bet = np.linspace(0, math.pi / 2, 161)
F = qa.expectation_grid(gc, gam, bet)
pg = paper_grid(); Fg = qa.expectation_grid(gc, pg, pg)
gi, bi = np.unravel_index(np.argmax(Fg), Fg.shape)
ge, be = estimate_parameters(gc)
fig, a2 = plt.subplots(figsize=(5.6, 3.7))
im = a2.imshow(F.T, origin='lower', extent=[0, math.pi / 2, 0, math.pi / 2], aspect='auto',
               cmap=matplotlib.colors.LinearSegmentedColormap.from_list('rpi', ['white', PALE, RED]))
G, B = np.meshgrid(pg, pg, indexing='ij')
a2.scatter(G.ravel(), B.ravel(), s=2, color=GRAY, alpha=.5, label=f'grid search: {pg.size**2} circuits')
a2.plot(pg[gi], pg[bi], 'x', color='black', ms=10, mew=2.2, label='best grid point')
a2.plot(ge, be, '*', color='white', mec='black', ms=16, mew=1.2, label='closed form (γ̄, β̄): 1 circuit')
a2.set_xlabel('γ'); a2.set_ylabel('β')
a2.legend(frameon=True, fontsize=9, loc='upper right', framealpha=.9)
cb = fig.colorbar(im, ax=a2, fraction=.05, pad=.03); cb.set_label('expected cut ⟨C⟩ (higher = better)', fontsize=9.5)
a2.set_title('Graph c (4 vertices): ⟨C⟩ over (γ, β)', fontsize=12, loc='left', color=GRAY)
save(fig, 'qaoa.pdf')
nums['GridPoints'] = str(pg.size ** 2)

# Backup: the exact circuit our code runs (qshrink.qaoa_circuit), drawn by Qiskit at the closed-form angles,
# plus what it becomes on an IBM device (transpiled for FakeSherbrooke, optimisation level 3, as in our runs).
from qiskit import QuantumCircuit  # noqa: E402
from qiskit.circuit import Parameter  # noqa: E402
from qshrink.qaoa_circuit import qaoa_circuit  # noqa: E402
from qshrink.backends import get_backend, transpile_for  # noqa: E402

qc, pg_, pb_ = qaoa_circuit(gc)
bound = qc.assign_parameters({pg_: ge, pb_: be})
style = {'displaycolor': {'h': ('#54585a', '#ffffff'), 'rzz': (RED, '#ffffff'), 'rx': (PALE, '#000000'),
                          'measure': ('#a7a8aa', '#000000'), 'cx': (RED, '#ffffff'), 'rz': (PALE, '#000000')},
         'fontsize': 13, 'subfontsize': 10, 'linecolor': GRAY, 'gatefacecolor': '#ffffff', 'backgroundcolor': '#ffffff'}
fig = bound.draw('mpl', style=style, fold=-1, plot_barriers=True)
fig.savefig(OUT / 'qaoa_circuit.pdf', bbox_inches='tight'); plt.close(fig)
th = Parameter('θ'); one = QuantumCircuit(2); one.rzz(th, 0, 1)
fig = one.decompose().draw('mpl', style=style)
fig.savefig(OUT / 'rzz_decomp.pdf', bbox_inches='tight'); plt.close(fig)
isa = transpile_for(get_backend('noisy:FakeSherbrooke', seed=1), qc, seed=1)
ops = isa.count_ops()
nums.update({'CircDepth': str(isa.depth()), 'CircTwoQ': str(ops.get('ecr', 0)), 'CircRz': str(ops.get('rz', 0)),
             'CircSx': str(ops.get('sx', 0) + ops.get('x', 0)), 'GammaC': f'{ge:.3f}'})

# ------------------------------------------------------------------ slide 4: pipeline on k6n
gk = inst('k6n'); bk = lp_b('k6n'); K = 3
sh = shrink(gk, bk, K)
_, xs = best_cut(sh.graph)
x_un = sh.unshrink(xs)
pos = circle_pos(gk.n)
fig, axs = plt.subplots(1, 5, figsize=(12.6, 3.0), gridspec_kw={'wspace': .32})
draw_graph(axs[0], gk, pos, wlabels=False, lw_scale=.8)
axs[0].set_title('① Weighted graph\n6 vertices', fontsize=11, color=GRAY)
m = axs[1].imshow(bk, cmap=matplotlib.colors.ListedColormap([RED, 'white', LIGHT]), vmin=-1.5, vmax=1.5)
axs[1].set_xticks(range(6)); axs[1].set_yticks(range(6)); axs[1].tick_params(labelsize=8, length=0)
for s in axs[1].spines.values():
    s.set_visible(False)
axs[1].set_title('② LP relaxation →\ncorrelations $b_{uv}$', fontsize=11, color=GRAY)
axs[1].text(2.5, 7.1, 'red: opposite sides (−1)\ngray: same side (+1)', ha='center', va='top', fontsize=8.5, color=GRAY)
draw_graph(axs[2], gk, pos, merges=sh.merges, wlabels=False, lw_scale=.6)
axs[2].set_title(f'③ Shrink: merge the {K}\nstrongest pairs', fontsize=11, color=GRAY)
spos = circle_pos(sh.graph.n, .8)
draw_graph(axs[3], sh.graph, spos, side=xs, wlabels=False, node_r=.2)
axs[3].set_title(f'④ QAOA on {sh.graph.n} qubits\n(instead of {gk.n})', fontsize=11, color=GRAY)
draw_graph(axs[4], gk, pos, side=x_un, wlabels=False, lw_scale=.8)
axs[4].set_title('⑤ Unshrink → cut of\nthe original graph', fontsize=11, color=GRAY)
for a in (axs[0], axs[2], axs[3], axs[4]):
    a.set_xlim(-1.35, 1.35); a.set_ylim(-1.35, 1.35)
fig.canvas.draw()
for i in range(4):
    r0, r1 = axs[i].get_position(), axs[i + 1].get_position()
    y = (r0.y0 + r0.y1) / 2
    fig.add_artist(FancyArrowPatch((r0.x1 + .004, y), (r1.x0 - .004, y), transform=fig.transFigure,
                                   arrowstyle='-|>', mutation_scale=16, color=RED, lw=2))
fig.text(.5, -.04, f'merged pairs (dotted): {", ".join(f"{u}–{v}" for u, v, _ in sh.merges)}   ·   '
         'classical: ①②③⑤   quantum: ④', ha='center', fontsize=10, color=GRAY)
save(fig, 'pipeline.pdf')

# ------------------------------------------------------------------ slide 10: why LP shrinking keeps the optimum
gw_ = inst('3x3b'); bw = lp_b('3x3b'); pos9 = grid_pos(3, 3)
copt, xopt = best_cut(gw_)
xlp = (np.sign(bw[0]) < 0).astype(int); xlp[0] = 0  # LP cut: b = +1 same side as vertex 0
kk = 4
lp_sh = shrink(gw_, bw, kk)
rng = np.random.default_rng(7)
rd_sh = shrink(gw_, np.zeros_like(bw), kk, rng=rng)


def exact_r(s):
    c, _ = best_cut(s.graph)
    return ratio(gw_, c + s.offset)


fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(11.6, 3.5), gridspec_kw={'width_ratios': [1, 1, 1.25], 'wspace': .3})
draw_graph(a1, gw_, pos9, side=xlp, merges=lp_sh.merges, wlabels=False)
a1.set_title(f'(a) LP pairs: {kk} merges\nbest cut still reachable: r = {exact_r(lp_sh):.2f}', fontsize=11, loc='left', color=GRAY)
draw_graph(a2, gw_, pos9, side=xlp, merges=rd_sh.merges, wlabels=False)
for ax_, s_ in ((a1, lp_sh), (a2, rd_sh)):
    for u, v, sg in s_.merges:  # merge forces same side (sg=+1) or opposite (sg=-1)
        ok = (xlp[u] == xlp[v]) == (sg == 1)
        (x0, y0), (x1, y1) = pos9[u], pos9[v]
        mx, my = (x0 + x1) / 2 - .35 * (y1 - y0) / 2, (y0 + y1) / 2 + .35 * (x1 - x0) / 2
        ax_.text(mx, my, '✓' if ok else '✗', ha='center', va='center', fontsize=13, weight='bold',
                 color=GRAY if ok else RED, bbox=dict(fc='white', ec='none', pad=.2), zorder=6)
a2.set_title(f'(b) Random pairs: {kk} merges\nbest reachable: r = {exact_r(rd_sh):.2f}', fontsize=11, loc='left', color=GRAY)
for a in (a1, a2):
    a.set_xlim(-.45, 2.45); a.set_ylim(-2.45, .45)
a1.text(1, -2.75, 'colours = LP solution = an optimal cut', ha='center', fontsize=9.5, color=GRAY)
a2.text(1, -2.75, 'a merge can force the wrong side', ha='center', fontsize=9.5, color=GRAY)
curves = read_csv(RES / 'table2' / 'fig5_curves.csv')


def curve(instance, corr, solver):
    pts = sorted((int(r['k']), float(r['mean_r']), float(r['std_r'])) for r in curves
                 if r['instance'] == instance and r['correlations'] == corr and r['solver'] == solver)
    return [np.array(v) for v in zip(*pts)]


for corr, col, lab in [('lp', RED, 'LP shrinking'), ('random', GRAY, 'random (20 orderings)')]:
    k, mu, sd = curve('3x3b', corr, 'ip')
    a3.plot(k, mu, marker='o', color=col, lw=2.2, label=lab)
    if sd.any():
        a3.fill_between(k, mu - sd, mu + sd, color=col, alpha=.15, lw=0)
a3.set_ylim(.4, 1.05); a3.set_xlabel('shrunk vertices k'); a3.set_ylabel('r with exact solver')
a3.legend(frameon=False, fontsize=10, loc='lower left')
a3.set_title('(c) 3×3 grid, exact solver after shrinking', fontsize=11, loc='left', color=GRAY)
save(fig, 'why.pdf')

# ------------------------------------------------------------------ slide 6: Table 1 deviations
t1 = {name: {r['instance']: r for r in read_csv(RES / 'table1' / f'table1_{name}.csv')}
      for name in ('analytic', 'noisy-FakeSherbrooke', 'ibm-ibm_rensselaer')}
insts = list('abcdef')
series = [('ours, ideal', [float(t1['analytic'][i]['ours']) for i in insts], LIGHT),
          ('ours, noisy sim.', [float(t1['noisy-FakeSherbrooke'][i]['ours']) for i in insts], PALE),
          ('ours, ibm_rensselaer', [float(t1['ibm-ibm_rensselaer'][i]['ours']) for i in insts], RED),
          ('paper, ibmq_ehningen', [float(t1['analytic'][i]['paper_hw']) for i in insts], GRAY)]
fig, ax = plt.subplots(figsize=(8.6, 3.5))
w = .2
for j, (lab, vals, col) in enumerate(series):
    xs_ = np.arange(6) + (j - 1.5) * w
    ax.bar(xs_, vals, w * .92, color=col, label=lab, ec='none' if col != 'white' else GRAY)
ax.axhline(.13, color='black', ls='--', lw=1); ax.text(5.55, .133, 'paper bound, hardware 13 %', ha='right', va='bottom', fontsize=9.5)
ax.axhline(0, color='black', lw=.8)
ax.set_xticks(range(6), [f'graph {i}' for i in insts]); ax.set_ylabel('deviation from grid optimum\n(lower = better)')
ax.set_ylim(-.01, .16)
ax.legend(frameon=False, ncol=4, fontsize=9.5, loc='upper left', bbox_to_anchor=(0, 1.13))
save(fig, 'table1.pdf')

# ------------------------------------------------------------------ slide 8: Fig. 5 on hardware
paper_k = lambda n: {'r0': 0, 'r1': 1, 'r_n/2': n // 2, 'r_n-6': n - 6, 'r_n-4': n - 4, 'r_n-2': n - 2}
fig, axs = plt.subplots(1, 4, figsize=(11.6, 3.1), sharey=True, gridspec_kw={'wspace': .12})
for ax, name, lab in zip(axs, ['2x3b', 'k6b', 'k6n', '3x3b'], ['2×3 grid', 'K6, ±1', 'K6, normal', '3×3 grid']):
    n = inst(name).n
    k, mu, sd = curve(name, 'random', HW)
    ax.plot(k, mu, color=GRAY, lw=1.8, marker='s', ms=4, label='random shrinking (mean ± std)')
    ax.fill_between(k, mu - sd, mu + sd, color=GRAY, alpha=.15, lw=0)
    k, mu, _ = curve(name, 'lp', 'coin')
    ax.plot(k, mu, color=LIGHT, ls='--', lw=1.5, label='coin flip after LP shrinking')
    k, mu, _ = curve(name, 'lp', HW)
    ax.plot(k, mu, color=RED, lw=2.6, marker='o', label='LP shrinking, ibm_rensselaer')
    pk = sorted({(kk_, int(t2hw[name]['paper_' + c]) / 100) for c, kk_ in paper_k(n).items() if 0 <= kk_ <= n - 2})
    ax.plot(*zip(*pk), 'o', mfc='white', mec='black', ms=6.5, mew=1.3, label='paper, ibmq_ehningen (own random weights)', zorder=5)
    ax.set_title(f'{lab} (n = {n})', fontsize=11.5, color=GRAY, loc='left')
    ax.set_xlabel('shrunk vertices k'); ax.set_xticks(range(0, n - 1))
axs[0].set_ylabel('approximation ratio r'); axs[0].set_ylim(.3, 1.04)
axs[0].legend(frameon=False, fontsize=9, ncol=4, loc='upper left', bbox_to_anchor=(0, 1.3))
save(fig, 'fig5_hw.pdf')

# ------------------------------------------------------------------ slide 9: every instance vs the paper
fig, ax = plt.subplots(figsize=(8.2, 3.9))
heads = ['k = 0', 'k = 1', 'k = n/2', 'k = n−6', 'k = n−4', 'k = n−2']
nice = {'2x3b': '2×3 grid', 'k6b': 'K6 ±1', 'k6n': 'K6 normal', '3x3b': '3×3 grid', 'k10b': 'K10 ±1',
        'k10n': 'K10 normal', '4x4b': '4×4 grid', 't2g10_5555': 't2g10 (100)', 'ising2.5-100_5555': 'ising (100)'}
for i, name in enumerate(order):
    for j, c in enumerate(cols):
        v = t2hw[name][c]
        if v == '–':
            ax.text(j, i, '–', ha='center', va='center', color=LIGHT); continue
        d = int(v) - int(t2hw[name]['paper_' + c])
        fc = RED if d > 0 else ('white' if d == 0 else '#e6e7e8')
        ax.add_patch(FancyBboxPatch((j - .44, i - .4), .88, .8, boxstyle='round,pad=0,rounding_size=.08', fc=fc,
                                    ec=GRAY if d == 0 else 'none', lw=.8))
        ax.text(j, i, f'{v}', ha='center', va='center', fontsize=11, weight='bold',
                color='white' if d > 0 else 'black')
        ax.text(j + .38, i + .3, f'{d:+d}' if d else '=', ha='right', va='bottom', fontsize=7,
                color='white' if d > 0 else GRAY)
ax.set_xlim(-.5, 5.5); ax.set_ylim(len(order) - .5, -.5)
ax.set_xticks(range(6), heads, fontsize=10); ax.xaxis.tick_top()
ax.set_yticks(range(len(order)), [nice[o] for o in order], fontsize=10)
for s in ax.spines.values():
    s.set_visible(False)
ax.tick_params(length=0)
ax.axhline(len(small) - .5, color=GRAY, lw=.8)
ax.text(5.5, len(order) - .1, f'r (%) on ibm_rensselaer; small number = ours − paper.   red: we beat the paper ({beat}), '
        f'outlined: equal ({tie}), gray: below ({len(cells) - beat - tie})\n'
        'Only the two 100-vertex Biq Mac graphs are the same instances as the paper; the small graphs are '
        'regenerated with our own random weights.', ha='right', va='top', fontsize=8.5, color=GRAY)
save(fig, 'table2.pdf')

# ------------------------------------------------------------------ backup: simulators vs hardware at k = 0
bk_rows = {(r['solver'], r['instance']): r for r in t2}
fig, ax = plt.subplots(figsize=(8.6, 3.4))
ser = [('qaoa_ideal', 'ideal simulator', LIGHT), ('qaoa_noisy:FakeSherbrooke', 'noisy (FakeSherbrooke)', PALE),
       (HW, 'ibm_rensselaer', RED), ('coin', 'coin flip', 'white')]
sm6 = small[:6]
for j, (sv, lab, col) in enumerate(ser):
    vals = [int(bk_rows[(sv, i)]['r0']) for i in sm6]
    ax.bar(np.arange(6) + (j - 1.5) * .2, vals, .18, color=col, ec=GRAY if col == 'white' else 'none', label=lab)
ax.plot(np.arange(6) + .5 * .2, [int(t2hw[i]['paper_r0']) for i in sm6], 'o', mfc='white', mec='black', ms=7,
        label='paper, ibmq_ehningen')
ax.set_xticks(range(6), [nice[i] for i in sm6]); ax.set_ylabel('r at k = 0 (%)'); ax.set_ylim(30, 90)
ax.legend(frameon=False, fontsize=9.5, ncol=5, loc='upper left', bbox_to_anchor=(0, 1.15))
save(fig, 'backends.pdf')

# ------------------------------------------------------------------ slide 11: Fig. 6, all densities on one plot
# Uses fig6_curves.csv once `exp_fig6.py report` has written it. Until then it plots what exists:
# GW from shrink.jsonl and any exact solves in solve.jsonl, as certified brackets
# cut / SDP bound <= r <= cut / best cut known (exp_fig6.py T7.6), because C_max is not known yet.
F6 = RES / 'fig6'
DENS = ['0.05', '0.1', '0.15', '0.2']
DCOL = dict(zip(DENS, [RED, GRAY, PALE, '#2f6db5']))  # p = 0.2 blue: not to be confused with p = 0.1 gray
METH = [('lp_resolve', '-', 'o', 'LP shrinking (re-solved)'), ('rqaoa', '--', '^', 'RQAOA, depth 1'),
        ('gw', ':', None, 'Goemans–Williamson')]
fig, ax = plt.subplots(figsize=(8.4, 3.9))
status = ''
pts = {}  # (density, method) -> list of (k, lo, hi)
if (F6 / 'fig6_curves.csv').exists():
    ngr = {}
    for r in read_csv(F6 / 'fig6_curves.csv'):
        lo = float(r['mean_r'] or r['r_lower']); hi = float(r['mean_r'] or r['r_upper'])
        pts.setdefault((r['density'], r['method']), []).append((int(r['k']), lo, hi))
        ngr[(r['density'], r['method'])] = int(r['graphs'])
    lp_n = '/'.join(str(ngr.get((d, 'lp_resolve'), 0)) for d in DENS)
    rq_n = '/'.join(str(ngr.get((d, 'rqaoa'), 0)) for d in DENS)
    status = (f'means over graphs per density p = 0.05/0.1/0.15/0.2: LP shrinking {lp_n}, '
              f'RQAOA and GW {rq_n}')
    nums['FigSixLPGraphs'] = lp_n
    nums['FigSixRQGraphs'] = rq_n
    for d in DENS:  # r at k = 90 per method, for the slide text ('--' if not exact)
        for m, tag in (('lp_resolve', 'LP'), ('rqaoa', 'RQ'), ('gw', 'GW')):
            v = [lo for kk, lo, hi in pts.get((d, m), []) if kk == 90 and np.isclose(lo, hi)]
            nums[f'FigSix{tag}{"ABCD"[DENS.index(d)]}'] = f'{v[0]:.3f}' if v else '--'
else:
    def jl(path):
        return [json.loads(line) for line in path.open(encoding='utf-8')][1:] if path.exists() else []
    # solve.jsonl: exp_fig6.py solve (Gurobi). solve_highs_cloud.jsonl: the same solves with HiGHS, plus
    # proven C_max rows (method 'cmax'), run outside exp_fig6.py; kept in a separate file so the two never mix.
    sh_rows = jl(F6 / 'shrink.jsonl')
    so_all = jl(F6 / 'solve.jsonl') + jl(F6 / 'solve_highs_cloud.jsonl')
    cmax_extra = {r['instance']: r['value'] for r in so_all if r['method'] == 'cmax' and r['optimal']}
    so_rows = [r for r in so_all if r['method'] != 'cmax']
    gwr = {r['instance']: r for r in sh_rows if r['method'] == 'gw'}
    best = {}
    for r in so_rows:
        if r.get('value') is not None:
            best[(r['instance'], r['method'], r['k'])] = max(best.get((r['instance'], r['method'], r['k']), -math.inf), r['value'])
    dens_of = lambda nm: nm.split('rand')[1].split('_')[0]
    acc = {}
    for nm in sorted({r['instance'] for r in sh_rows}):
        known = [v for (i, _, _), v in best.items() if i == nm] + ([gwr[nm]['best_cut']] if nm in gwr else [])
        cm = inst(nm).cmax if inst(nm).cmax is not None else cmax_extra.get(nm)
        lower, upper = (cm, cm) if cm is not None else (max(known) if known else None, gwr[nm]['sdp_bound'] if nm in gwr else None)
        if not (lower and upper):
            continue
        entries = [(m, k, v) for (i, m, k), v in best.items() if i == nm]
        if nm in gwr:
            entries += [('gw', k, gwr[nm]['mean_cut']) for k in (10, 90)]
        for m, k, v in entries:
            acc.setdefault((dens_of(nm), m, k), []).append((v / upper, v / lower))
    for (d, m, k), v in acc.items():
        v = np.array(v)
        pts.setdefault((d, m), []).append((k, v[:, 0].mean(), v[:, 1].mean()))
    shrunk_done = sorted({(dens_of(r['instance']), r['method']) for r in sh_rows if r['method'] != 'gw'})
    n_exact = sum(1 for nm in {r['instance'] for r in sh_rows} if inst(nm).cmax is not None or nm in cmax_extra)
    status = (f"preliminary: {len({r['instance'] for r in sh_rows})} of 80 graphs shrunk "
              f"({'; '.join(f'{nm_} p = {d}' for d, nm_ in ((d, {'lp_resolve': 'LP', 'rqaoa': 'RQAOA'}[m]) for d, m in shrunk_done))}), "
              f"{len(so_rows)} exact solves, C\\textsubscript{{max}} known for {n_exact} of them")
# Only exact r is drawn (C_max known). Where C_max is still unknown, r is only a range: not drawn, but
# counted in the status line, so the plot never shows a value that the data does not support.
n_range = 0
for (d, m), v in sorted(pts.items()):
    meth = next(x for x in METH if x[0] == m)
    k, lo, hi = map(np.array, zip(*sorted(v)))
    exact = np.isclose(lo, hi)
    if not exact.all():
        # C_max unknown: r is only a certified range. Drawn as a band, never as a line.
        n_range += int((~exact).sum())
        # Band filled lightly, both edges drawn in the method's own line style, so each band
        # can be told apart and no line is implied inside it.
        kk = np.array([0, 90]) if m == 'gw' else k
        l_, h_ = (np.full(2, lo.mean()), np.full(2, hi.mean())) if m == 'gw' else (lo, hi)
        ax.fill_between(kk, l_, h_, color=DCOL[d], alpha=.10, lw=0)
        for edge in (l_, h_):
            ax.plot(kk, edge, ls=meth[1], marker=None if m == 'gw' else meth[2], ms=3.5,
                    color=DCOL[d], lw=1.1, alpha=.85)
        continue
    if m == 'gw':
        ax.plot([0, 90], [lo.mean()] * 2, ls=':', color=DCOL[d], lw=2)
    else:
        ax.plot(k, lo, ls=meth[1], marker=meth[2], color=DCOL[d], lw=2)
for d in DENS:
    ax.plot([], [], color=DCOL[d], lw=6,
            label=f'p = {d}' + (' (range)' if any(
                pp == d and not np.isclose(lo_, hi_) for (pp, _), v in pts.items()
                for _, lo_, hi_ in v) else ''))
for m, ls, mk, lab in METH:
    ax.plot([], [], ls=ls, marker=mk, color=GRAY, lw=2, label=lab + ('' if any(mm == m for _, mm in pts) else ' (pending)'))
ax.set_xlim(0, 92); ax.set_ylim(.88, 1.005); ax.set_xticks(range(0, 91, 10))
ax.set_xlabel('shrunk vertices k (of 100)'); ax.set_ylabel('approximation ratio r')
ax.legend(frameon=False, fontsize=9, ncol=4, loc='lower left')
if n_range:
    status += f'; p = 0.2: C\\textsubscript{{max}} not proven, so each method is a certified range (band between its two blue lines)'
nums['FigSixNote'] = status
nums['FigSixStatus'] = 'final' if status.startswith('final') else 'preliminary'
save(fig, 'fig6.pdf')
(OUT / 'numbers.tex').write_text(
    '% generated by make_assets.py from data/ -- do not edit\n'
    + ''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k, v in nums.items()), encoding='utf-8')
print('assets written to', OUT)
for k_, v in nums.items():
    print(f'  {k_} = {v}')
