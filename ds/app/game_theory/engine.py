from __future__ import annotations

import itertools
from copy import deepcopy

import numpy as np
from scipy.optimize import minimize

from app.game_theory.pareto import pareto_frontier
from app.simulation.engine import SimulationEngine
from app.simulation.models import Scenario


class GameTheoryEngine:
    def __init__(self, simulation: SimulationEngine) -> None:
        self.simulation = simulation
        self.power_levels = [6.0, 12.0, 20.0, 30.0, 40.0]
        self.bandwidth_levels = [10.0, 25.0, 45.0, 70.0]
        self.channels = [1, 2, 3]

    def strategy_space(self) -> list[dict]:
        scenario = self.simulation.scenario
        powers = [p for p in self.power_levels if scenario.min_power <= p <= scenario.max_power]
        bandwidths = [b for b in self.bandwidth_levels if scenario.min_bandwidth <= b <= scenario.max_bandwidth]
        return [{"power": p, "bandwidth": b, "channel": c} for p, b, c in itertools.product(powers, bandwidths, self.channels)]

    def best_response(self, tower_id: int) -> dict:
        best = None
        for strategy in self.strategy_space():
            utility = self.simulation.evaluate_candidate(tower_id, **strategy)
            if best is None or utility > best["utility"]:
                best = {"tower_id": tower_id, "utility": utility, "strategy": strategy}
        return best or {"tower_id": tower_id, "utility": 0.0, "strategy": {}}

    def continuous_best_response(self, tower_id: int) -> dict:
        tower = self.simulation.get_tower(tower_id)
        scenario = self.simulation.scenario

        def objective(values: np.ndarray) -> float:
            power, bandwidth = values
            return -self.simulation.evaluate_candidate(tower_id, float(power), float(bandwidth), tower.channel)

        result = minimize(
            objective,
            x0=np.array([tower.power, tower.bandwidth]),
            bounds=[(scenario.min_power, scenario.max_power), (scenario.min_bandwidth, scenario.max_bandwidth)],
            method="L-BFGS-B",
        )
        power, bandwidth = result.x
        return {
            "tower_id": tower_id,
            "utility": float(-result.fun),
            "strategy": {"power": float(power), "bandwidth": float(bandwidth), "channel": tower.channel},
            "success": bool(result.success),
            "message": result.message,
        }

    def best_response_step(self) -> dict:
        current_total = sum(t.utility for t in self.simulation.scenario.towers)
        responses = [self.best_response(tower.id) for tower in self.simulation.scenario.towers]
        if self.simulation.scenario.cooperative:
            chosen = self._cooperative_choice(responses)
        else:
            chosen = max(
                responses,
                key=lambda response: response["utility"] - self.simulation.get_tower(response["tower_id"]).utility,
            )
        tower = self.simulation.get_tower(chosen["tower_id"])
        for key, value in chosen["strategy"].items():
            setattr(tower, key, value)
        self.simulation.iteration += 1
        state = self.simulation.evaluate()
        state["best_response"] = chosen
        state["nash"] = self.detect_nash()
        state["utility_delta"] = state["total_utility"] - current_total
        return state

    def _cooperative_choice(self, responses: list[dict]) -> dict:
        best = None
        for response in responses:
            scenario = self.simulation.clone_with_replaced_tower(response["tower_id"], **response["strategy"])
            engine = SimulationEngine(scenario)
            total = sum(t.utility for t in engine.scenario.towers)
            if best is None or total > best["system_utility"]:
                best = {**response, "system_utility": total}
        return best or responses[0]

    def detect_nash(self, tolerance: float = 1e-3) -> dict:
        deviations = []
        stable = True
        for tower in self.simulation.scenario.towers:
            response = self.best_response(tower.id)
            gain = response["utility"] - tower.utility
            deviations.append({"tower_id": tower.id, "gain": gain, "best_strategy": response["strategy"]})
            if gain > tolerance:
                stable = False
        return {"is_equilibrium": stable, "deviations": deviations, "tolerance": tolerance}

    def weighted_scalarization(self, num_weights: int = 5, strategies_per_tower: int = 3, max_profiles: int = 1500) -> dict:
        n_towers = len(self.simulation.scenario.towers)
        weight_vectors = self._weighted_sum_vectors(n_towers, num_weights)
        candidate_profiles = self._weighted_sum_candidate_profiles(strategies_per_tower, max_profiles)
        frontier_points = []
        seen_points: set[tuple] = set()

        for index, weights in enumerate(weight_vectors):
            best_profile = None
            best_weighted_utility = float("-inf")

            for profile in candidate_profiles:
                weighted_utility = sum(weight * utility for weight, utility in zip(weights, profile["utilities"]))
                if weighted_utility > best_weighted_utility:
                    best_weighted_utility = float(weighted_utility)
                    best_profile = profile

            if best_profile is None:
                continue

            dedupe_key = (
                tuple(round(value, 6) for value in best_profile["utilities"]),
                tuple(
                    (
                        tower_id,
                        round(strategy["power"], 6),
                        round(strategy["bandwidth"], 6),
                        strategy["channel"],
                    )
                    for tower_id, strategy in sorted(best_profile["strategy"].items())
                ),
            )
            if dedupe_key in seen_points:
                continue
            seen_points.add(dedupe_key)

            frontier_points.append(
                {
                    "label": f"W{index + 1}",
                    "strategy": {f"T{tower_id}": strategy for tower_id, strategy in best_profile["strategy"].items()},
                    "utilities": best_profile["utilities"],
                    "weighted_utility": best_weighted_utility,
                    "weights": weights,
                    "total_utility": sum(best_profile["utilities"]),
                    "efficient": True,
                }
            )

        pareto_points = pareto_frontier(frontier_points)
        efficient_by_label = {point.label: point.efficient for point in pareto_points}
        for point in frontier_points:
            point["efficient"] = efficient_by_label.get(point["label"], False)

        return {
            "frontier": frontier_points,
            "points": frontier_points,
            "efficient_count": sum(1 for point in frontier_points if point["efficient"]),
            "num_towers": n_towers,
            "num_weights": len(weight_vectors),
            "candidate_profiles": len(candidate_profiles),
            "method": "weighted_scalarization",
            "description": "Approximated Pareto frontier using weighted-sum profile optimization.",
        }

    def _weighted_sum_candidate_profiles(self, strategies_per_tower: int, max_profiles: int) -> list[dict]:
        towers = self.simulation.scenario.towers
        strategy_map = {
            tower.id: self.compact_strategy_set(tower.id, strategies_per_tower)
            for tower in towers
        }
        profiles = []
        for profile_index, combination in enumerate(itertools.product(*(strategy_map[tower.id] for tower in towers))):
            if profile_index >= max_profiles:
                break
            scenario: Scenario = deepcopy(self.simulation.scenario)
            strategy_by_tower = {}
            for tower_id, strategy in zip((tower.id for tower in towers), combination):
                tower = next(tower for tower in scenario.towers if tower.id == tower_id)
                tower.power = float(strategy["power"])
                tower.bandwidth = float(strategy["bandwidth"])
                tower.channel = int(strategy["channel"])
                strategy_by_tower[tower_id] = {
                    "label": strategy["label"],
                    "power": round(float(strategy["power"]), 3),
                    "bandwidth": round(float(strategy["bandwidth"]), 3),
                    "channel": int(strategy["channel"]),
                }
            engine = SimulationEngine(scenario)
            profiles.append(
                {
                    "strategy": strategy_by_tower,
                    "utilities": [float(tower.utility) for tower in engine.scenario.towers],
                }
            )
        return profiles

    def _weighted_sum_vectors(self, n_towers: int, num_weights: int) -> list[list[float]]:
        if n_towers <= 0:
            return []
        if n_towers == 1:
            return [[1.0]]
        if n_towers == 2:
            return [
                [alpha, 1 - alpha]
                for alpha in np.linspace(0, 1, num_weights)
            ]

        vectors: list[list[float]] = [[1 / n_towers for _ in range(n_towers)]]
        emphasis = np.linspace(0.55, 0.9, max(1, num_weights - 1))
        for index, share in enumerate(emphasis):
            target = index % n_towers
            remainder = (1 - share) / (n_towers - 1)
            weights = [remainder for _ in range(n_towers)]
            weights[target] = float(share)
            vectors.append(weights)
        return vectors[:num_weights]

    def run_until_convergence(self, max_iterations: int = 40, tolerance: float = 1e-3) -> dict:
        states = []
        for _ in range(max_iterations):
            state = self.best_response_step()
            states.append(state)
            if state["nash"]["is_equilibrium"] or abs(state["utility_delta"]) < tolerance:
                break
        return {"states": states, "final": self.simulation.evaluate(record=False), "nash": self.detect_nash(tolerance)}

    def pareto_analysis(self, samples: int = 120) -> dict:
        base = deepcopy(self.simulation.scenario)
        rng = np.random.default_rng(12)
        points = []
        for idx in range(samples):
            scenario = deepcopy(base)
            for tower in scenario.towers:
                tower.power = float(rng.uniform(scenario.min_power, scenario.max_power))
                tower.bandwidth = float(rng.uniform(scenario.min_bandwidth, scenario.max_bandwidth))
                tower.channel = int(rng.choice(self.channels))
            engine = SimulationEngine(scenario)
            utilities = [float(t.utility) for t in engine.scenario.towers]
            points.append(
                {
                    "label": f"S{idx + 1}",
                    "utilities": utilities,
                    "strategy": {f"T{t.id}": t.strategy for t in engine.scenario.towers},
                }
            )
        frontier = pareto_frontier(points)
        return {
            "points": [point.__dict__ for point in frontier],
            "efficient_count": sum(1 for point in frontier if point.efficient),
            "dimensions": len(base.towers),
        }

    def dominant_strategies(self, tower_ids: list[int] | None = None, strategies_per_tower: int = 4) -> dict:
        table = self.payoff_table(tower_ids, strategies_per_tower=strategies_per_tower)
        players = table["players"]
        results = []
        for tower_id in players:
            player = f"T{tower_id}"
            strategies = table["strategies"][player]
            dominant = []
            for strategy in strategies:
                dominates_all = True
                strictly_better_once = False
                relevant_profiles = [
                    profile for profile in table["profiles"] if profile["strategies"][player]["label"] == strategy["label"]
                ]
                for other_strategy in strategies:
                    if other_strategy["label"] == strategy["label"]:
                        continue
                    for profile in relevant_profiles:
                        opponents = {
                            key: value["label"]
                            for key, value in profile["strategies"].items()
                            if key != player
                        }
                        comparison = next(
                            candidate
                            for candidate in table["profiles"]
                            if candidate["strategies"][player]["label"] == other_strategy["label"]
                            and all(candidate["strategies"][opp]["label"] == label for opp, label in opponents.items())
                        )
                        current_utility = profile["utilities"][player]
                        comparison_utility = comparison["utilities"][player]
                        if current_utility < comparison_utility:
                            dominates_all = False
                            break
                        if current_utility > comparison_utility:
                            strictly_better_once = True
                    if not dominates_all:
                        break
                if dominates_all and strictly_better_once:
                    dominant.append(strategy)
            results.append({"tower_id": tower_id, "dominant_strategies": dominant})
        return {
            "players": players,
            "results": results,
            "message": "Dominant strategies are strategies that perform at least as well against every opponent profile and better against at least one.",
        }

    def compact_strategy_set(self, tower_id: int, limit: int = 4) -> list[dict]:
        tower = self.simulation.get_tower(tower_id)
        candidates = [
            {"label": "Current", "power": tower.power, "bandwidth": tower.bandwidth, "channel": tower.channel},
            {"label": "Low power", "power": self.simulation.scenario.min_power, "bandwidth": tower.bandwidth, "channel": tower.channel},
            {"label": "High power", "power": self.simulation.scenario.max_power, "bandwidth": tower.bandwidth, "channel": tower.channel},
            {"label": "Wide band", "power": tower.power, "bandwidth": self.simulation.scenario.max_bandwidth, "channel": tower.channel},
            {"label": "Alt channel", "power": tower.power, "bandwidth": tower.bandwidth, "channel": (tower.channel % 3) + 1},
        ]
        unique: list[dict] = []
        seen = set()
        for strategy in candidates:
            key = (round(strategy["power"], 6), round(strategy["bandwidth"], 6), strategy["channel"])
            if key not in seen:
                unique.append(strategy)
                seen.add(key)
        return unique[:limit]

    def payoff_table(self, tower_ids: list[int] | None = None, strategies_per_tower: int = 4, max_profiles: int = 256) -> dict:
        available = {tower.id for tower in self.simulation.scenario.towers}
        selected = tower_ids or [tower.id for tower in self.simulation.scenario.towers[:2]]
        selected = [tower_id for tower_id in selected if tower_id in available]
        if len(selected) < 2:
            return {"players": selected, "strategies": {}, "profiles": [], "message": "Select at least two valid towers."}
        if len(selected) > 4:
            selected = selected[:4]

        strategy_map = {tower_id: self.compact_strategy_set(tower_id, strategies_per_tower) for tower_id in selected}
        profiles = []
        for profile_index, combination in enumerate(itertools.product(*(strategy_map[tower_id] for tower_id in selected))):
            if profile_index >= max_profiles:
                break
            scenario: Scenario = deepcopy(self.simulation.scenario)
            for tower_id, strategy in zip(selected, combination):
                tower = next(tower for tower in scenario.towers if tower.id == tower_id)
                tower.power = float(strategy["power"])
                tower.bandwidth = float(strategy["bandwidth"])
                tower.channel = int(strategy["channel"])
            engine = SimulationEngine(scenario)
            utility_by_tower = {tower.id: float(tower.utility) for tower in engine.scenario.towers}
            profiles.append(
                {
                    "profile": profile_index + 1,
                    "strategies": {
                        f"T{tower_id}": {
                            "label": strategy["label"],
                            "power": round(float(strategy["power"]), 3),
                            "bandwidth": round(float(strategy["bandwidth"]), 3),
                            "channel": int(strategy["channel"]),
                        }
                        for tower_id, strategy in zip(selected, combination)
                    },
                    "utilities": {f"T{tower_id}": round(utility_by_tower[tower_id], 4) for tower_id in selected},
                    "system_utility": round(sum(utility_by_tower[tower_id] for tower_id in selected), 4),
                }
            )
        return {
            "players": selected,
            "strategies": {f"T{tower_id}": strategy_map[tower_id] for tower_id in selected},
            "profiles": profiles,
            "truncated": len(profiles) >= max_profiles,
            "message": "Normal-form payoff table over the selected tower subset.",
        }

    def payoff_matrix_two_player(self) -> dict:
        table = self.payoff_table([tower.id for tower in self.simulation.scenario.towers[:2]], strategies_per_tower=4)
        players = table["players"]
        if len(players) < 2:
            return {"players": [], "matrix": []}
        return self.payoff_matrix_for_pair(players[0], players[1], 4)

    def payoff_matrix_for_pair(self, row_tower_id: int, col_tower_id: int, strategies_per_tower: int = 4) -> dict:
        table = self.payoff_table([row_tower_id, col_tower_id], strategies_per_tower=strategies_per_tower)
        players = table["players"]
        if len(players) < 2:
            return {"players": players, "matrix": [], "message": "Select two valid towers."}
        row_strategies = table["strategies"][f"T{players[0]}"]
        col_strategies = table["strategies"][f"T{players[1]}"]
        matrix = []
        for row_index, row_strategy in enumerate(row_strategies):
            row = []
            for col_index, col_strategy in enumerate(col_strategies):
                match = next(
                    profile
                    for profile in table["profiles"]
                    if profile["strategies"][f"T{players[0]}"]["label"] == row_strategy["label"]
                    and profile["strategies"][f"T{players[1]}"]["label"] == col_strategy["label"]
                )
                row.append(
                    {
                        "row": row_index,
                        "col": col_index,
                        "row_utility": match["utilities"][f"T{players[0]}"],
                        "col_utility": match["utilities"][f"T{players[1]}"],
                        "system_utility": match["system_utility"],
                    }
                )
            matrix.append(row)
        return {"players": players, "strategies": table["strategies"], "matrix": matrix, "profiles": table["profiles"]}

    def nash_matrix_search(
        self,
        row_tower_id: int,
        col_tower_id: int,
        strategies_per_tower: int = 4,
        max_steps: int = 12,
    ) -> dict:
        matrix = self.payoff_matrix_for_pair(row_tower_id, col_tower_id, strategies_per_tower)
        if not matrix["matrix"]:
            return {**matrix, "trace": [], "nash_cells": []}

        rows = len(matrix["matrix"])
        cols = len(matrix["matrix"][0])

        best_rows_by_col = []
        for col in range(cols):
            best_value = max(matrix["matrix"][row][col]["row_utility"] for row in range(rows))
            best_rows_by_col.append(
                [row for row in range(rows) if abs(matrix["matrix"][row][col]["row_utility"] - best_value) <= 1e-6]
            )

        best_cols_by_row = []
        for row in range(rows):
            best_value = max(matrix["matrix"][row][col]["col_utility"] for col in range(cols))
            best_cols_by_row.append(
                [col for col in range(cols) if abs(matrix["matrix"][row][col]["col_utility"] - best_value) <= 1e-6]
            )

        nash_cells = [
            {"row": row, "col": col}
            for row in range(rows)
            for col in range(cols)
            if row in best_rows_by_col[col] and col in best_cols_by_row[row]
        ]

        row = 0
        col = 0
        trace = [
            {
                "step": 0,
                "row": row,
                "col": col,
                "actor": "start",
                "event": "start",
                "description": "Initial strategy profile",
                "utilities": matrix["matrix"][row][col],
            }
        ]
        decision_step = 0
        seen_decisions = {(row, col, "start")}
        for turn in range(1, max_steps + 1):
            if turn % 2 == 1:
                actor = f"T{matrix['players'][0]}"
                best_row = row
                best_value = float("-inf")
                for candidate_row in range(rows):
                    decision_step += 1
                    candidate_value = matrix["matrix"][candidate_row][col]["row_utility"]
                    if candidate_value > best_value:
                        best_value = candidate_value
                        best_row = candidate_row
                    trace.append(
                        {
                            "step": decision_step,
                            "row": candidate_row,
                            "col": col,
                            "actor": actor,
                            "event": "scan",
                            "description": (
                                f"{actor} inspects R{candidate_row + 1}, C{col + 1}: "
                                f"payoff {candidate_value:.2f}; current best row is R{best_row + 1}"
                            ),
                            "utilities": matrix["matrix"][candidate_row][col],
                            "candidate_best": {"row": best_row, "col": col},
                        }
                    )
                moved = best_row != row
                row = best_row
                decision_step += 1
                description = f"{actor} selects R{row + 1} as its best response to C{col + 1}"
                event = "choose"
            else:
                actor = f"T{matrix['players'][1]}"
                best_col = col
                best_value = float("-inf")
                for candidate_col in range(cols):
                    decision_step += 1
                    candidate_value = matrix["matrix"][row][candidate_col]["col_utility"]
                    if candidate_value > best_value:
                        best_value = candidate_value
                        best_col = candidate_col
                    trace.append(
                        {
                            "step": decision_step,
                            "row": row,
                            "col": candidate_col,
                            "actor": actor,
                            "event": "scan",
                            "description": (
                                f"{actor} inspects R{row + 1}, C{candidate_col + 1}: "
                                f"payoff {candidate_value:.2f}; current best column is C{best_col + 1}"
                            ),
                            "utilities": matrix["matrix"][row][candidate_col],
                            "candidate_best": {"row": row, "col": best_col},
                        }
                    )
                moved = best_col != col
                col = best_col
                decision_step += 1
                description = f"{actor} selects C{col + 1} as its best response to R{row + 1}"
                event = "choose"

            trace.append(
                {
                    "step": decision_step,
                    "row": row,
                    "col": col,
                    "actor": actor,
                    "event": event,
                    "description": description,
                    "moved": moved,
                    "utilities": matrix["matrix"][row][col],
                    "is_nash": any(cell["row"] == row and cell["col"] == col for cell in nash_cells),
                }
            )
            key = (row, col, actor)
            if trace[-1]["is_nash"] or key in seen_decisions:
                break
            seen_decisions.add(key)

        return {
            **matrix,
            "best_rows_by_col": best_rows_by_col,
            "best_cols_by_row": best_cols_by_row,
            "nash_cells": nash_cells,
            "trace": trace,
            "message": "Step-by-step best-response search over a two-player payoff matrix.",
        }

    def pareto_matrix_search(
        self,
        row_tower_id: int,
        col_tower_id: int,
        strategies_per_tower: int = 4,
    ) -> dict:
        matrix = self.payoff_matrix_for_pair(row_tower_id, col_tower_id, strategies_per_tower)
        if not matrix["matrix"]:
            return {**matrix, "trace": [], "pareto_cells": [], "dominated_cells": []}

        cells = [cell for row in matrix["matrix"] for cell in row]
        dominated: set[tuple[int, int]] = set()
        dominators: dict[tuple[int, int], tuple[int, int]] = {}
        trace = []
        step = 0

        for candidate in cells:
            candidate_key = (candidate["row"], candidate["col"])
            if candidate_key in dominated:
                continue
            for challenger in cells:
                challenger_key = (challenger["row"], challenger["col"])
                if candidate_key == challenger_key:
                    continue
                weakly_better = (
                    challenger["row_utility"] >= candidate["row_utility"]
                    and challenger["col_utility"] >= candidate["col_utility"]
                )
                strictly_better = (
                    challenger["row_utility"] > candidate["row_utility"]
                    or challenger["col_utility"] > candidate["col_utility"]
                )
                is_dominated = weakly_better and strictly_better
                step += 1
                trace.append(
                    {
                        "step": step,
                        "row": candidate["row"],
                        "col": candidate["col"],
                        "compare_row": challenger["row"],
                        "compare_col": challenger["col"],
                        "event": "compare",
                        "description": (
                            f"Compare R{candidate['row'] + 1}, C{candidate['col'] + 1} "
                            f"against R{challenger['row'] + 1}, C{challenger['col'] + 1}"
                        ),
                        "candidate": candidate,
                        "challenger": challenger,
                        "dominated": is_dominated,
                    }
                )
                if is_dominated:
                    dominated.add(candidate_key)
                    dominators[candidate_key] = challenger_key
                    trace.append(
                        {
                            "step": step,
                            "row": candidate["row"],
                            "col": candidate["col"],
                            "compare_row": challenger["row"],
                            "compare_col": challenger["col"],
                            "event": "dominated",
                            "description": (
                                f"R{candidate['row'] + 1}, C{candidate['col'] + 1} is dominated by "
                                f"R{challenger['row'] + 1}, C{challenger['col'] + 1}"
                            ),
                            "candidate": candidate,
                            "challenger": challenger,
                            "dominated": True,
                        }
                    )
                    break

        pareto_cells = [
            {"row": cell["row"], "col": cell["col"]}
            for cell in cells
            if (cell["row"], cell["col"]) not in dominated
        ]
        dominated_cells = [
            {
                "row": row,
                "col": col,
                "dominated_by": {"row": dominators[(row, col)][0], "col": dominators[(row, col)][1]},
            }
            for row, col in sorted(dominated)
        ]
        if not trace:
            trace.append(
                {
                    "step": 0,
                    "row": 0,
                    "col": 0,
                    "event": "complete",
                    "description": "Pareto matrix has no comparisons to evaluate.",
                }
            )
        return {
            **matrix,
            "pareto_cells": pareto_cells,
            "dominated_cells": dominated_cells,
            "trace": trace,
            "message": "Step-by-step Pareto dominance search over a two-player payoff matrix.",
        }
