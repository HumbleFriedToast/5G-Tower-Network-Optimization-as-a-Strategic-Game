from app.game_theory import GameTheoryEngine, pareto_frontier
from app.simulation import SimulationEngine
from app.simulation.models import Scenario, Tower, UserDevice


def test_random_scenario_evaluates_metrics():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=3, users=12, seed=1))
    state = engine.evaluate()
    assert len(state["scenario"]["towers"]) == 3
    assert 0 <= state["coverage_ratio"] <= 1
    assert all("utility" in tower for tower in state["scenario"]["towers"])


def test_user_link_stats_are_derived_from_connected_tower():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=3, users=12, seed=1))
    state = engine.evaluate()
    connected_users = [user for user in state["scenario"]["users"] if user["connected_tower"] is not None]
    assert connected_users
    user = connected_users[0]
    tower = next(tower for tower in state["scenario"]["towers"] if tower["id"] == user["connected_tower"])
    assert user["distance_to_tower"] is not None
    assert user["received_power"] > 0
    assert user["allocated_capacity"] == tower["capacity"] / len(tower["connected_users"])
    assert 0 <= user["demand_satisfaction"] <= 1
    assert user["tower_sinr"] == tower["sinr"]
    assert user["tower_interference"] == tower["interference"]
    assert user["link_quality"] in {"Excellent", "Good", "Constrained", "Poor"}


def test_tower_radius_is_derived_from_parameters():
    scenario = Scenario(
        towers=[Tower(id=1, x=100, y=100, power=6, bandwidth=10, channel=2, radius=320)],
        users=[UserDevice(id=1, x=180, y=100)],
    )
    engine = SimulationEngine(scenario)
    low_radius = engine.get_tower(1).radius
    engine.update_tower(1, power=38, bandwidth=90, channel=1)
    high_radius = engine.get_tower(1).radius
    assert high_radius > low_radius


def test_direct_radius_update_is_ignored():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=2, users=4, seed=9))
    tower = engine.get_tower(1)
    derived_radius = tower.radius
    engine.update_tower(1, radius=60)
    assert engine.get_tower(1).radius == derived_radius


def test_best_response_returns_feasible_strategy():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=3, users=8, seed=2))
    game = GameTheoryEngine(engine)
    response = game.best_response(1)
    assert response["tower_id"] == 1
    assert engine.scenario.min_power <= response["strategy"]["power"] <= engine.scenario.max_power
    assert response["strategy"]["channel"] in {1, 2, 3}


def test_pareto_frontier_flags_dominated_state():
    points = [
        {"label": "weak", "utilities": [1, 1]},
        {"label": "strong", "utilities": [2, 2]},
        {"label": "tradeoff", "utilities": [3, 0]},
    ]
    result = pareto_frontier(points)
    by_label = {point.label: point for point in result}
    assert not by_label["weak"].efficient
    assert by_label["strong"].efficient
    assert by_label["tradeoff"].efficient


def test_payoff_table_supports_selected_tower_subset():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=5, users=12, seed=3))
    game = GameTheoryEngine(engine)
    table = game.payoff_table([1, 3, 5], strategies_per_tower=3)
    assert table["players"] == [1, 3, 5]
    assert len(table["profiles"]) == 27
    first = table["profiles"][0]
    assert set(first["strategies"]) == {"T1", "T3", "T5"}
    assert set(first["utilities"]) == {"T1", "T3", "T5"}


def test_nash_matrix_search_marks_trace_and_best_responses():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=4, users=10, seed=4))
    game = GameTheoryEngine(engine)
    result = game.nash_matrix_search(1, 2, strategies_per_tower=3, max_steps=6)
    assert result["players"] == [1, 2]
    assert len(result["matrix"]) == 3
    assert len(result["matrix"][0]) == 3
    assert result["trace"]
    assert any(step["event"] == "scan" for step in result["trace"])
    assert any(step["event"] == "choose" for step in result["trace"])
    assert len(result["best_rows_by_col"]) == 3
    assert len(result["best_cols_by_row"]) == 3


def test_dominant_strategy_analysis_returns_all_selected_players():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=4, users=10, seed=5))
    game = GameTheoryEngine(engine)
    result = game.dominant_strategies([1, 2, 3], strategies_per_tower=3)
    assert result["players"] == [1, 2, 3]
    assert [item["tower_id"] for item in result["results"]] == [1, 2, 3]
    assert all("dominant_strategies" in item for item in result["results"])


def test_pareto_matrix_search_marks_efficient_and_dominated_cells():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=4, users=10, seed=6))
    game = GameTheoryEngine(engine)
    result = game.pareto_matrix_search(1, 2, strategies_per_tower=3)
    assert result["players"] == [1, 2]
    assert len(result["matrix"]) == 3
    assert result["trace"]
    assert result["pareto_cells"]
    assert "dominated_cells" in result


def test_weighted_scalarization_returns_frontier_points():
    engine = SimulationEngine(SimulationEngine.random_scenario(towers=4, users=10, seed=7))
    game = GameTheoryEngine(engine)
    result = game.weighted_scalarization(num_weights=5, strategies_per_tower=3)
    assert result["frontier"]
    assert result["points"] == result["frontier"]
    assert result["candidate_profiles"] > 0
    assert all(point["strategy"] for point in result["frontier"])
    assert all(len(point["utilities"]) == result["num_towers"] for point in result["frontier"])
