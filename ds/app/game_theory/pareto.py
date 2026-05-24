from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ParetoPoint:
    label: str
    utilities: list[float]
    efficient: bool
    strategy: dict


def is_dominated(candidate: list[float], others: list[list[float]]) -> bool:
    for other in others:
        weakly_better = all(o >= c for o, c in zip(other, candidate))
        strictly_better = any(o > c for o, c in zip(other, candidate))
        if weakly_better and strictly_better:
            return True
    return False


def pareto_frontier(points: list[dict]) -> list[ParetoPoint]:
    utilities = [point["utilities"] for point in points]
    frontier: list[ParetoPoint] = []
    for point in points:
        dominated = is_dominated(point["utilities"], [u for u in utilities if u is not point["utilities"]])
        frontier.append(
            ParetoPoint(
                label=point.get("label", "state"),
                utilities=point["utilities"],
                efficient=not dominated,
                strategy=point.get("strategy", {}),
            )
        )
    return frontier

