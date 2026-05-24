from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


@dataclass
class UserDevice:
    id: int
    x: float
    y: float
    demand_mbps: float = 25.0
    connected_tower: int | None = None
    distance_to_tower: float | None = None
    received_power: float = 0.0
    allocated_capacity: float = 0.0
    demand_satisfaction: float = 0.0
    tower_sinr: float = 0.0
    tower_interference: float = 0.0
    link_quality: str = "Disconnected"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Tower:
    id: int
    x: float
    y: float
    power: float = 18.0
    bandwidth: float = 20.0
    channel: int = 1
    radius: float = 180.0
    utility: float = 0.0
    capacity: float = 0.0
    interference: float = 0.0
    energy: float = 0.0
    sinr: float = 0.0
    connected_users: list[int] = field(default_factory=list)

    @property
    def strategy(self) -> dict[str, float | int]:
        return {"power": round(self.power, 3), "bandwidth": round(self.bandwidth, 3), "channel": self.channel}

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["strategy"] = self.strategy
        return data


@dataclass
class Scenario:
    name: str = "Research Demo Scenario"
    map_width: float = 1000.0
    map_height: float = 680.0
    noise: float = 1.0
    interference_coefficient: float = 0.72
    alpha: float = 1.0
    beta: float = 0.35
    gamma: float = 0.08
    min_power: float = 2.0
    max_power: float = 40.0
    min_bandwidth: float = 5.0
    max_bandwidth: float = 100.0
    cooperative: bool = False
    towers: list[Tower] = field(default_factory=list)
    users: list[UserDevice] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["towers"] = [tower.to_dict() for tower in self.towers]
        data["users"] = [user.to_dict() for user in self.users]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Scenario":
        tower_fields = {item.name for item in fields(Tower)}
        user_fields = {item.name for item in fields(UserDevice)}
        towers = [Tower(**{k: v for k, v in tower.items() if k in tower_fields}) for tower in data.get("towers", [])]
        users = [UserDevice(**{k: v for k, v in user.items() if k in user_fields}) for user in data.get("users", [])]
        scalar = {k: v for k, v in data.items() if k not in {"towers", "users"}}
        return cls(**scalar, towers=towers, users=users)
