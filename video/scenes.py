"""Manim scenes for the explainer video (3Blue1Brown style, Manim Community).

Render (from video/):  .venv\\Scripts\\python build.py        (see build.py)
Each scene plays its narration segments with ``self.say(key)``; ``self.done()`` waits until the
current segment has finished, so the picture never runs ahead of or behind the voice.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from manim import *  # noqa: F403

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "data" / "scene_data.json").read_text())
TIMING = json.loads((HERE / "audio" / "timing.json").read_text())
LOG = HERE / "build"
LOG.mkdir(exist_ok=True)

BG = "#14161c"
C0 = "#58C4DD"  # side 0 (blue)
C1 = "#F4C542"  # side 1 (yellow)
CUT = "#FC6255"  # cut edges / opposite
SAME = "#83C167"  # same side
DIM = "#8a8f98"
FONT = "Segoe UI"

config.background_color = BG


def T(s, size=30, color=WHITE, **kw):
    return Text(s, font=FONT, font_size=size, color=color, **kw)


# ---------------------------------------------------------------------------- base scene
class VScene(Scene):
    def setup(self):
        self._seg = None
        self._log = []

    def say(self, key):
        self.done()
        self.add_sound(str(HERE / "audio" / f"{key}.wav"))
        self._seg = (key, self.renderer.time, TIMING[key]["duration"])
        self._log.append({"key": key, "t": self.renderer.time})

    def done(self, pad=0.35):
        if self._seg:
            _, t0, d = self._seg
            rem = t0 + d + pad - self.renderer.time
            if rem > 0.02:
                self.wait(rem)
            self._seg = None

    def chapter(self, s):
        lab = T(s, 22, DIM).to_corner(UL, buff=0.35)
        self.add(lab)
        return lab

    def tear_down(self):
        self.done()
        (LOG / f"{type(self).__name__}.json").write_text(
            json.dumps({"segments": self._log, "end": self.renderer.time}))


# ---------------------------------------------------------------------------- graph helpers
G = DATA["graph"]
EDGES = [(int(u), int(v), float(w)) for u, v, w in G["edges"]]
N = G["n"]


def grid_pos(scale=1.0, center=ORIGIN):
    return {i: center + scale * np.array([(i % 3 - 1) * 2.2, 1.0 if i < 3 else -1.0, 0]) for i in range(N)}


def cut_value(x, edges=EDGES):
    return sum(w for u, v, w in edges if x[u] != x[v])


def bits(k, n=N):
    return [(k >> i) & 1 for i in range(n)]


def vertex(i, p, r=0.3, label=None):
    c = Circle(radius=r, color=WHITE, stroke_width=3).set_fill(BG, 1).move_to(p)
    lab = str(i) if label is None else label
    t = T(lab, int(60 * r) + 4).move_to(p) if lab.strip() else VectorizedPoint(p)
    return VGroup(c, t)


def color_vertex(vm, side):
    col = C0 if side == 0 else C1
    vm[0].set_fill(col, 1)
    vm[1].set_color(BLACK)


def edge(p, q, w, r=0.3, show_w=True, color=GREY_B):
    d = (q - p) / np.linalg.norm(q - p)
    a, b = p + d * r, q - d * r
    sw = 3 + 2.5 * (abs(w) - 1) if abs(w) > 1 else 3
    line = (Line(a, b, stroke_width=sw, color=color) if w >= 0
            else DashedLine(a, b, stroke_width=sw, color=color, dash_length=0.12))
    grp = VGroup(line)
    if show_w:
        lab = MathTex(f"{w:+g}".replace("+", "+"), font_size=28, color=color)
        nrm = np.array([-d[1], d[0], 0])
        lab.move_to((p + q) / 2 + 0.28 * nrm)
        grp.add(lab)
    return grp


class GraphMob(VGroup):
    def __init__(self, edges=EDGES, pos=None, r=0.3, show_w=True, labels=None):
        super().__init__()
        self.pos = pos or grid_pos()
        self.edges_ = edges
        self.r = r
        self.E = {(u, v): edge(self.pos[u], self.pos[v], w, r, show_w) for u, v, w in edges}
        self.V = {i: vertex(i, p, r, None if labels is None else labels[i]) for i, p in self.pos.items()}
        self.add(*self.E.values(), *self.V.values())

    def paint(self, x):
        for i, vm in self.V.items():
            color_vertex(vm, x[i])
        for (u, v), em in self.E.items():
            c = CUT if x[u] != x[v] else GREY_B
            em.set_color(c)
            em[0].set_stroke(width=(6 if x[u] != x[v] else 3))
        return self


# ---------------------------------------------------------------------------- 1 · Intro
class S1Intro(VScene):
    def construct(self):
        rng = np.random.default_rng(3)
        n = 100
        pts = np.c_[rng.uniform(-6, 6, n), rng.uniform(-3.2, 2.6, n), np.zeros(n)]
        dots = VGroup(*[Dot(p, radius=0.06, color=WHITE) for p in pts])
        lines = VGroup()
        for i in range(n):
            for j in range(i + 1, n):
                if rng.random() < 0.05:
                    lines.add(Line(pts[i], pts[j], stroke_width=0.8, stroke_opacity=0.35, color=GREY_B))
        side = rng.integers(0, 2, n)
        self.say("i1")
        self.play(LaggedStart(*[FadeIn(d, scale=0.5) for d in dots], lag_ratio=0.02, run_time=2.5))
        self.play(Create(lines, run_time=2.5, lag_ratio=0.01))
        self.play(*[d.animate.set_color(C0 if side[i] == 0 else C1) for i, d in enumerate(dots)], run_time=1.5)
        q = T("1 vertex = 1 qubit   →   100 qubits", 36).to_edge(DOWN, buff=0.4)
        q.add_background_rectangle(color=BG, opacity=0.85, buff=0.15)
        self.play(FadeIn(q, shift=UP * 0.3))
        self.done()

        self.say("i2")
        title = VGroup(
            T("Enhancing quantum algorithms for QUBO", 40),
            T("via integer programming", 40),
            T("Wagner, Nüßlein & Liers (2024)  ·  a reproduction", 24, DIM),
        ).arrange(DOWN, buff=0.15).to_edge(UP, buff=0.3)
        title.add_background_rectangle(color=BG, opacity=0.9, buff=0.15)
        self.play(FadeIn(title), FadeOut(q))
        self.wait(1.5)
        centers = [np.array([2.2 * np.cos(a), -0.6 + 1.6 * np.sin(a), 0]) for a in np.linspace(0, TAU, 7)[:-1]]
        cluster = [int(np.argmin([np.linalg.norm(p - c) for c in centers])) for p in pts]
        self.play(FadeOut(lines), run_time=1)
        self.play(*[d.animate.move_to(centers[cluster[i]]).set_color(WHITE) for i, d in enumerate(dots)],
                  run_time=3, rate_func=smooth)
        small = VGroup(*[vertex("", c, 0.38, "") for c in centers])
        kl = VGroup(*[Line(centers[i], centers[j], stroke_width=2, color=GREY_B).set_z_index(-1)
                      for i in range(6) for j in range(i + 1, 6)])
        for k, s in enumerate(small):
            color_vertex(s, k % 2)
        self.play(FadeOut(dots), FadeIn(small, scale=1.4), Create(kl))
        res = T("100 vertices  →  6 qubits  →  96–98 % of optimal  (IBM hardware)", 32).to_edge(DOWN, buff=0.45)
        self.play(Write(res, run_time=2))
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 2 · MaxCut
class S2MaxCut(VScene):
    def construct(self):
        self.chapter("1 · MaxCut")
        g = GraphMob(pos=grid_pos(1.0, UP * 0.4))
        self.say("m1")
        self.play(LaggedStart(*[GrowFromCenter(v) for v in g.V.values()], lag_ratio=0.15))
        self.play(LaggedStart(*[Create(e[0]) for e in g.E.values()], lag_ratio=0.15, run_time=2))
        self.play(LaggedStart(*[FadeIn(e[1]) for e in g.E.values()], lag_ratio=0.1))
        leg = VGroup(
            VGroup(Line(ORIGIN, RIGHT * 0.8, color=GREY_B), T("weight +1", 24)).arrange(RIGHT),
            VGroup(DashedLine(ORIGIN, RIGHT * 0.8, color=GREY_B, dash_length=0.12), T("weight −1", 24)).arrange(RIGHT),
        ).arrange(DOWN, aligned_edge=LEFT).to_corner(UR, buff=0.5)
        self.play(FadeIn(leg))
        self.done()

        self.say("m2")
        x = [0, 1, 0, 1, 0, 1]
        self.play(*[vm[0].animate.set_fill(C0 if x[i] == 0 else C1, 1) for i, vm in g.V.items()],
                  *[vm[1].animate.set_color(BLACK) for vm in g.V.values()], run_time=1.5)
        self.wait(1.5)
        cuts = [(u, v, w) for u, v, w in EDGES if x[u] != x[v]]
        self.play(*[g.E[(u, v)].animate.set_color(CUT) for u, v, _ in cuts],
                  *[g.E[(u, v)][0].animate.set_stroke(width=6) for u, v, _ in cuts], run_time=1.5)
        terms = " ".join(f"{w:+g}" for _, _, w in cuts)
        tally = MathTex(r"\text{cut value} = " + terms + f"= {cut_value(x):g}", font_size=40).to_edge(DOWN, buff=0.7)
        self.play(Write(tally))
        self.done()

        self.say("m3")
        counter = VGroup(T("coloring", 26, DIM), Integer(0, font_size=36), T("/ 64", 26, DIM)).arrange(RIGHT)
        best = VGroup(T("best so far:", 26, DIM), DecimalNumber(-99, num_decimal_places=0, font_size=36, include_sign=True))
        best.arrange(RIGHT)
        panel = VGroup(counter, best).arrange(DOWN, aligned_edge=LEFT).to_edge(DOWN, buff=0.45)
        self.play(FadeOut(tally), FadeIn(panel))
        bv = -99
        for k in range(0, 64, 2):  # vertex 0 fixed on blue would be (k even); show all
            xx = bits(k)
            g.paint(xx)
            cv = cut_value(xx)
            bv = max(bv, cv)
            counter[1].set_value(k + 1)
            best[1].set_value(bv)
            self.wait(0.1)
        for k in range(1, 64, 2):
            xx = bits(k)
            g.paint(xx)
            counter[1].set_value(k + 1)
            self.wait(0.05)
        counter[1].set_value(64)
        xo = DATA["xopt"]
        self.play(Transform(g, g.copy().paint(xo)), run_time=0.8)
        star = T(f"an optimum: vertex 3 alone  ·  cut = {cut_value(xo):g}", 30, C1).next_to(panel, UP, buff=0.25)
        self.play(FadeIn(star))
        self.wait(2)
        grow = MathTex(r"2^{6} = 64", r"\qquad 2^{100} \approx 1.3\times 10^{30}", font_size=44)
        np_ = T("NP-hard", 36, CUT)
        qubo = MathTex(r"\text{MaxCut} \;\Longleftrightarrow\; \text{QUBO:}\;\max_{x\in\{0,1\}^n} x^{\top} Q\, x",
                       font_size=40)
        right = VGroup(grow, np_, qubo).arrange(DOWN, buff=0.4)
        self.play(VGroup(g, star, panel).animate.scale(0.75).to_edge(LEFT, buff=0.3), FadeOut(leg))
        right.next_to(g, RIGHT, buff=0.5)
        self.play(Write(grow[0]))
        self.wait(0.6)
        self.play(Write(grow[1]))
        self.play(FadeIn(np_, scale=1.3))
        self.wait(2.5)
        self.play(Write(qubo, run_time=2))
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 3 · QAOA
CUTS = np.array([cut_value(bits(k)) for k in range(2**N)])
ORDER = np.argsort(CUTS, kind="stable")
GAMMA, BETA = DATA["gamma"], DATA["beta"]


def qaoa_state(gamma, beta, cuts=CUTS, n=N):
    psi = np.exp(-1j * gamma * cuts) / np.sqrt(2.0**n)
    c, s = np.cos(beta), -1j * np.sin(beta)
    psi = psi.reshape([2] * n)
    for q in range(n):
        ax = n - 1 - q
        a0, a1 = np.take(psi, 0, axis=ax), np.take(psi, 1, axis=ax)
        psi = np.stack([c * a0 + s * a1, s * a0 + c * a1], axis=ax)
    return psi.reshape(-1)


def value_color(c, lo, hi):
    return interpolate_color(ManimColor("#3b5b92"), ManimColor(C1), (c - lo) / (hi - lo))


class S3QAOA(VScene):
    def construct(self):
        self.chapter("2 · QAOA")
        g = GraphMob(pos=grid_pos(0.55, np.array([-4.6, 1.7, 0])), r=0.24, show_w=False)
        self.say("q1")
        self.play(FadeIn(g))
        qs = VGroup(*[MathTex(f"q_{i}", font_size=26, color=DIM).next_to(g.V[i], UP if i < 3 else DOWN, buff=0.08)
                      for i in range(N)])
        self.play(LaggedStart(*[Write(q) for q in qs], lag_ratio=0.15))
        xo = DATA["xopt"]
        bitstr = MathTex(r"\text{measure} \;\to\; x = (" + ",".join(map(str, xo)) + r")", font_size=36)
        bitstr.next_to(g, DOWN, buff=0.7).align_to(g, LEFT)
        self.play(Write(bitstr))
        self.play(Transform(g, g.copy().paint(xo)))
        goal = T("goal: a state whose measurements are good cuts", 30).to_edge(RIGHT, buff=0.6).shift(UP * 1.5)
        self.play(FadeIn(goal))
        self.done()

        # -- bars ----------------------------------------------------------------
        lo, hi = CUTS.min(), CUTS.max()
        x0, bw, gap, base = -2.2, 0.095, 0.017, -0.35
        pmax = max(DATA["probs"])
        hscale = 3.0 / pmax
        gt, btk = ValueTracker(0), ValueTracker(0)

        def probs_now():
            return np.abs(qaoa_state(gt.get_value(), btk.get_value())) ** 2

        def bars_fn():
            p = probs_now()
            grp = VGroup()
            for j, k in enumerate(ORDER):
                h = max(p[k] * hscale, 0.005)
                r = Rectangle(width=bw, height=h, stroke_width=0).set_fill(value_color(CUTS[k], lo, hi), 1)
                r.move_to([x0 + j * (bw + gap) + bw / 2, base + h / 2, 0])
                grp.add(r)
            return grp

        bars = always_redraw(bars_fn)
        axis = Line([x0 - 0.1, base, 0], [x0 + 64 * (bw + gap), base, 0], stroke_width=2, color=GREY_B)
        ticks = VGroup()
        for c in np.unique(CUTS):
            idx = np.flatnonzero(CUTS[ORDER] == c)
            xm = x0 + (idx.mean()) * (bw + gap) + bw / 2
            ticks.add(MathTex(f"{c:g}", font_size=26, color=value_color(c, lo, hi)).move_to([xm, base - 0.3, 0]))
        xlab = T("all 64 colorings, sorted by cut value →", 22, DIM).next_to(ticks, DOWN, buff=0.12)
        ylab = T("probability", 22, DIM).rotate(PI / 2).next_to(axis, LEFT, buff=0.15).shift(UP * 1.3)

        # -- circuit ------------------------------------------------------------
        cy, dy, cx0 = -1.75, 0.3, -6.6
        wires = VGroup(*[Line([cx0, cy - i * dy, 0], [cx0 + 6.0, cy - i * dy, 0], stroke_width=1.5, color=GREY_B)
                         for i in range(N)])
        mid = cy - (N - 1) * dy / 2
        hbox = VGroup(*[VGroup(Square(0.24, color=WHITE, stroke_width=1.5).set_fill(BG, 1),
                               T("H", 15)).move_to([cx0 + 0.6, cy - i * dy, 0]) for i in range(N)])
        cbox = VGroup(Rectangle(width=1.7, height=N * dy + 0.05, color=C1).set_fill(BG, 1),
                      MathTex(r"e^{-i\gamma H_C}", font_size=32, color=C1)).move_to([cx0 + 2.0, mid, 0])
        mbox = VGroup(Rectangle(width=1.7, height=N * dy + 0.05, color=C0).set_fill(BG, 1),
                      MathTex(r"e^{-i\beta H_M}", font_size=32, color=C0)).move_to([cx0 + 3.95, mid, 0])
        meas = VGroup(*[VGroup(Square(0.24, color=WHITE, stroke_width=1.5).set_fill(BG, 1),
                               Arc(radius=0.07, start_angle=PI * 0.15, angle=PI * 0.7, stroke_width=1.2).shift(DOWN * 0.03))
                        .move_to([cx0 + 5.6, cy - i * dy, 0]) for i in range(N)])

        self.say("q2")
        self.play(FadeOut(goal), FadeOut(bitstr), Transform(g, GraphMob(pos=g.pos, r=0.24, show_w=False)))
        self.play(Create(wires), FadeIn(hbox))
        self.play(Create(axis), FadeIn(ticks), FadeIn(xlab), FadeIn(ylab))
        self.play(FadeIn(bars))
        uni = MathTex(r"|+\rangle^{\otimes 6} = \tfrac{1}{8}\sum_x |x\rangle", font_size=34).move_to([1.3, 3.1, 0])
        self.play(Write(uni))
        self.done()

        # -- phases --------------------------------------------------------------
        ay = 2.65

        def arrows_fn():
            psi = qaoa_state(gt.get_value(), btk.get_value())
            grp = VGroup()
            for j, k in enumerate(ORDER):
                c = np.array([x0 + j * (bw + gap) + bw / 2, ay, 0])
                a = np.angle(psi[k])
                d = 0.16 * np.array([np.cos(a), np.sin(a), 0])
                grp.add(Line(c, c + d, stroke_width=2, color=value_color(CUTS[k], lo, hi)),
                        Dot(c, radius=0.012, color=GREY_B))
            return grp

        arrows = always_redraw(arrows_fn)
        self.say("q3")
        self.play(FadeOut(uni), FadeIn(cbox, scale=1.1))
        ph = MathTex(r"|x\rangle \;\mapsto\; e^{-i\gamma\, C(x)}\,|x\rangle", font_size=36, color=C1).move_to([1.3, 3.3, 0])
        self.play(Write(ph), FadeIn(arrows))
        self.wait(1)
        self.play(gt.animate.set_value(GAMMA), run_time=6, rate_func=smooth)
        gl = MathTex(rf"\gamma = {GAMMA:.2f}", font_size=30, color=C1).next_to(cbox, DOWN, buff=0.12)
        self.play(FadeIn(gl))
        self.done()

        self.say("q4")
        self.play(FadeIn(mbox, scale=1.1), FadeOut(ph))
        mx = MathTex(r"H_M = \sum_i X_i \quad(\text{interference})", font_size=34, color=C0).move_to([1.3, 3.3, 0])
        self.play(Write(mx))
        self.play(btk.animate.set_value(BETA), run_time=7, rate_func=smooth)
        bl = MathTex(rf"\beta = \pi/8", font_size=30, color=C0).next_to(mbox, DOWN, buff=0.12)
        self.play(FadeIn(bl))
        self.done()

        self.say("q5")
        self.play(FadeIn(meas))
        e0 = cut_value  # noqa
        ev = ValueTracker(float(np.mean(CUTS)))
        exp_lab = VGroup(MathTex(r"\langle C\rangle =", font_size=40),
                         DecimalNumber(ev.get_value(), num_decimal_places=2, font_size=40, include_sign=True))
        exp_lab.arrange(RIGHT).move_to([1.6, 3.3, 0])
        exp_lab[1].add_updater(lambda m: m.set_value(ev.get_value()))
        self.play(FadeOut(mx), FadeIn(exp_lab))
        coin = T("coin flip", 22, DIM).next_to(exp_lab, RIGHT, buff=0.3)
        self.play(FadeIn(coin))
        self.wait(1)
        self.play(ev.animate.set_value(DATA["expect"]), FadeOut(coin), run_time=2.5)
        mxl = T(f"max cut = {G['cmax']:g}", 24, DIM).next_to(exp_lab, RIGHT, buff=0.4)
        self.play(FadeIn(mxl))
        bt = VGroup(T("depth-1 QAOA:", 26), T("just two angles, γ and β", 26, DIM)).arrange(DOWN, aligned_edge=LEFT)
        bt.next_to(meas, RIGHT, buff=0.6)
        self.play(FadeIn(bt, shift=LEFT * 0.2))
        self.done()
        bars.clear_updaters()
        arrows.clear_updaters()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 4 · Parameters
def cmap(t):
    stops = [ManimColor("#0d1b3a"), ManimColor("#236192"), ManimColor("#58C4DD"), ManimColor("#F4C542"), ManimColor("#FFF6C8")]
    t = float(np.clip(t, 0, 1)) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    return interpolate_color(stops[i], stops[i + 1], t - i)


class S4Params(VScene):
    def heatmap(self, L):
        L_ = DATA["landscape"]
        F = np.array(L_["F"])  # [gamma, beta]
        lo, hi = F.min(), F.max()
        H = F.shape[1]
        img = np.zeros((H, F.shape[0], 3), dtype=np.uint8)
        for a in range(F.shape[0]):
            for b in range(H):
                c = cmap((F[a, b] - lo) / (hi - lo)).to_rgb()
                img[H - 1 - b, a] = (np.array(c) * 255).astype(np.uint8)
        im = ImageMobject(img)
        im.set_resampling_algorithm(RESAMPLING_ALGORITHMS["bilinear"])
        im.width = L
        im.stretch_to_fit_height(L)
        ax = Axes(x_range=[0, PI / 2, PI / 4], y_range=[0, PI / 2, PI / 4], x_length=L, y_length=L, tips=False,
                  axis_config={"stroke_width": 2, "color": GREY_B})
        im.move_to(ax.c2p(PI / 4, PI / 4))
        labs = VGroup(
            MathTex("0", font_size=26).next_to(ax.c2p(0, 0), DL, buff=0.08),
            MathTex(r"\pi/4", font_size=26).next_to(ax.c2p(PI / 4, 0), DOWN, buff=0.12),
            MathTex(r"\pi/2", font_size=26).next_to(ax.c2p(PI / 2, 0), DOWN, buff=0.12),
            MathTex(r"\pi/4", font_size=26).next_to(ax.c2p(0, PI / 4), LEFT, buff=0.12),
            MathTex(r"\pi/2", font_size=26).next_to(ax.c2p(0, PI / 2), LEFT, buff=0.12),
            MathTex(r"\gamma", font_size=36).next_to(ax.c2p(PI / 2, 0), RIGHT, buff=0.2),
            MathTex(r"\beta", font_size=36).next_to(ax.c2p(0, PI / 2), UP, buff=0.15),
        )
        return im, ax, labs

    def construct(self):
        self.chapter("3 · Choosing the angles")
        L = 5.2
        im, ax, labs = self.heatmap(L)
        grp = Group(im, ax, labs).shift(LEFT * 3.2 + DOWN * 0.3)
        self.say("p1")
        self.play(FadeIn(im), Create(ax), FadeIn(labs))
        cbar_t = T("brighter = larger expected cut ⟨C⟩", 24, DIM).next_to(ax, UP, buff=0.5)
        self.play(FadeIn(cbar_t))
        self.wait(2.5)
        grid = np.arange(0, PI / 2 + 1e-9, 0.1)
        dots = VGroup(*[Dot(ax.c2p(a, b), radius=0.035, color=WHITE) for b in grid for a in grid])
        cnt = Integer(256, font_size=48)
        cnt_lab = VGroup(cnt, T("circuits on the quantum computer", 26, DIM)).arrange(RIGHT).move_to(RIGHT * 3.4 + UP * 1.2)
        cnt.set_value(0)
        self.play(FadeIn(cnt_lab))
        cnt.add_updater(lambda m: m.set_value(sum(1 for d in dots if d.get_fill_opacity() > 0.5)))
        dots.set_opacity(0)
        self.add(dots)
        self.play(LaggedStart(*[d.animate.set_opacity(1) for d in dots], lag_ratio=0.03, run_time=6))
        cnt.clear_updaters()
        cnt.set_value(256)
        gb = DATA["landscape"]["grid_best"]
        best = Circle(radius=0.13, color=WHITE, stroke_width=4).move_to(ax.c2p(*gb))
        bl = T("best grid point", 24).next_to(cnt_lab, DOWN, buff=0.5)
        self.play(Create(best), FadeIn(bl))
        self.done()

        self.say("p2")
        self.play(FadeOut(Group(im, ax, labs, dots, best, cbar_t)), FadeOut(cnt_lab), FadeOut(bl))
        assum = T("regular · triangle-free · weights ±a", 28, DIM).to_edge(UP, buff=0.9)
        f = MathTex(r"f_{uv} = \frac{w_{uv}}{2} + \frac{a}{2}\,", r"\sin 4\beta", r"\;\cdot\;",
                    r"\sin(\gamma a)\cos^{d-1}(\gamma a)", font_size=50).next_to(assum, DOWN, buff=0.5)
        self.play(FadeIn(assum), Write(f, run_time=2.5))
        self.wait(1.5)
        b1 = SurroundingRectangle(f[1], color=C0)
        bres = MathTex(r"\max \;\Rightarrow\; \beta = \pi/8", font_size=40, color=C0).next_to(b1, DOWN, buff=0.5).shift(LEFT * 1.5)
        self.play(Create(b1), Write(bres))
        self.wait(3.5)
        b2 = SurroundingRectangle(f[3], color=C1)
        self.play(ReplacementTransform(b1, b2))
        pax = Axes(x_range=[0, PI / 2, PI / 4], y_range=[0, 0.45, 0.2], x_length=4.2, y_length=2.0, tips=False,
                   axis_config={"color": GREY_B}).next_to(b2, DOWN, buff=0.5).shift(LEFT * 0.4)
        curve = pax.plot(lambda y: np.sin(y) * np.cos(y) ** 2, color=C1, stroke_width=4)
        ystar = np.arctan(1 / np.sqrt(2))
        pk = Dot(pax.c2p(ystar, np.sin(ystar) * np.cos(ystar) ** 2), color=WHITE)
        plab = MathTex(r"d=3", font_size=26, color=DIM).next_to(pax, RIGHT, buff=0.1).shift(UP * 0.6)
        xl = MathTex(r"\gamma a", font_size=28).next_to(pax.x_axis, RIGHT, buff=0.1)
        self.play(Create(pax), FadeIn(xl), Create(curve), FadeIn(plab))
        self.play(FadeIn(pk, scale=2), Flash(pk, color=WHITE))
        self.wait(2)
        final = MathTex(r"\bar\gamma = \frac{1}{\bar a}\arctan\frac{1}{\sqrt{\bar d - 1}}", r",\qquad", r"\bar\beta = \frac{\pi}{8}",
                        font_size=50).to_edge(DOWN, buff=0.4)
        box = SurroundingRectangle(final, color=WHITE, buff=0.2)
        self.play(Write(final), Create(box))
        self.done()

        self.say("p3")
        self.play(FadeOut(VGroup(assum, f, b2, bres, pax, curve, pk, plab, xl)),
                  VGroup(final, box).animate.scale(0.7).to_corner(UR, buff=0.4))
        legend = VGroup(T("ā = average |weight|,  d̄ = average degree", 24, DIM)).next_to(box, DOWN, buff=0.25)
        self.play(FadeIn(Group(im, ax, labs, best)), FadeIn(legend))
        star = Star(5, outer_radius=0.2, color=CUT, fill_opacity=1).move_to(ax.c2p(GAMMA, BETA))
        self.play(GrowFromCenter(star), Flash(star, color=CUT))
        cmp = VGroup(
            VGroup(Star(5, outer_radius=0.12, color=CUT, fill_opacity=1), T(f"formula (1 circuit):  ⟨C⟩ = {DATA['landscape']['est']:.4f}", 26)).arrange(RIGHT),
            VGroup(Circle(radius=0.1, color=WHITE), T(f"best of 256 grid points:  ⟨C⟩ = {DATA['landscape']['grid_max']:.4f}", 26)).arrange(RIGHT),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.3).move_to(RIGHT * 3.1 + DOWN * 0.3)
        self.play(FadeIn(cmp[0]))
        self.play(FadeIn(cmp[1]))
        self.wait(3)
        hw = VGroup(T("IBM hardware, 6 test graphs:", 26, DIM),
                    T("worst deviation 0.10 < paper's bound 0.13 ✓", 26, SAME)).arrange(DOWN, aligned_edge=LEFT)
        hw.next_to(cmp, DOWN, buff=0.6, aligned_edge=LEFT)
        self.play(FadeIn(hw, shift=UP * 0.2))
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 5 · LP relaxation
class S5LP(VScene):
    def construct(self):
        self.chapter("4 · The cycle relaxation")
        self.say("l1")
        head = T("Shrink the graph before the quantum computer sees it", 34).to_edge(UP, buff=0.9)
        self.play(FadeIn(head))
        xdef = MathTex(r"x_{uv} = \begin{cases}1 & u,v \text{ on opposite sides}\\ 0 & \text{same side}\end{cases}",
                       font_size=40).shift(UP * 1.2)
        self.play(Write(xdef))
        self.wait(1.5)
        # triangle patterns
        tri_pts = [np.array([0, 0.55, 0]), np.array([-0.55, -0.4, 0]), np.array([0.55, -0.4, 0])]
        pats = [([0, 0, 0], True), ([1, 1, 0], True), ([1, 0, 0], False), ([1, 1, 1], False)]
        tris = VGroup()
        for xs_, ok in pats:
            sides = [(0, 1), (1, 2), (0, 2)]
            t = VGroup()
            for (a, b), xv in zip(sides, xs_):
                t.add(Line(tri_pts[a], tri_pts[b], color=CUT if xv else SAME, stroke_width=5))
            for p in tri_pts:
                t.add(Dot(p, radius=0.09, color=WHITE))
            t.add(T("✓" if ok else "✗", 34, SAME if ok else CUT).next_to(t, DOWN, buff=0.15))
            tris.add(t)
        tris.arrange(RIGHT, buff=1.0).shift(DOWN * 0.9)
        lg = VGroup(VGroup(Line(ORIGIN, RIGHT * 0.5, color=CUT, stroke_width=5), T("split (x=1)", 22)).arrange(RIGHT),
                    VGroup(Line(ORIGIN, RIGHT * 0.5, color=SAME, stroke_width=5), T("together (x=0)", 22)).arrange(RIGHT)
                    ).arrange(RIGHT, buff=0.6).next_to(tris, UP, buff=0.35)
        self.play(FadeIn(lg), LaggedStart(*[FadeIn(t, shift=UP * 0.2) for t in tris], lag_ratio=0.5, run_time=4))
        rule = T("around every triangle: an even number of split pairs", 26, C1).next_to(tris, DOWN, buff=0.35)
        self.play(FadeIn(rule))
        self.wait(2.5)
        lp = MathTex(r"\max \sum_{uv} w_{uv}\, x_{uv}", r"\quad\text{s.t.}\quad",
                     r"x_{uv} \le x_{uw} + x_{vw},\;\; x_{uv}+x_{uw}+x_{vw} \le 2,", r"\;\; 0 \le x \le 1",
                     font_size=36).to_edge(DOWN, buff=0.35)
        self.play(Write(lp, run_time=3))
        self.play(Indicate(lp[3], color=C1))
        self.done()

        self.say("l2")
        self.play(FadeOut(VGroup(xdef, tris, lg, rule, lp, head)))
        corners = [np.array(p) for p in [(-2.6, -1.6, 0), (0.6, -2.2, 0), (2.8, -0.2, 0), (1.6, 2.0, 0), (-1.8, 1.6, 0)]]
        poly = Polygon(*corners, color=C0, stroke_width=3).set_fill(C0, 0.18)
        cutpts = VGroup(*[Dot(c, radius=0.11, color=C1) for c in corners])
        cl = T("real cuts", 26, C1).next_to(corners[4], UP + LEFT, buff=0.1)
        pl = T("LP polytope (relaxation)", 26, C0).next_to(poly, DOWN, buff=0.25)
        self.play(LaggedStart(*[GrowFromCenter(d) for d in cutpts], lag_ratio=0.2), FadeIn(cl))
        self.play(DrawBorderThenFill(poly), FadeIn(pl))
        arr = Arrow(LEFT * 4.8 + DOWN * 1.0, LEFT * 3.6 + UP * 0.4, color=WHITE, buff=0)
        al = MathTex(r"w", font_size=36).next_to(arr, LEFT, buff=0.1)
        self.play(GrowArrow(arr), FadeIn(al))
        lvl = DashedLine(corners[3] + np.array([-2.4, -1.4, 0]) * 1.2, corners[3] + np.array([2.4, 1.4, 0]) * 0.4,
                         color=WHITE).rotate(0)
        self.play(Flash(cutpts[3], color=WHITE, flash_radius=0.4), cutpts[3].animate.scale(1.6))
        tl = VGroup(T("LP optimum", 26), T("= upper bound", 26), T("here it is a corner", 24, SAME),
                    T("→ tight: 2 = MaxCut", 24, SAME)).arrange(DOWN, aligned_edge=LEFT).next_to(poly, RIGHT, buff=0.45).shift(UP * 0.6)
        self.play(FadeIn(tl))
        self.done()

        self.say("l3")
        self.play(FadeOut(VGroup(poly, cutpts, cl, pl, arr, al, tl)))
        bf = MathTex(r"b_{uv} = 1 - 2\,x_{uv}^{*}", font_size=46).to_edge(UP, buff=0.9).shift(LEFT * 3)
        self.play(Write(bf))
        B = np.array(DATA["lp"]["b"])
        s = 0.62
        cells = VGroup()
        for i in range(N):
            for j in range(N):
                sq = Square(s, stroke_width=1.5, color=BG)
                if i == j:
                    sq.set_fill(GREY_E, 1)
                    lab = VGroup()
                else:
                    sq.set_fill(SAME if B[i, j] > 0 else CUT, 0.25 + 0.6 * abs(B[i, j]))
                    lab = MathTex(f"{B[i, j]:+.0f}", font_size=26)
                cells.add(VGroup(sq, lab.move_to(sq)).move_to([j * s, -i * s, 0]))
        cells.move_to(LEFT * 3 + DOWN * 0.8)
        rl = VGroup(*[T(str(i), 22, DIM).next_to(cells[i * N], LEFT, buff=0.15) for i in range(N)])
        cl_ = VGroup(*[T(str(j), 22, DIM).next_to(cells[j], UP, buff=0.12) for j in range(N)])
        self.play(LaggedStart(*[FadeIn(c) for c in cells], lag_ratio=0.02, run_time=2), FadeIn(rl), FadeIn(cl_))
        key = VGroup(VGroup(Square(0.3).set_fill(SAME, 0.85).set_stroke(width=0), T("+1  surely same side", 26)).arrange(RIGHT),
                     VGroup(Square(0.3).set_fill(CUT, 0.85).set_stroke(width=0), T("−1  surely opposite", 26)).arrange(RIGHT),
                     VGroup(Square(0.3).set_fill(GREY, 0.3).set_stroke(width=0), T("≈ 0  unsure", 26)).arrange(RIGHT)
                     ).arrange(DOWN, aligned_edge=LEFT, buff=0.3).move_to(RIGHT * 3.4 + UP * 0.8)
        self.play(FadeIn(key, lag_ratio=0.3))
        self.wait(3)
        row = SurroundingRectangle(VGroup(*cells[3 * N:4 * N]), color=C1, buff=0.04)
        g = GraphMob(pos=grid_pos(0.55, np.array([3.4, -2.0, 0])), r=0.22, show_w=False).paint(DATA["xopt"])
        self.play(Create(row), FadeIn(g))
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 6 · Shrinking
class S6Shrink(VScene):
    def construct(self):
        self.chapter("5 · Shrinking")
        pos = grid_pos(1.0, UP * 0.6)
        W = {(u, v): w for u, v, w in EDGES}
        alive = list(range(N))
        members = {i: [i] for i in range(N)}
        V = {i: vertex(i, pos[i], 0.32) for i in range(N)}
        E = {k: edge(pos[k[0]], pos[k[1]], w, 0.32) for k, w in W.items()}
        self.add(*E.values(), *V.values())
        B = np.array(DATA["lp"]["b"])
        info = T("", 28)

        def key(a, b):
            return (min(a, b), max(a, b))

        self.say("s1")
        self.wait(0.5)
        for step, (u, v, s) in enumerate(DATA["shrink"]["merges"]):
            if step == 1:
                self.say("s2")
            # u survives (smaller id), v merges into u
            keep, gone = (u, v) if u < v else (v, u)
            hl = VGroup(SurroundingRectangle(V[keep], color=C1, buff=0.08), SurroundingRectangle(V[gone], color=C1, buff=0.08))
            new_info = MathTex(rf"b_{{{u}{v}}} = {B[u, v]:+.0f}", r"\;\Rightarrow\;",
                               r"\text{same side}" if s == 1 else r"\text{opposite sides}", r",\;\; w'_{%dt} = w_{%dt} %s w_{%dt}" % (keep, keep, "+" if s == 1 else "-", gone),
                               font_size=36, color=SAME if s == 1 else CUT).to_edge(DOWN, buff=0.6)
            self.play(Create(hl), FadeTransform(info, new_info))
            info = new_info
            # new weights
            NW = {}
            for (a, b), w in W.items():
                if gone in (a, b):
                    t = b if a == gone else a
                    if t == keep:
                        continue
                    NW[key(keep, t)] = NW.get(key(keep, t), 0) + s * w
                else:
                    NW[key(a, b)] = NW.get(key(a, b), 0) + w
            NW = {k: w for k, w in NW.items() if abs(w) > 1e-9}
            # animate: gone vertex slides into keep, its edges follow
            moving = []
            for k in list(E):
                if gone in k:
                    t = k[1] if k[0] == gone else k[0]
                    if t == keep:
                        moving.append(FadeOut(E.pop(k)))
                    else:
                        old = E.pop(k)
                        moving.append(Transform(old, edge(pos[keep], pos[t], W[k], 0.32, show_w=False)))
                        self._tmp = getattr(self, "_tmp", []) + [old]
            self.play(V[gone].animate.move_to(pos[keep]).set_opacity(0.0), FadeOut(hl), *moving, run_time=1.6)
            self.remove(V[gone])
            members[keep] += members.pop(gone)
            alive.remove(gone)
            # rebuild edges with new weights
            anims = []
            for k in list(E):
                anims.append(FadeOut(E.pop(k)))
            for old in getattr(self, "_tmp", []):
                anims.append(FadeOut(old))
            self._tmp = []
            for k, w in NW.items():
                E[k] = edge(pos[k[0]], pos[k[1]], w, 0.32)
                anims.append(FadeIn(E[k]))
            lab = T("{" + ",".join(map(str, sorted(members[keep]))) + "}", 22).move_to(pos[keep])
            newv = vertex(keep, pos[keep], 0.32 + 0.06 * (len(members[keep]) - 1), label="")
            newv[1].become(lab)
            anims.append(Transform(V[keep], newv))
            self.play(*anims, run_time=1.2)
            W = NW
            self.wait(0.6)
        q = T("6 qubits  →  3 qubits", 36, C1).next_to(info, UP, buff=0.4)
        self.play(FadeIn(q, scale=1.2))
        self.done()

        self.say("s3")
        self.play(FadeOut(info), FadeOut(q))
        shr = DATA["shrink"]
        sc = np.array(shr["cuts"]) + shr["offset"]
        sp = np.array(shr["probs"])
        order = np.argsort(sc, kind="stable")
        bars = VGroup()
        for j, k in enumerate(order):
            h = sp[k] * 4.2
            r = Rectangle(width=0.4, height=max(h, 0.01), stroke_width=0).set_fill(value_color(sc[k], sc.min(), sc.max()), 1)
            r.move_to([2.4 + j * 0.5, -1.6 + h / 2, 0])
            bars.add(r)
        bl = T("QAOA on 3 qubits", 24, DIM).next_to(bars, UP, buff=0.2).align_to(bars, LEFT)
        everything = VGroup(*V.values(), *E.values())
        self.play(everything.animate.scale(0.75).shift(LEFT * 2.8 + UP * 0.3))
        self.play(FadeIn(bl), LaggedStart(*[GrowFromEdge(b, DOWN) for b in bars], lag_ratio=0.1))
        pbest = sp[sc == sc.max()].sum()
        bt = T(f"optimum in {pbest:.0%} of shots", 24, C1).next_to(bl, UP, buff=0.12).align_to(bl, LEFT)
        self.play(FadeIn(bt))
        # unshrink: split back to original vertices with colours
        x_un = shr["x_un"]
        g = GraphMob(pos=grid_pos(1.0 * 0.75, UP * 0.6 * 0.75 + LEFT * 2.8 + UP * 0.3), r=0.24)
        g.paint(x_un)
        self.play(FadeOut(everything), FadeIn(g, scale=0.8), run_time=1.5)
        val = T(f"unshrink → cut value = {cut_value(x_un):g}  (optimal ✓)", 30, SAME).next_to(g, DOWN, buff=0.5)
        self.play(Write(val))
        steps = ["graph", "LP", "shrink", "QAOA", "unshrink"]
        boxes = VGroup(*[VGroup(RoundedRectangle(corner_radius=0.1, width=1.7, height=0.6,
                                                 color=C1 if s_ == "QAOA" else GREY_B).set_fill(C1 if s_ == "QAOA" else BG, 0.25),
                                T(s_, 24)) for s_ in steps]).arrange(RIGHT, buff=0.45).to_edge(DOWN, buff=0.35)
        arrs = VGroup(*[Arrow(boxes[i].get_right(), boxes[i + 1].get_left(), buff=0.05, stroke_width=3,
                              max_tip_length_to_length_ratio=0.3) for i in range(4)])
        self.play(FadeOut(val), FadeIn(boxes, lag_ratio=0.2), FadeIn(arrs))
        qt = T("quantum", 22, C1).next_to(boxes[3], UP, buff=0.1)
        self.play(FadeIn(qt))
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 7 · Results
class S7Results(VScene):
    def construct(self):
        self.chapter("6 · Results on IBM hardware")
        cv = DATA["curves"]["3x3b"]
        ax = Axes(x_range=[0, 7, 1], y_range=[0.4, 1.0, 0.1], x_length=8, y_length=4.6, tips=False,
                  axis_config={"color": GREY_B, "include_numbers": True, "font_size": 26}).shift(LEFT * 1.2 + DOWN * 0.3)
        xl = T("shrunk vertices k", 26, DIM).next_to(ax.x_axis, DOWN, buff=0.5)
        yl = T("approximation ratio r", 26, DIM).rotate(PI / 2).next_to(ax.y_axis, LEFT, buff=0.6)
        ttl = T("3×3 grid · ibm_rensselaer (120 qubits) · 10,000 shots per point", 26).to_edge(UP, buff=0.9)
        self.say("r1")
        self.play(FadeIn(ttl), Create(ax), FadeIn(xl), FadeIn(yl))

        def line(pts, col):
            ps = [ax.c2p(k, r) for k, r in pts]
            return VGroup(VMobject(color=col, stroke_width=5).set_points_as_corners(ps),
                          *[Dot(p, color=col, radius=0.07) for p in ps])

        lp = line(cv["lp"], C1)
        rd = line(cv["random"], DIM)
        self.wait(2.5)
        self.play(Create(lp[0], run_time=4), LaggedStart(*[GrowFromCenter(d) for d in lp[1:]], lag_ratio=0.3, run_time=4))
        l1 = T("LP shrinking", 28, C1).next_to(ax.c2p(7, 1.0), RIGHT, buff=0.2)
        a = T(f"{cv['lp'][0][1]:.0%}", 26, C1).next_to(ax.c2p(0, cv["lp"][0][1]), UP, buff=0.3).shift(RIGHT * 0.35)
        self.play(FadeIn(l1), FadeIn(a))
        self.wait(2)
        self.play(Create(rd[0], run_time=3), LaggedStart(*[GrowFromCenter(d) for d in rd[1:]], lag_ratio=0.3, run_time=3))
        l2 = T("random shrinking", 28, DIM).next_to(ax.c2p(7, cv["random"][-1][1]), RIGHT, buff=0.2)
        self.play(FadeIn(l2))
        self.done()

        self.say("r2")
        self.play(FadeOut(VGroup(ax, lp, rd, l1, l2, a, xl, yl, ttl)))
        big = VGroup(T("Paper's 100-vertex benchmarks (Biq Mac)", 32, DIM),
                     MathTex(r"100 \text{ vertices} \;\longrightarrow\; 6 \text{ qubits}", font_size=56),
                     VGroup(T("t2g10:  98 %", 40, C1), T("ising:  96 %", 40, C1)).arrange(RIGHT, buff=1.2),
                     T("6 of 7 claims reproduced · 3 of them on newer hardware", 32, SAME)
                     ).arrange(DOWN, buff=0.55)
        for m in big:
            self.play(FadeIn(m, shift=UP * 0.2), run_time=0.9)
            self.wait(1.2)
        self.done()
        self.play(*[FadeOut(m) for m in self.mobjects])


# ---------------------------------------------------------------------------- 8 · Takeaway
class S8Takeaway(VScene):
    def construct(self):
        self.say("t1")
        steps = [("Relax", "cheap classical LP"), ("Fix", "what it is sure of"),
                 ("Solve the core", "on the scarce solver"), ("Map back", "to the full problem")]
        boxes = VGroup()
        for i, (a, b) in enumerate(steps):
            col = C1 if i == 2 else C0
            r = RoundedRectangle(corner_radius=0.15, width=2.8, height=1.5, color=col).set_fill(col, 0.12)
            boxes.add(VGroup(r, VGroup(T(a, 30), T(b, 20, DIM)).arrange(DOWN, buff=0.15).move_to(r)))
        boxes.arrange(RIGHT, buff=0.55)
        arrs = VGroup(*[Arrow(boxes[i].get_right(), boxes[i + 1].get_left(), buff=0.05) for i in range(3)])
        for i, bx in enumerate(boxes):
            self.play(FadeIn(bx, shift=UP * 0.3), *([GrowArrow(arrs[i - 1])] if i else []), run_time=0.9)
            self.wait(2.3)
        self.done()
        self.say("t2")
        msg = T("Let integer programming shrink the problem,\nand a few qubits are enough.", 40).next_to(boxes, DOWN, buff=1.0)
        self.play(Write(msg, run_time=2.5))
        self.done(pad=2.0)
        self.play(*[FadeOut(m) for m in self.mobjects], run_time=1.5)


SCENES = ["S1Intro", "S2MaxCut", "S3QAOA", "S4Params", "S5LP", "S6Shrink", "S7Results", "S8Takeaway"]
