from __future__ import annotations

import sympy as sp


def symbolic_derivation() -> dict[str, str]:
    alpha, beta, gamma, B, P_i, G_i, I_i, N, E_i = sp.symbols("alpha beta gamma B P_i G_i I_i N E_i", positive=True)
    sinr = (P_i * G_i) / (I_i + N)
    capacity = B * sp.log(1 + sinr, 2)
    utility = alpha * capacity - beta * I_i - gamma * E_i
    d_u_d_p = sp.diff(utility, P_i)
    d_u_d_i = sp.diff(utility, I_i)
    return {
        "sinr": sp.latex(sinr),
        "capacity": sp.latex(capacity),
        "utility": sp.latex(utility),
        "du_dp": sp.latex(sp.simplify(d_u_d_p)),
        "du_di": sp.latex(sp.simplify(d_u_d_i)),
    }


THEORY_PAGES: dict[str, str] = {
    "game_setup": """
# Game Setup

The simulator is a finite strategic game:

\\[
G = \\left(N, \\{S_i\\}_{i \\in N}, \\{U_i\\}_{i \\in N}\\right)
\\]

where \\(N = \\{1,2,\\ldots,n\\}\\) is the set of towers. Tower \\(i\\) chooses a
strategy from its feasible set \\(S_i\\):

\\[
s_i = (P_i, B_i, f_i)
\\]

with transmission power \\(P_i\\), bandwidth allocation \\(B_i\\), and channel
class \\(f_i\\). A full network profile is:

\\[
s = (s_1,s_2,\\ldots,s_n)
\\]

The notation \\(s_{-i}\\) means every tower's strategy except tower \\(i\\)'s:

\\[
s_{-i} = (s_1,\\ldots,s_{i-1},s_{i+1},\\ldots,s_n)
\\]
""",
    "payoff": """
# Payoff Matrix

For a selected group of towers, the app builds a normal-form payoff table by
enumerating compact strategy sets:

\\[
S = S_1 \\times S_2 \\times \\cdots \\times S_m
\\]

For every profile \\(s \\in S\\), the simulator recomputes SINR, capacity,
interference, energy, and utility:

\\[
u(s) = \\left(U_1(s),U_2(s),\\ldots,U_m(s)\\right)
\\]

```algorithm
select towers T
select compact strategy set S_i for each tower
for every strategy profile s in product(S_i):
  evaluate SINR, capacity, interference, and energy
  compute the payoff vector u(s)
display the normal-form payoff table
```
""",
    "dominant": """
# Dominant Strategies

A strategy \\(a_i\\) weakly dominates another strategy \\(b_i\\) for player
\\(i\\) when it performs at least as well against every opponent profile:

\\[
U_i(a_i,s_{-i}) \\ge U_i(b_i,s_{-i})
\\quad \\forall s_{-i} \\in S_{-i}
\\]

It is marked dominant only when the inequality is strict for at least one
opponent profile:

\\[
\\exists s_{-i} \\in S_{-i}:
U_i(a_i,s_{-i}) > U_i(b_i,s_{-i})
\\]

```algorithm
for each tower i:
  for each candidate strategy a_i:
    compare a_i with every alternative b_i
    under every opponent profile s_-i
    mark a_i dominant if it is never worse
    and is strictly better at least once
```

Dominant strategies are rare in interference games. When none exist, Nash and
Pareto analysis provide more useful structure.
""",
    "complete": """
# Game Setup

The simulator defines a strategic game:

\\[
G = \\left(N, \\{S_i\\}_{i \\in N}, \\{U_i\\}_{i \\in N}\\right)
\\]

where:

- `N` is the set of 5G towers.
- `S_i` is tower `i`'s strategy set.
- `U_i` is tower `i`'s gain function.

Each tower is a player:

\\[
i \\in N = \\{1,2,\\ldots,n\\}
\\]

Each strategy is:

\\[
s_i = (P_i, B_i, f_i)
\\]

where `P_i` is transmission power, `B_i` is bandwidth allocation, and `f_i`
is the selected channel/frequency class. A full network profile is:

\\[
s = (s_1,s_2,\\ldots,s_n)
\\]

and the other players' strategies are written:

\\[
s_{-i} = (s_1,\\ldots,s_{i-1},s_{i+1},\\ldots,s_n)
\\]

# Gain Function

The gain or utility of tower `i` is:

\\[
U_i(s_i,s_{-i}) = \\alpha C_i - \\beta I_i - \\gamma E_i
\\]

The terms are:

- `C_i`: capacity reward.
- `I_i`: interference penalty.
- `E_i`: energy consumption penalty.
- `alpha, beta, gamma`: weights controlling the optimization objective.

Capacity is based on Shannon capacity:

\\[
C_i = B_i \\log_2(1 + \\operatorname{SINR}_i)
\\]

The SINR model is:

\\[
\\operatorname{SINR}_i =
\\frac{P_iG_i}{\\sum_{j \\ne i} P_jG_{ji} + N_0}
\\]

The logarithm appears because capacity has diminishing returns with respect to
signal quality. Interference is penalized because high power can damage nearby
towers. Energy is penalized because practical 5G deployments must balance
throughput with operating cost.

# Algorithm: Payoff Matrix Construction

```algorithm
select towers T
select compact strategy set S_i for each tower
for every strategy profile s in product(S_i):
  compute SINR, capacity, interference, energy
  compute utility vector [U_1(s), ..., U_n(s)]
display the normal-form payoff table
```

# Algorithm: Nash Equilibrium Search

The app uses best-response dynamics over the selected payoff matrix.

\\[
s_i^* \\in \\arg\\max_{s_i \\in S_i} U_i(s_i,s_{-i})
\\]

```algorithm
start at an initial matrix cell
repeat:
  player 1 scans every row in the current column
  player 1 selects the row with maximum payoff
  player 2 scans every column in the current row
  player 2 selects the column with maximum payoff
until the cell is a mutual best response or the search limit is reached
```

A cell is a Nash equilibrium when the row player is best-responding to the
column player's strategy and the column player is best-responding to the row
player's strategy.

\\[
U_i(s_i^*,s_{-i}^*) \\ge U_i(s_i,s_{-i}^*)
\\quad \\forall s_i \\in S_i,\\ \\forall i \\in N
\\]

# Algorithm: Pareto Frontier

For two cells with utility vectors \\(u\\) and \\(v\\), \\(v\\) dominates \\(u\\)
when:

\\[
v_k \\ge u_k\\ \\forall k \\in N
\\quad \\text{and} \\quad
\\exists m \\in N: v_m > u_m
\\]

```algorithm
sample candidate strategy profiles
compute every profile's utility vector
for each vector u:
  mark u dominated if another vector v is >= u in all components
  and > u in at least one component
keep all non-dominated vectors
```

The remaining profiles form the sampled Pareto frontier.

# Algorithm: Dominant Strategies

Strategy \\(a_i\\) dominates \\(b_i\\) for player \\(i\\) when:

\\[
U_i(a_i,s_{-i}) \\ge U_i(b_i,s_{-i})
\\quad \\forall s_{-i} \\in S_{-i}
\\]

with strict improvement for at least one opponent profile.

```algorithm
for each player i:
  for each strategy a in S_i:
    compare a against every other strategy b in S_i
    under every opponent strategy profile s_-i
    if U_i(a, s_-i) >= U_i(b, s_-i) always
    and strictly greater at least once:
      mark a dominant
```

A dominant strategy is strong because it does not depend on what the other
towers choose. Many interference games have no dominant strategy, which is why
Nash and Pareto analysis are useful.
""",
    "overview": """
# 5G Tower Network Optimization as a Strategic Game

Each tower is modeled as a player. A strategy is the tuple
\\((P_i, B_i, f_i)\\). The simulator evaluates
each tower's reward from useful capacity and subtracts penalties for
interference and energy consumption.

The central utility model is:

\\[
U_i(s_i,s_{-i}) = \\alpha C_i - \\beta I_i - \\gamma E_i
\\]

where \\(s_{-i}\\) denotes the strategies selected by every other tower.
""",
    "metrics": """
# Network Performance Metrics

The simulator tracks four key metrics that describe the state of the 5G network at any moment:

## Total Utility

\\[
U_{total} = \\sum_{i=1}^{n} U_i(s_i, s_{-i})
\\]

**What it means**: The sum of all towers' utility values represents the aggregate benefit of the entire network configuration. It balances three competing objectives:

- **Capacity Reward** (\\(\\alpha C_i\\)): Towers are rewarded for delivering data capacity to users.
- **Interference Penalty** (\\(-\\beta I_i\\)): The network is penalized when high-power strategies create harmful interference.
- **Energy Penalty** (\\(-\\gamma E_i\\)): Operating cost and sustainability constraints penalize excessive power consumption.

A high total utility indicates an efficient network configuration. However, high total utility does **not** guarantee fair allocation: one tower might achieve very high utility at the expense of others.

**Strategic Interpretation**: In a **cooperative game**, players coordinate to maximize total utility. In a **non-cooperative game**, each tower pursues its own utility, which often results in lower total utility due to the tragedy of the commons.

## Coverage Ratio

\\[
C_{coverage} = \\frac{\\text{# users with connected tower}}{\\text{total # users}} \\times 100\\%
\\]

**What it means**: The fraction of users that are successfully connected to at least one tower. A user is "covered" if:
- At least one tower's signal reaches the user's location, AND
- The user's demand can be at least partially satisfied.

**Why it matters**:
- Coverage is a basic service quality metric. Uncovered users experience zero service.
- In practice, operators aim for high coverage (typically 95%+) before optimizing other metrics.
- Low coverage may indicate:
  - Network is underdimensioned (too few towers or low power)
  - Towers are poorly positioned (gaps in geographical coverage)
  - Interference is severe (users "see" towers but links are too noisy)

**Trade-offs**: Increasing coverage often requires higher power (increases interference and energy cost) or more bandwidth (reduces efficiency). The simulator allows you to explore these trade-offs.

## Mean Interference

\\[
I_{mean} = \\frac{1}{n} \\sum_{i=1}^{n} I_i
\\]

where \\(I_i\\) is tower \\(i\\)'s total interference from other towers' transmissions:

\\[
I_i = \\sum_{j \\ne i} P_j G_{ji}
\\]

**What it means**: The average amount of harmful interference experienced by each tower. High interference degrades link quality and reduces capacity.

**Why it matters**:
- Interference is a fundamental constraint in wireless systems: higher power always helps one tower but hurts others.
- This creates a **strategic tension**: individual incentives (increase power for better coverage) conflict with collective welfare (reduced total capacity).
- Mean interference quantifies the severity of this conflict.

**How to interpret values**:
- **Low mean interference** (< 0.01): Towers are well-coordinated; they avoid interfering with each other.
- **High mean interference** (> 0.1): Network is congested; towers are fighting for spectrum.
- Equilibrium analysis often reveals whether the game stabilizes at high or low interference.

**Cooperative vs. Non-cooperative**:
- **Non-cooperative networks** often have high interference due to selfish power increases.
- **Cooperative networks** can negotiate lower power levels, reducing interference and improving total utility.

## Mode: Cooperative vs. Non-Cooperative

The simulator supports two **game-theoretic modes**:

### Non-Cooperative Game

Each tower independently seeks to maximize its own utility **without coordination**:

\\[
\\max_{s_i \\in S_i} U_i(s_i, s_{-i}) \\quad \\text{for each tower } i
\\]

**Characteristics**:
- No communication or agreements between towers.
- Each tower treats others' strategies as fixed when making decisions.
- Best-response dynamics often lead to a Nash equilibrium.
- Individual incentives may not align with system-wide welfare.
- **Common outcome**: Higher interference and lower total utility than cooperation.

**Example**: Two towers independently increase power to improve coverage. Each causes interference to the other, but neither can unilaterally benefit by reducing power.

### Cooperative Game

Towers **coordinate** to maximize the aggregate system utility:

\\[
\\max_{s \\in S_1 \\times \\cdots \\times S_n} \\sum_{i=1}^{n} U_i(s)
\\]

**Characteristics**:
- Towers communicate and agree on a joint strategy.
- Decisions consider the impact on all towers, not just self-interest.
- Can achieve higher total utility than non-cooperative equilibria.
- Often unfair: some towers may sacrifice utility for the greater good.
- Requires trusted coordination infrastructure (e.g., network control plane).

**Example**: Towers negotiate to reduce power collectively, lowering interference while maintaining adequate coverage for all.

### When to Use Each Mode

- **Non-cooperative**: Models competing carriers, unregulated spectrum sharing, or adversarial network segments.
- **Cooperative**: Models coordinated 5G RAN (Radio Access Network) controlled by a single operator.

In practice, many real 5G networks are **partially cooperative**: operators control multiple towers but compete with other carriers on shared spectrum.

## Synthesis

These four metrics together provide a **holistic view** of network efficiency:

| Metric | Interpretation |
|--------|-----------------|
| **Total Utility** | System-wide efficiency and balance |
| **Coverage** | Service availability to users |
| **Mean Interference** | Level of strategic conflict |
| **Mode** | Coordination level between towers |

**Good network operation** typically means:
- High coverage (most users are served)
- High total utility (network is efficient)
- Low mean interference (towers are not fighting)
- Sustainable mode choice (cooperative if possible, robust if non-cooperative)

Use the simulator to explore how strategic choices (power, bandwidth, channel) impact these metrics under different modes.
""",
    "utility": """
# Utility, SINR, and Shannon Capacity

The capacity term uses Shannon's theorem:

\\[
C_i = B_i\\log_2\\left(1 + \\operatorname{SINR}_i\\right)
\\]

and the signal-to-interference-plus-noise ratio is:

\\[
\\operatorname{SINR}_i =
\\frac{P_iG_i}{\\sum_{j \\ne i} P_jG_{ji} + N_0}
\\]

The resulting utility is:

\\[
U_i = \\alpha B_i\\log_2\\left(1 + \\operatorname{SINR}_i\\right)
- \\beta I_i - \\gamma E_i
\\]

The logarithm matters because wireless capacity has diminishing returns:
doubling power does not double throughput once the link is already strong.
Interference is penalized because one tower's high-power strategy can degrade
neighboring towers. Energy is penalized because dense 5G deployments are
constrained by operating cost, thermal load, and sustainability goals.
""",
    "nash": """
# Nash Equilibrium

A pure-strategy Nash equilibrium occurs when no tower can improve its own
utility by unilaterally changing its strategy.

Pseudo-code:

```text
repeat
  for each tower i:
    enumerate feasible strategies s_i
    compute U_i(s_i, s_-i)
    choose the best response
  update the selected tower
until no unilateral improvement remains
```

The convergence plot shows whether repeated best responses settle into a
stable profile or keep oscillating. Oscillation is common in interference games
when players compete aggressively for the same spectrum.
""",
    "nash_algorithm": """
# Algorithm: Finding a Nash Equilibrium

The simulator uses discretized best-response dynamics. Each tower temporarily
holds all other tower strategies fixed, searches its feasible strategy set, and
selects the action that maximizes its own utility.

```text
input: current profile s, feasible strategy sets S_i
repeat until stable or iteration limit:
  for every tower i:
    best_i = argmax over x in S_i of U_i(x, s_-i)
    gain_i = U_i(best_i, s_-i) - U_i(s_i, s_-i)
  choose the tower with the largest positive gain
  update that tower to its best response
  recompute SINR, interference, capacity, and utility
return stable if every gain_i <= tolerance
```

The final state is Nash-stable with respect to the sampled strategy set when no
single tower can improve by changing power, bandwidth, or channel alone.
""",
    "pareto": """
# Pareto Optimality

A state is Pareto efficient if no other sampled state makes at least one tower
better off without making another tower worse off.

Algorithm:

```text
for every candidate utility vector u:
  dominated = false
  for every other utility vector v:
    if v is at least as good in every component and better in one:
      dominated = true
  keep u if not dominated
```

The Pareto frontier highlights tradeoffs between individual utility and system
efficiency. Non-cooperative equilibria may be stable but not Pareto efficient.
""",
    "pareto_algorithm": """
# Algorithm: Finding Pareto-Efficient States

The Pareto routine samples candidate strategy profiles, computes the utility
vector for every tower, and removes dominated profiles.

```text
input: candidate profiles S
for each profile s in S:
  evaluate u(s) = [U_1(s), U_2(s), ..., U_n(s)]
for each utility vector u:
  dominated = false
  for each utility vector v:
    if v_i >= u_i for every tower i and v_k > u_k for some tower k:
      dominated = true
  keep u if dominated is false
return all kept vectors as the Pareto frontier
```

A Pareto-efficient state is not automatically fair or stable. It only means the
sampled set contains no other profile that improves one tower without harming
another.
""",
    "manual": """
# User Manual

1. Use the Simulation tab to inspect towers, users, coverage radii, and links.
2. Drag a tower to change topology and immediately recompute interference.
3. Select a tower and edit power, bandwidth, channel, or radius.
4. Use Step to run one best-response update. Use Converge to search for a
   stable Nash-like state.
5. Open Analytics to inspect utility histories, interference trends, heatmaps,
   and Pareto samples.
6. Save named scenarios to SQLite and load them later from the same panel.

Interpretation:

- High utility means a tower is providing capacity with tolerable interference
  and energy use.
- High SINR means the useful signal dominates noise and interference.
- Pareto-efficient samples show tradeoffs where improving one tower usually
  costs another tower.
""",
    "weighted_scalarization": """
# Algorithm: Weighted Sum Scalarization for Pareto Optimality

Weighted sum scalarization converts a multi-objective optimization problem into
a single-objective problem by assigning weights to each objective. By varying
the weights, the algorithm traces out the Pareto frontier.

## Background

Pareto efficiency requires finding solutions where no objective can improve
without degrading another. For \\(n\\) towers with utility functions
\\(U_1, U_2, \\ldots, U_n\\), the goal is to identify the set of strategies
where no tower can be made better off without harming another.

## Algorithm Description

```text
input: strategy space S, utility functions {U_i}_{i in N}, weight sets W
for each weight vector w = (w_1, ..., w_n) in W:
  solve single-objective problem:
    s* = argmax over s in S of: sum_i w_i * U_i(s)
  compute utility vector u(s*) = [U_1(s*), ..., U_n(s*)]
  if u(s*) is not dominated and not already in frontier:
    add u(s*) to Pareto frontier
return Pareto frontier approximation
```

## Detailed Steps

1. **Define Weights**: Generate a set of weight vectors \\(w = (w_1, \\ldots, w_n)\\)
   where \\(w_i \\ge 0\\) and typically \\(\\sum_i w_i = 1\\).

2. **Optimize Weighted Sum**: For each weight vector, solve:

   \\[
   s^*(w) = \\arg\\max_{s \\in S} \\sum_{i=1}^{n} w_i U_i(s)
   \\]

3. **Evaluate Utilities**: Compute the utility vector at the optimum:

   \\[
   u(s^*(w)) = \\left(U_1(s^*(w)), U_2(s^*(w)), \\ldots, U_n(s^*(w))\\right)
   \\]

4. **Check Pareto Efficiency**: Test whether \\(u(s^*(w))\\) is dominated by any
   previously discovered point. If not, add it to the frontier.

5. **Repeat**: Continue with different weight vectors to explore the frontier.

## Advantages

- **Intuitive**: Reflects the idea that decision-makers trade off competing goals.
- **Flexible**: Weights can encode priorities (e.g., favor tower 1's utility over tower 2).
- **Efficient**: Standard optimization can be applied to the scalarized problem.
- **Coverage**: Dense grids of weights approximate the true Pareto frontier well.

## Disadvantages

- **Non-Convex Gaps**: Cannot discover equilibria in non-convex parts of the
  Pareto frontier.
- **Weight Selection**: No automatic method to choose weight vectors; uniform
  grids may miss important regions.
- **Approximation**: The result depends on weight granularity.

## Mathematical Property

**Theorem**: If \\(w_i > 0\\) for all \\(i\\), then any solution to the weighted
sum problem is Pareto efficient.

*Proof Sketch*: Suppose \\(s^*\\) solves the weighted sum and another strategy
\\(s'\\) Pareto-dominates it (i.e., \\(U_i(s') \\ge U_i(s^*)\\) for all \\(i\\)
and \\(U_j(s') > U_j(s^*)\\) for some \\(j\\)). Then:

\\[
\\sum_i w_i U_i(s') > \\sum_i w_i U_i(s^*)
\\]

contradicting the optimality of \\(s^*\\).

## Application to 5G Networks

Weighted sum scalarization allows network operators to explore the Pareto
frontier by assigning priorities: higher weights to interference-sensitive
towers, lower weights to energy-constrained towers, etc. This reveals which
configurations balance competing operational objectives.

## Pseudocode Implementation

```python
def weighted_scalarization(towers, strategies, weights_list):
    frontier = []
    for weights in weights_list:
        objective = lambda s: sum(weights[i] * compute_utility(towers[i], s)
                                  for i in range(len(towers)))
        s_optimal = optimize(objective, strategies)
        u_optimal = [compute_utility(towers[i], s_optimal) 
                     for i in range(len(towers))]
        
        if not is_dominated(u_optimal, frontier):
            frontier.append((s_optimal, u_optimal))
    
    return frontier
```
""",
}


def get_page(page: str) -> str:
    return THEORY_PAGES.get(page, THEORY_PAGES["overview"])
