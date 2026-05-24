from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import ScenarioRepository
from app.game_theory import GameTheoryEngine
from app.simulation import Scenario, SimulationEngine
from app.theory import THEORY_PAGES, get_page, symbolic_derivation
from app.visualization import heatmap_figure, history_figure, map_figure, pareto_figure

if getattr(sys, "frozen", False):
    ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
else:
    ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = Path(os.environ.get("DS_DATA_DIR", ROOT / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = DATA_DIR / "scenarios.sqlite"
SEED_DATABASE_PATH = ROOT / "data" / "scenarios.sqlite"
if not DATABASE_PATH.exists() and SEED_DATABASE_PATH.exists():
    shutil.copyfile(SEED_DATABASE_PATH, DATABASE_PATH)

simulation = SimulationEngine()
game = GameTheoryEngine(simulation)
repository = ScenarioRepository(DATABASE_PATH)

api = FastAPI(title="5G Game Theory Network Optimizer", version="1.0.0")
api.mount("/static", StaticFiles(directory=ROOT / "app" / "ui" / "static"), name="static")


class RandomRequest(BaseModel):
    towers: int = Field(default=6, ge=2, le=12)
    users: int = Field(default=42, ge=4, le=180)
    width: float = Field(default=1000, ge=300, le=2200)
    height: float = Field(default=680, ge=250, le=1600)
    seed: int | None = None


class TowerUpdate(BaseModel):
    x: float | None = None
    y: float | None = None
    power: float | None = None
    bandwidth: float | None = None
    channel: int | None = None
    radius: float | None = None


class ScenarioUpdate(BaseModel):
    name: str | None = None
    noise: float | None = None
    interference_coefficient: float | None = None
    alpha: float | None = None
    beta: float | None = None
    gamma: float | None = None
    cooperative: bool | None = None


@api.get("/", response_class=HTMLResponse)
def index() -> str:
    return (ROOT / "app" / "ui" / "templates" / "index.html").read_text(encoding="utf-8")


@api.get("/api/state")
def state(theme: str = "aurora") -> dict:
    snapshot = simulation.evaluate(record=False)
    snapshot["figures"] = {
        "map": map_figure(simulation, theme),
        "history": history_figure(simulation, theme),
        "heatmap": heatmap_figure(simulation, theme),
    }
    snapshot["nash"] = game.detect_nash()
    return snapshot


@api.post("/api/random")
def randomize(request: RandomRequest) -> dict:
    scenario = SimulationEngine.random_scenario(request.towers, request.users, request.width, request.height, request.seed)
    simulation.set_scenario(scenario)
    return state()


@api.post("/api/towers/{tower_id}")
def update_tower(tower_id: int, request: TowerUpdate) -> dict:
    changes = {k: v for k, v in request.model_dump().items() if v is not None}
    simulation.update_tower(tower_id, **changes)
    return state()


@api.post("/api/scenario")
def update_scenario(request: ScenarioUpdate) -> dict:
    for key, value in request.model_dump().items():
        if value is not None:
            setattr(simulation.scenario, key, value)
    simulation.evaluate()
    return state()


@api.post("/api/step")
def step() -> dict:
    return game.best_response_step()


@api.post("/api/time-step")
def time_step() -> dict:
    return simulation.step_time()


@api.post("/api/converge")
def converge(max_iterations: int = 35) -> dict:
    return game.run_until_convergence(max_iterations=max_iterations)


@api.get("/api/pareto")
def pareto(samples: int = 120, theme: str = "aurora") -> dict:
    result = game.pareto_analysis(samples=samples)
    result["figure"] = pareto_figure(result["points"], theme)
    return result


@api.get("/api/dominant-strategies")
def dominant_strategies(tower_ids: str | None = None, strategies_per_tower: int = 4) -> dict:
    selected = None
    if tower_ids:
        selected = [int(item) for item in tower_ids.split(",") if item.strip().isdigit()]
    return game.dominant_strategies(selected, strategies_per_tower=max(2, min(strategies_per_tower, 5)))


@api.get("/api/payoff-matrix")
def payoff_matrix(tower_ids: str | None = None, strategies_per_tower: int = 4) -> dict:
    selected = None
    if tower_ids:
        selected = [int(item) for item in tower_ids.split(",") if item.strip().isdigit()]
    return game.payoff_table(selected, strategies_per_tower=max(2, min(strategies_per_tower, 5)))


@api.get("/api/payoff-matrix/two-player")
def payoff_matrix_two_player(row_tower: int | None = None, col_tower: int | None = None, strategies_per_tower: int = 4) -> dict:
    if row_tower is not None and col_tower is not None:
        return game.payoff_matrix_for_pair(row_tower, col_tower, max(2, min(strategies_per_tower, 5)))
    return game.payoff_matrix_two_player()


@api.get("/api/nash-matrix-search")
def nash_matrix_search(row_tower: int, col_tower: int, strategies_per_tower: int = 4, steps: int = 12) -> dict:
    return game.nash_matrix_search(
        row_tower,
        col_tower,
        strategies_per_tower=max(2, min(strategies_per_tower, 5)),
        max_steps=max(1, min(steps, 30)),
    )


@api.get("/api/pareto-matrix-search")
def pareto_matrix_search(row_tower: int, col_tower: int, strategies_per_tower: int = 4) -> dict:
    return game.pareto_matrix_search(
        row_tower,
        col_tower,
        strategies_per_tower=max(2, min(strategies_per_tower, 5)),
    )


@api.get("/api/weighted-scalarization")
def weighted_scalarization(num_weights: int = 5, theme: str = "aurora") -> dict:
    result = game.weighted_scalarization(num_weights=max(3, min(num_weights, 20)))
    result["figure"] = pareto_figure(result["points"], theme)
    return result


@api.get("/api/continuous-best-response/{tower_id}")
def continuous_best_response(tower_id: int) -> dict:
    return game.continuous_best_response(tower_id)


@api.get("/api/theory/{page}")
def theory(page: str) -> dict:
    return {"page": page, "markdown": get_page(page), "derivation": symbolic_derivation(), "available": list(THEORY_PAGES)}


@api.post("/api/save")
def save() -> dict:
    return repository.save(simulation.scenario)


@api.get("/api/scenarios")
def scenarios() -> list[dict]:
    return repository.list()


@api.post("/api/load/{name}")
def load(name: str) -> dict:
    try:
        scenario = repository.load(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    simulation.set_scenario(scenario)
    return state()


app = api
