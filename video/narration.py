"""Voice-over script. One entry per narration segment; scenes refer to segments by key.

Every number spoken here comes from video/data/scene_data.json (computed by make_data.py from
the project code) or from slides/assets/numbers.tex / data/results.
"""

SEGMENTS: dict[str, str] = {
    # ---------------------------------------------------------------- 1 · Intro
    "i1": "Here is a puzzle. You have a network of a hundred nodes, and you want to split it into two "
          "teams, so that as much connection weight as possible runs between the teams. A quantum "
          "computer can attack this kind of problem, but it needs one qubit per node, and a hundred "
          "well-behaved qubits is still a lot to ask of today's hardware.",
    "i2": "The paper we reproduced, by Wagner, Nüsslein and Liers, has a clever answer. Let classical "
          "integer programming do the heavy lifting first, and shrink the problem until it fits on a "
          "handful of qubits. On a real IBM quantum computer, a hundred-vertex problem, shrunk to six "
          "qubits, still reached ninety-six to ninety-eight percent of the best possible answer. "
          "Let's see how that works.",
    # ---------------------------------------------------------------- 2 · MaxCut
    "m1": "Start with the problem itself, called MaxCut. Here is a small graph: six vertices on a grid, "
          "joined by seven edges. Every edge has a weight. The solid edges are worth plus one, and the "
          "dashed edges are worth minus one.",
    "m2": "A cut colors every vertex with one of two colors, say blue or yellow. An edge is cut when its "
          "two ends get different colors, and the value of the cut is the total weight of the cut "
          "edges. So positive edges want to be cut, and negative edges want their ends to stay together.",
    "m3": "With six vertices there are only sixty-four colorings, so we can simply try them all. The best "
          "colorings score two, for example putting vertex three alone on its side. But the number of colorings doubles "
          "with every vertex you add. At a hundred vertices it is around ten to the thirty, and in "
          "general MaxCut is NP-hard. It is also equivalent to QUBO, quadratic unconstrained binary "
          "optimization, so a good MaxCut method solves a huge family of yes-or-no decision problems.",
    # ---------------------------------------------------------------- 3 · QAOA
    "q1": "Now for the quantum part: QAOA, the Quantum Approximate Optimization Algorithm. Give every "
          "vertex its own qubit. Measuring the six qubits produces six bits, and six bits are exactly a "
          "coloring. So the goal is to prepare a quantum state which, when measured, tends to give good cuts.",
    "q2": "We begin in perfect ignorance. A Hadamard gate on every qubit puts all sixty-four colorings into "
          "an equal superposition. Each bar here is the probability of one coloring, sorted by its cut "
          "value. Right now they are all the same height, so measuring is no better than flipping a coin "
          "for every vertex.",
    "q3": "Step one is the cost layer. For every edge we apply a two-qubit rotation, and the combined "
          "effect is that each coloring picks up a phase proportional to its own cut value, times an "
          "angle gamma. The probabilities do not change yet. Only these hidden arrows turn, and the "
          "better the cut, the further its arrow turns.",
    "q4": "Step two is the mixer, a rotation by an angle beta on every qubit. It lets the colorings "
          "interfere with one another. Because their phases now encode their cut values, the "
          "interference is constructive for good cuts and destructive for bad ones. Watch the "
          "probability flow to the right.",
    "q5": "That is depth-one QAOA: Hadamards, one cost layer, one mixer, and a measurement. The expected "
          "cut climbs from minus one half, the coin-flip average, to about one point zero five. That is "
          "not perfect, but it is clearly biased toward good answers, and we can sample it many times "
          "and keep the best cut we see.",
    # ---------------------------------------------------------------- 4 · Parameters
    "p1": "But which angles should we use? The quality depends on gamma and beta, and here is the whole "
          "landscape for our graph, where brighter means a higher expected cut. The usual approach is a "
          "grid search: run the quantum computer at every grid point and keep the best. On the paper's "
          "grid, that is two hundred and fifty-six circuits, just to choose two numbers.",
    "p2": "The paper's key theoretical result is a closed formula for the depth-one expectation value. "
          "On a regular, triangle-free graph with weights plus or minus a, beta only enters through "
          "sine of four beta, which peaks at beta equals pi over eight. Gamma enters through sine "
          "times cosine to the power d minus one. Setting the derivative to zero gives gamma equals one "
          "over a, times the arctangent of one over root d minus one.",
    "p3": "For a general graph, the paper simply plugs in the average weight and the average degree. One "
          "formula, one circuit, no search. On our grid graph the formula's star lands right next to the "
          "best grid point, and even scores slightly higher, because it is not stuck on the grid. On six "
          "test graphs run on R P I's IBM machine, the formula stayed within ten percent of the grid "
          "optimum, inside the paper's thirteen percent bound.",
    # ---------------------------------------------------------------- 5 · LP relaxation
    "l1": "Now the second big idea: shrink the graph before the quantum computer ever sees it. To decide "
          "what to shrink, we solve a linear program. For every pair of vertices, let x be one if they "
          "are on opposite sides, and zero if they are on the same side. A real cut obeys a triangle "
          "rule: around any triangle, the number of split pairs is even, either zero or two. Writing "
          "these rules as linear inequalities, and letting x take any value between zero and one, "
          "gives the cycle relaxation.",
    "l2": "Picture the real cuts as corner points. The relaxation is a polytope that contains all of them, "
          "and linear programming finds its best point quickly, giving an upper bound on the true "
          "maximum. When that best point is itself a corner, the relaxation is tight.",
    "l3": "From the solution we read off a correlation for each pair: b equals one minus two x. Plus one "
          "means surely the same side, minus one means surely opposite sides, and values near zero mean "
          "the program is unsure. On our graph it is confident about every pair: vertex three sits "
          "opposite everyone else.",
    # ---------------------------------------------------------------- 6 · Shrinking
    "s1": "Shrinking uses the most confident pairs. Take the pair with the largest correlation in absolute "
          "value, and merge the two vertices into one, which fixes their relative sides. Their edges to "
          "other vertices are added together, with the sign flipped if the two were meant to be on "
          "opposite sides.",
    "s2": "Then repeat. After three merges our six vertices have become three. QAOA now needs three qubits "
          "instead of six, and a much shorter circuit, which on noisy hardware matters a lot.",
    "s3": "Run QAOA on the small graph, take each measured sample, and unshrink it: every merged vertex "
          "simply copies, or flips, the color of its partner. Here we recover the optimal cut of the "
          "original graph, with value two. Only one step of this pipeline was quantum.",
    # ---------------------------------------------------------------- 7 · Results
    "r1": "Does it work on real hardware? Here is a three-by-three grid, run on IBM's one hundred and "
          "twenty qubit machine at R P I. Along the bottom is how many vertices we shrink. With LP "
          "shrinking, the approximation ratio climbs from sixty-eight percent all the way to one hundred. "
          "Shrinking random pairs instead stays flat, or gets worse, because a random merge can force two "
          "vertices onto the wrong sides, and then the best cut is gone for good.",
    "r2": "And on the paper's own hundred-vertex benchmark instances, shrunk down to just six qubits, the "
          "hardware reached ninety-six to ninety-eight percent. In our reproduction, six of the seven "
          "claims we tested held up, three of them on newer hardware than the paper used.",
    # ---------------------------------------------------------------- 8 · Takeaway
    "t1": "The bigger lesson is a pattern. Relax the hard problem into something cheap and classical. Fix "
          "whatever the relaxation is confident about. Hand only the small, uncertain core to the scarce "
          "and expensive solver, here a quantum computer. Then map the answer back.",
    "t2": "Let integer programming shrink the problem, and a few qubits are enough.",
}
