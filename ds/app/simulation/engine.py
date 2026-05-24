from __future__ import annotations

import math
import random
from copy import deepcopy
from dataclasses import replace

import networkx as nx
import numpy as np

from .models import Scenario, Tower, UserDevice


class SimulationEngine:
    """Computes radio metrics, assignments, utilities, and topology state."""

    def __init__(self, scenario: Scenario | None = None) -> None:
        self.scenario = scenario or self.random_scenario()
        self.iteration = 0
        self.history: list[dict] = []
        self.evaluate()

    @staticmethod
    def random_scenario(
        towers: int = 6,
        users: int = 42,
        width: float = 1000,
        height: float = 680,
        seed: int | None = 7,
    ) -> Scenario:
        rng = random.Random(seed)
        scenario = Scenario(name="Random 5G Strategic Game", map_width=width, map_height=height)
        for idx in range(towers):
            scenario.towers.append(
                Tower(
                    id=idx + 1,
                    x=rng.uniform(90, width - 90),
                    y=rng.uniform(80, height - 80),
                    power=rng.uniform(10, 28),
                    bandwidth=rng.uniform(15, 55),
                    channel=rng.choice([1, 2, 3]),
                    radius=rng.uniform(135, 230),
                )
            )
        for idx in range(users):
            scenario.users.append(
                UserDevice(
                    id=idx + 1,
                    x=rng.uniform(20, width - 20),
                    y=rng.uniform(20, height - 20),
                    demand_mbps=rng.uniform(8, 55),
                )
            )
        return scenario

    def set_scenario(self, scenario: Scenario) -> dict:
        self.scenario = scenario
        self.iteration = 0
        self.history = []
        return self.evaluate()

    def update_tower(self, tower_id: int, **changes: float | int) -> dict:
        tower = self.get_tower(tower_id)
        for key, value in changes.items():
            if key != "radius" and hasattr(tower, key) and value is not None:
                setattr(tower, key, value)
        return self.evaluate()

    def get_tower(self, tower_id: int) -> Tower:
        return next(tower for tower in self.scenario.towers if tower.id == tower_id)

    def channel_overlap(self, a: Tower, b: Tower) -> float:
        if a.channel == b.channel:
            return 1.0
        return 0.35 if abs(a.channel - b.channel) == 1 else 0.12

    @staticmethod
    def distance(a: Tower | UserDevice, b: Tower | UserDevice) -> float:
        return float(math.hypot(a.x - b.x, a.y - b.y))

    def gain(self, tower: Tower, x: float | None = None, y: float | None = None) -> float:
        px = tower.x if x is None else x
        py = tower.y if y is None else y
        d = math.hypot(tower.x - px, tower.y - py) + 1.0
        return 1.0 / (d**2.15)

    def received_power_at(self, tower: Tower, user: UserDevice) -> float:
        d = self.distance(tower, user) + 1.0
        return tower.power / (d**2.15)

    def coverage_radius_for(self, tower: Tower) -> float:
        scenario = self.scenario
        power_span = max(scenario.max_power - scenario.min_power, 1.0)
        bandwidth_span = max(scenario.max_bandwidth - scenario.min_bandwidth, 1.0)
        power_score = (tower.power - scenario.min_power) / power_span
        bandwidth_score = (tower.bandwidth - scenario.min_bandwidth) / bandwidth_span
        power_score = max(0.0, min(power_score, 1.0))
        bandwidth_score = max(0.0, min(bandwidth_score, 1.0))
        channel_factor = {1: 1.08, 2: 1.0, 3: 0.92}.get(int(tower.channel), 1.0)
        parameter_score = 0.72 * math.sqrt(power_score) + 0.28 * math.sqrt(bandwidth_score)
        return max(60.0, min(320.0, (70.0 + 220.0 * parameter_score) * channel_factor))

    def update_coverage_radii(self) -> None:
        for tower in self.scenario.towers:
            tower.radius = self.coverage_radius_for(tower)

    def assign_users(self) -> None:
        for tower in self.scenario.towers:
            tower.connected_users.clear()
        for user in self.scenario.users:
            user.distance_to_tower = None
            user.received_power = 0.0
            user.allocated_capacity = 0.0
            user.demand_satisfaction = 0.0
            user.tower_sinr = 0.0
            user.tower_interference = 0.0
            user.link_quality = "Disconnected"
            candidates = [
                (self.received_power_at(tower, user), tower)
                for tower in self.scenario.towers
                if self.distance(tower, user) <= tower.radius
            ]
            if not candidates:
                user.connected_tower = None
                continue
            _, best = max(candidates, key=lambda item: item[0])
            user.connected_tower = best.id
            best.connected_users.append(user.id)

    def evaluate_user_links(self) -> None:
        towers_by_id = {tower.id: tower for tower in self.scenario.towers}
        for user in self.scenario.users:
            if user.connected_tower is None:
                continue
            tower = towers_by_id.get(user.connected_tower)
            if tower is None:
                user.connected_tower = None
                continue
            served = max(len(tower.connected_users), 1)
            user.distance_to_tower = self.distance(tower, user)
            user.received_power = self.received_power_at(tower, user)
            user.allocated_capacity = tower.capacity / served
            user.demand_satisfaction = min(user.allocated_capacity / max(user.demand_mbps, 0.001), 1.0)
            user.tower_sinr = tower.sinr
            user.tower_interference = tower.interference
            if user.demand_satisfaction >= 0.95 and tower.sinr >= 1.0:
                user.link_quality = "Excellent"
            elif user.demand_satisfaction >= 0.75 and tower.sinr >= 0.35:
                user.link_quality = "Good"
            elif user.demand_satisfaction >= 0.45:
                user.link_quality = "Constrained"
            else:
                user.link_quality = "Poor"

    def tower_interference(self, tower: Tower) -> float:
        total = 0.0
        for other in self.scenario.towers:
            if other.id == tower.id:
                continue
            d = self.distance(tower, other) + 1.0
            overlap = self.channel_overlap(tower, other)
            spatial = max(0.0, (tower.radius + other.radius - d) / max(tower.radius + other.radius, 1.0))
            total += self.scenario.interference_coefficient * overlap * spatial * other.power / (d**1.4)
        return total

    def evaluate_tower(self, tower: Tower) -> None:
        served = len(tower.connected_users)
        demand_factor = 1.0 + min(served, 30) / 10.0
        signal = tower.power * max(0.001, 1.0 / max(tower.radius, 1.0))
        tower.interference = self.tower_interference(tower)
        tower.sinr = signal / (tower.interference + self.scenario.noise)
        shannon_capacity = tower.bandwidth * math.log2(1.0 + max(tower.sinr, 0.0))
        tower.capacity = shannon_capacity * demand_factor
        tower.energy = 0.18 * tower.power**1.35 + 0.015 * tower.bandwidth
        tower.utility = (
            self.scenario.alpha * tower.capacity
            - self.scenario.beta * tower.interference * 100.0
            - self.scenario.gamma * tower.energy
        )

    def evaluate(self, record: bool = True) -> dict:
        self.update_coverage_radii()
        self.assign_users()
        for tower in self.scenario.towers:
            self.evaluate_tower(tower)
        self.evaluate_user_links()
        total_utility = float(sum(t.utility for t in self.scenario.towers))
        coverage = sum(1 for user in self.scenario.users if user.connected_tower is not None)
        graph = self.network_graph()
        snapshot = {
            "iteration": self.iteration,
            "total_utility": total_utility,
            "coverage_ratio": coverage / max(len(self.scenario.users), 1),
            "mean_interference": float(np.mean([t.interference for t in self.scenario.towers])) if self.scenario.towers else 0.0,
            "scenario": self.scenario.to_dict(),
            "graph": graph,
        }
        if record:
            self.history.append(
                {
                    "iteration": self.iteration,
                    "total_utility": total_utility,
                    "utilities": [t.utility for t in self.scenario.towers],
                    "interference": [t.interference for t in self.scenario.towers],
                    "coverage_ratio": snapshot["coverage_ratio"],
                }
            )
        return snapshot

    def evaluate_candidate(self, tower_id: int, power: float, bandwidth: float, channel: int) -> float:
        scenario = deepcopy(self.scenario)
        candidate = next(t for t in scenario.towers if t.id == tower_id)
        candidate.power = power
        candidate.bandwidth = bandwidth
        candidate.channel = channel
        engine = SimulationEngine(scenario)
        tower = engine.get_tower(tower_id)
        return tower.utility

    def step_time(self) -> dict:
        for user in self.scenario.users:
            user.x = min(max(user.x + random.uniform(-12, 12), 0), self.scenario.map_width)
            user.y = min(max(user.y + random.uniform(-12, 12), 0), self.scenario.map_height)
        self.iteration += 1
        return self.evaluate()

    def network_graph(self) -> dict:
        graph = nx.Graph()
        for tower in self.scenario.towers:
            graph.add_node(f"T{tower.id}", kind="tower", utility=tower.utility)
        for user in self.scenario.users:
            graph.add_node(f"U{user.id}", kind="user")
            if user.connected_tower:
                graph.add_edge(f"T{user.connected_tower}", f"U{user.id}", kind="serves")
        for i, tower in enumerate(self.scenario.towers):
            for other in self.scenario.towers[i + 1 :]:
                if self.distance(tower, other) < tower.radius + other.radius:
                    graph.add_edge(f"T{tower.id}", f"T{other.id}", kind="interferes", weight=self.channel_overlap(tower, other))
        return {
            "nodes": [{"id": node, **attrs} for node, attrs in graph.nodes(data=True)],
            "edges": [{"source": u, "target": v, **attrs} for u, v, attrs in graph.edges(data=True)],
        }

    def clone_with_replaced_tower(self, tower_id: int, **changes: float | int) -> Scenario:
        scenario = deepcopy(self.scenario)
        for index, tower in enumerate(scenario.towers):
            if tower.id == tower_id:
                scenario.towers[index] = replace(tower, **changes)
                break
        return scenario
