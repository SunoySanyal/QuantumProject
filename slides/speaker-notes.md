# Ten-minute speaking script

Speakers: **Sunoy** (slides 1–5), **Skye** (slides 6–9) and **Jason** (slides 10–14). Each speaks 3:20. Pace about 150 words per minute; the word count of each part is given next to its time budget. Handovers are marked. Cumulative timestamps end at 10:00. Every number below is in `assets/numbers.tex` or the data files listed in `README.md`.

## 1 · Title · Sunoy · 0:00–0:25 (25 s, ~60 words)

Hi, I'm Sunoy Sanyal, with Skye Zhang and Jason Dai. Our project reproduces a paper by Wagner, Nüßlein and Liers on combining integer programming with QAOA. All the ideas are theirs; our work is an independent re-implementation, tested on RPI's own IBM quantum computer. The headline: a hundred-vertex problem shrinks to six qubits and still reaches ninety-six to ninety-eight percent.

## 2 · Motivation · Sunoy · 0:25–1:05 (40 s, ~100 words)

The problem is QUBO, which is the same as weighted MaxCut: split the vertices of a graph into two groups so that the total weight of the edges between the groups is as large as possible. On the left, a three-by-three grid; the red edges are cut, and dashed edges have negative weight. QAOA, the quantum algorithm we use, needs one qubit per vertex. Our largest graphs have a hundred vertices, far more than today's hardware runs well. The paper's idea: let classical integer programming shrink the graph first, so the quantum computer only sees ten qubits or fewer.

## 3 · Depth-1 QAOA with no parameter search · Sunoy · 1:05–1:55 (50 s, ~125 words)

Depth-one QAOA has two angles, gamma and beta. Usually you search for them on the quantum computer, one circuit per guess. The paper gives a closed formula instead: gamma-bar from the mean weight and mean degree, and beta-bar equal to pi over eight. On the left is the expected cut for a four-vertex graph over all angles. The grid search would cost two hundred fifty-six circuits; the star is the formula, one circuit, right next to the best grid point. We measure quality with the approximation ratio r: zero is the worst cut, one is the best. We checked the formula itself: it matches a full statevector simulation to about ten to the minus fifteen, claim C1, and gives the exact optimum on regular graphs, claim C2.

## 4 · The method · Sunoy · 1:55–2:45 (50 s, ~125 words)

Here is the whole method on a real six-vertex instance. Step one, the weighted graph. Step two, a classical linear program, the cycle relaxation. It gives an upper bound and, for every pair of vertices, a correlation: red means the two should be on opposite sides, gray the same side. Step three, we merge the most strongly correlated pairs; here three merges. Step four, QAOA runs on what is left: three qubits instead of six. Step five, every measured sample is unshrunk back to a cut of the original graph. Only step four is quantum; everything else is classical. k, the number of merged vertices, is the knob we turn in the results.

## 5 · What we reproduced, and how · Sunoy · 2:45–3:20 (35 s, ~90 words)

We tested seven claims, C1 to C7, listed on the left. We wrote everything from scratch in Python, with Qiskit, HiGHS for the linear programs, Gurobi for exact solves, and a hundred ninety-five unit tests. The big difference is the hardware: the paper used a twenty-seven-qubit IBM machine that is now retired. We used ibm_rensselaer, a hundred twenty qubits, so hardware numbers cannot match exactly, only trends. Skye will now show the results.

## 6 · Parameter estimate on real hardware · Skye · 3:20–4:10 (50 s, ~125 words)

Thanks, Sunoy. First: how good is the formula compared with an exhaustive grid search? These six graphs, a to f, are copied from the paper, so this is a like-for-like comparison. Each bar is the deviation from the best grid point; lower is better. In ideal simulation we match the paper to within one hundredth on all six. On ibm_rensselaer, red, our worst deviation is zero point one zero, below the paper's thirteen percent bound. So claim C3 holds on real hardware. Against the paper's hardware, dark gray, we are lower on a, d and f and higher on b, c and e; our worst case, point one zero, beats the paper's, point one three.

## 7 · Parameter estimate at 100 vertices · Skye · 4:10–4:50 (40 s, ~100 words)

At a hundred vertices we can only simulate. On eighty random graphs at four densities, the mean deviation stays within one point two percent, inside the paper's two-percent target, so we match the paper. Some values are even negative: the formula lands between grid points and beats the best one. Two structured graphs miss: a regular and a triangle-free graph give three and six percent, above the target. The paper did not publish these random graphs, so ours are different graphs from the same recipe.

## 8 · Shrinking on real hardware · Skye · 4:50–5:50 (60 s, ~150 words)

This is the central hardware experiment, the paper's Figure 5. Four small graphs, ten thousand shots per point. The x-axis is k, the number of shrunk vertices. Red is LP shrinking on ibm_rensselaer: it climbs from fifty to seventy percent to ninety-nine or a hundred percent on all four, with only two small dips. Gray is random shrinking, twenty random orderings: it stays flat, or peaks after one merge and then falls, for example from seventy-four to fifty percent on the six-vertex normal graph. The dashed line is a coin flip, and real QAOA beats it already before any shrinking. The open circles are the paper's hardware points; they come from its own random weights, so compare the trend, not single values. The trend is the same, so claim C5 is reproduced qualitatively.

## 9 · Every instance vs the paper · Skye · 5:50–6:40 (50 s, ~125 words)

Here is every hardware value against the paper. Red means we beat the paper, outlined means equal, gray means below. The two bottom rows matter most, because they are the exact same hundred-vertex instances the paper used, from the Biq Mac library. Shrunk to six qubits, t2g10 reaches ninety-eight percent, beating the paper's ninety-six; ising reaches ninety-six, below the paper's ninety-eight. Both are at least ninety-six percent, so claim C6 holds. At k equals n minus two, every instance reaches ninety-nine or a hundred percent. One thing is slower: the linear program at a hundred vertices takes sixty-six to eighty seconds, above the paper's sixty-second target. Jason will explain why shrinking works.

## 10 · Why LP shrinking works · Jason · 6:40–7:25 (45 s, ~115 words)

Thanks, Skye. Why does LP shrinking keep the quality while random shrinking loses it? The answer is in the correlations. On all nine instances, the linear program is exact: every correlation is plus or minus one, and the LP bound equals the true maximum. So each LP merge agrees with an optimal cut: the ticks. A random merge can force two vertices onto the wrong side, the crosses, and that cut is gone for good. With an exact solver after shrinking, LP stays at a hundred percent for every k, claim C4; random shrinking falls to sixty-one percent. So on these instances the classical step carries much of the quality.

## 11 · Fig. 6, C7 · Jason · 7:25–8:00 (35 s, ~90 words)

The last claim, C7: LP shrinking against recursive QAOA and Goemans–Williamson on eighty random hundred-vertex graphs. On the sparsest graphs LP shrinking stays at or above 99.7 percent, as in the paper. RQAOA falls as more vertices are merged, to about 97 percent: the paper's trend, slightly higher. Both beat Goemans–Williamson at about 95 percent. At the highest density LP shrinking breaks down: Goemans–Williamson beats it from sixty merges on, as in the paper, and RQAOA overtakes it even earlier.

## 12 · Differences and lessons · Jason · 8:00–8:45 (45 s, ~115 words)

Where do we differ? The two structured hundred-vertex graphs miss the parameter target. On hardware, eleven of forty-six values are below the paper's, mostly at middle shrinking levels, on small graphs with different random weights. The identical ising instance is two points below at k equals n minus six, and our LP is slower. What did we learn? The paper left twenty-two details open; we resolved and logged each one. Without published instances, compare trends, not single numbers. Closed-form angles mean no optimisation loop on the quantum computer: all nine shrunk instances ran in one batched job. And the newer device starts higher on four of six small graphs.

## 13 · Main takeaways · Jason · 8:45–9:25 (40 s, ~100 words)

Step back from MaxCut for a moment. The real technique has four steps. Relax the problem into something cheap and classical. Fix what the relaxation is confident about. Give only the small, uncertain core to the scarce, expensive solver; here that was QAOA on at most ten qubits. Then map the answer back. That pattern fits any hard yes-or-no decision problem with a good relaxation, whether it is partitioning, scheduling, selection or design. What we take into our own research: check how tight your relaxation is, prefer closed-form settings to expensive search, and write down every assumption.

## 14 · Conclusion · Jason · 9:25–10:00 (35 s, ~85 words)

To conclude: we re-implemented the method from scratch and tested seven claims, and six are reproduced, three of them on a newer IBM machine than the paper used; only two structured graphs miss the parameter target. The comparison with recursive QAOA and Goemans–Williamson is the one result still being finalised. Let integer programming shrink the problem, and a few qubits are enough. Thank you for listening. We are happy to take questions.

## Q&A

**Reminder for all three speakers: repeat each question in your own words before answering** ("So the question is whether…"). This lets everyone hear it and checks you understood it.

| Likely question | Short answer | Who |
|---|---|---|
| If the LP is already exact, why use QAOA at all? | On these instances the LP solution has no fractional values (b = ±1, LP bound = C_max on all 9), so the classical step carries much of the quality. The paper's method is a heuristic for harder cases where the LP is fractional; Fig. 6 (dense random graphs, LP re-solved) is where that matters. We say this openly. | Jason |
| Can you show the circuit? | Backup slide 1, drawn by Qiskit from our code: H on every qubit, one RZZ(−w·γ) per edge (each = CNOT · RZ · CNOT), RX(2β) on every qubit, measure. Angles fixed by the formula. | Sunoy |
| How deep are the circuits on hardware? | Graph c transpiled for FakeSherbrooke: depth 100, 18 two-qubit ECR gates (K4 needs swaps on heavy-hex). Our 4-vertex check on ibm_rensselaer: depth 57, 13 two-qubit gates. The largest shrunk problem had 10 qubits. | Sunoy |
| Why not compare to the paper value by value? | Only graphs a–f (Table 1) and the two Biq Mac instances are the same. The paper did not publish its random weights or seeds, so the other graphs are regenerated: compare trends. | Skye |
| Why are some deviations negative? | The formula's angles fall between grid points and give a better ⟨C⟩ than the best grid point. | Skye |
| Why did 100reg and 100trf miss the 2 % target? | They are regenerated graphs (seeds unpublished); our instances give 0.031 / 0.063 against the paper's 0.007 / 0.02. The random ER graphs, 80 of them, all match. | Skye |
| Where are you below the paper on hardware? | 11 of 46 values, e.g. 2×3 grid at k = n/2 (88 vs 98) and K10 ±1 at k = 0 (62 vs 69). On the identical ising instance at k = n−6: 96 vs 98. | Skye |
| Did you use error mitigation? | No (the paper does not describe any): best-qubit layout, optimisation level 3, no mitigation. | Sunoy |
| How many shots and runs? | 1,024 per parameter point for Table 1; 10,000 per run for Table 2 and Fig. 5; 5.3 M hardware shots in total; 1,515 simulated QAOA runs. | Skye |
| How does noise affect r? | At k = 0: ideal 66–82 %, noisy simulator 60–76 %, hardware 48–69 %. At k = n−2 all three reach 99–100 %. Backup slide 2. | Jason |
| Is the newer device better than the paper's? | At k = 0, higher on 4 of 6 small graphs, about equal on K6 ±1 (48 vs 47), lower on K10 ±1 (62 vs 69). Different random weights, so this is indicative. | Jason |
| Why is your LP slower than 60 s? | 80 s (t2g10) and 66 s (ising), up to 60,000 cutting planes; different machine and implementation. Small instances take under 0.01 s. | Jason |
| How would we use this in our own research? | Look for a relaxation that is often tight, fix the confident variables, and spend the costly solver (quantum, exact MIP, simulation) only on what is left. We kept slide 13 general on purpose. | Jason |
| What did the paper leave unclear? | 22 entries in our ambiguity log: unpublished instances, shot counts, number of random orderings, hardware set-up, whether the LP is re-solved. Backup slide 3. | Jason |
| Fig. 6: how many graphs? | RQAOA and Goemans–Williamson on all 80 graphs (20 per density), every shrunk graph solved exactly with Gurobi and proven optimal. LP shrinking re-solves the LP after every merge, so far only a few graphs per density (the slide footnote gives the counts). C_max is proven for p ≤ 0.15; at p = 0.2 Gurobi did not finish in 600 s, so those ratios are certified ranges. | Jason |
| Why random shrinking with 20 orderings? | The paper does not say how many; we use 20 and report mean ± std (std up to 0.17 on hardware). | Skye |

Backup slides (after "Thank you for listening"): the depth-1 QAOA circuit we run (drawn by Qiskit from our code); simulators vs hardware at k = 0; paper ambiguities we had to resolve.
