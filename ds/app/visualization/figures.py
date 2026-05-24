from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from app.simulation.engine import SimulationEngine


THEME_COLORS = {
    "aurora": {"tower": "#2563eb", "user": "#10b981", "accent": "#f59e0b", "paper": "#f8fafc", "grid": "rgba(148,163,184,.20)"},
    "graphite": {"tower": "#f6f6f2", "user": "#a8a8a2", "accent": "#d8d8d4", "paper": "#151515", "grid": "rgba(246,246,242,.14)"},
    "paper": {"tower": "#080808", "user": "#868680", "accent": "#555550", "paper": "#fbfbfa", "grid": "rgba(17,17,17,.10)"},
    "signal": {"tower": "#080808", "user": "#868680", "accent": "#555550", "paper": "#fbfbfa", "grid": "rgba(17,17,17,.10)"},
    "midnight": {"tower": "#60a5fa", "user": "#34d399", "accent": "#fbbf24", "paper": "#0f172a", "grid": "rgba(96,165,250,.12)"},
    "sunset": {"tower": "#f97316", "user": "#fbbf24", "accent": "#ef4444", "paper": "#fef3c7", "grid": "rgba(249,115,22,.10)"},
    "forest": {"tower": "#059669", "user": "#34d399", "accent": "#10b981", "paper": "#ecfdf5", "grid": "rgba(5,150,105,.10)"},
    "ocean": {"tower": "#0369a1", "user": "#06b6d4", "accent": "#06b6d4", "paper": "#f0f9fa", "grid": "rgba(3,105,161,.10)"},
}


def _layout(fig: go.Figure, title: str, theme: str = "aurora") -> go.Figure:
    colors = THEME_COLORS.get(theme, THEME_COLORS["aurora"])
    fig.update_layout(
        title=dict(text=title, font=dict(size=11), x=0, xanchor="left"),
        paper_bgcolor=colors["paper"],
        plot_bgcolor=colors["paper"],
        margin=dict(l=24, r=16, t=42, b=24),
        font=dict(family="Inter, Helvetica Neue, Arial", size=12, color=colors["tower"]),
        transition=dict(duration=350, easing="cubic-in-out"),
        hoverlabel=dict(bgcolor=colors["paper"], bordercolor=colors["tower"], font_size=12),
    )
    return fig


def map_figure(engine: SimulationEngine, theme: str = "aurora") -> dict:
    colors = THEME_COLORS.get(theme, THEME_COLORS["aurora"])
    scenario = engine.scenario
    fig = go.Figure()

    for tower in scenario.towers:
        fig.add_shape(
            type="circle",
            x0=tower.x - tower.radius,
            y0=tower.y - tower.radius,
            x1=tower.x + tower.radius,
            y1=tower.y + tower.radius,
                    line=dict(color=colors["tower"], width=1),
                    fillcolor=colors["tower"],
                    opacity=0.055,
        )
        for wave in [0.34, 0.62, 0.88]:
            radius = tower.radius * wave
            fig.add_shape(
                type="circle",
                x0=tower.x - radius,
                y0=tower.y - radius,
                x1=tower.x + radius,
                y1=tower.y + radius,
                    line=dict(color=colors["tower"], width=1, dash="dot"),
                    opacity=0.12,
            )

    for user in scenario.users:
        if user.connected_tower:
            tower = engine.get_tower(user.connected_tower)
            fig.add_trace(
                go.Scatter(
                    x=[tower.x, user.x],
                    y=[tower.y, user.y],
                    mode="lines",
                    line=dict(color="rgba(17,17,17,0.16)", width=1),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

    fig.add_trace(
        go.Scatter(
            x=[user.x for user in scenario.users],
            y=[user.y for user in scenario.users],
            mode="markers",
            marker=dict(size=6, color=colors["user"], opacity=0.62),
            text=[
                (
                    f"User {u.id}<br>Demand {u.demand_mbps:.1f} Mbps"
                    f"<br>Connected {f'T{u.connected_tower}' if u.connected_tower else 'None'}"
                    f"<br>Link {u.link_quality}<br>Distance {u.distance_to_tower:.1f} m"
                    f"<br>Capacity share {u.allocated_capacity:.2f} Mbps"
                    f"<br>Demand met {u.demand_satisfaction * 100:.0f}%"
                    f"<br>Received power {u.received_power:.6f}"
                    f"<br>Tower SINR {u.tower_sinr:.3f}<br>Tower interference {u.tower_interference:.4f}"
                )
                if u.connected_tower and u.distance_to_tower is not None
                else (
                    f"User {u.id}<br>Demand {u.demand_mbps:.1f} Mbps"
                    "<br>Connected None<br>Link Disconnected"
                )
                for u in scenario.users
            ],
            hoverinfo="text",
            name="Users",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[tower.x for tower in scenario.towers],
            y=[tower.y for tower in scenario.towers],
            mode="markers+text",
            marker=dict(size=18, color=colors["tower"], line=dict(color=colors["paper"], width=2), symbol="diamond"),
            text=[f"T{tower.id}" for tower in scenario.towers],
            textposition="top center",
            customdata=[tower.id for tower in scenario.towers],
            hovertext=[
                (
                    f"Tower {t.id}<br>Power {t.power:.1f} W<br>Bandwidth {t.bandwidth:.1f} MHz"
                    f"<br>Channel {t.channel}<br>Utility {t.utility:.2f}<br>SINR {t.sinr:.3f}"
                    f"<br>Users {len(t.connected_users)}<br>Interference {t.interference:.4f}"
                )
                for t in scenario.towers
            ],
            hoverinfo="text",
            name="Towers",
        )
    )
    fig.update_xaxes(range=[0, scenario.map_width], zeroline=False, showgrid=True, gridcolor=colors["grid"], showline=False)
    fig.update_yaxes(range=[0, scenario.map_height], scaleanchor="x", scaleratio=1, zeroline=False, showgrid=True, gridcolor=colors["grid"], showline=False)
    return _layout(fig, "Interactive 5G Tower Topology", theme).to_dict()


def history_figure(engine: SimulationEngine, theme: str = "aurora") -> dict:
    fig = go.Figure()
    if not engine.history:
        return _layout(fig, "Convergence History", theme).to_dict()
    x = [h["iteration"] for h in engine.history]
    fig.add_trace(go.Scatter(x=x, y=[h["total_utility"] for h in engine.history], mode="lines+markers", name="System utility"))
    fig.add_trace(go.Scatter(x=x, y=[h["coverage_ratio"] for h in engine.history], mode="lines+markers", name="Coverage ratio", yaxis="y2"))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", tickformat=".0%"))
    return _layout(fig, "Best-Response Convergence", theme).to_dict()


def heatmap_figure(engine: SimulationEngine, theme: str = "aurora") -> dict:
    scenario = engine.scenario
    xs = np.linspace(0, scenario.map_width, 55)
    ys = np.linspace(0, scenario.map_height, 38)
    z = []
    for y in ys:
        row = []
        for x in xs:
            value = 0.0
            for tower in scenario.towers:
                d = np.hypot(tower.x - x, tower.y - y) + 1.0
                value += tower.power / (d**1.6)
            row.append(value)
        z.append(row)
    fig = go.Figure(data=go.Heatmap(x=xs, y=ys, z=z, colorscale="Turbo", colorbar=dict(title="Field")))
    return _layout(fig, "Interference and Signal Field", theme).to_dict()


def pareto_figure(points: list[dict], theme: str = "aurora") -> dict:
    fig = go.Figure()
    if not points:
        return _layout(fig, "Pareto Frontier", theme).to_dict()
    x = [p["utilities"][0] if len(p["utilities"]) > 0 else 0 for p in points]
    y = [p["utilities"][1] if len(p["utilities"]) > 1 else 0 for p in points]
    efficient = [p["efficient"] for p in points]
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            marker=dict(size=[12 if e else 7 for e in efficient], color=["#dc2626" if e else "#94a3b8" for e in efficient], opacity=0.82),
            text=[f"{p['label']}<br>{'Pareto efficient' if p['efficient'] else 'Dominated'}" for p in points],
            hoverinfo="text",
            name="Strategy samples",
        )
    )
    fig.update_xaxes(title="Tower 1 utility")
    fig.update_yaxes(title="Tower 2 utility")
    return _layout(fig, "Pareto Frontier Sample", theme).to_dict()
