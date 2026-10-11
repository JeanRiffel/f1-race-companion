"""Tyre degradation lines and race pace versus finishing position."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .theme import COMPOUND_COLORS, DEFAULT_TEAM_COLOR, LEGEND, empty_chart


def degradation_chart(compound_deg: pd.DataFrame) -> go.Figure:
    """Plot estimated time lost against a fresh tyre as each compound ages."""
    if compound_deg.empty:
        return empty_chart()
    fig = go.Figure()
    for row in compound_deg.itertuples():
        age = np.arange(int(row.MaxTyreLife) + 1, dtype=float)
        fig.add_trace(
            go.Scatter(
                x=age.tolist(),
                y=(age * row.SecondsPerLap).tolist(),
                mode="lines",
                name=f"{row.Compound} ({row.SecondsPerLap:+.3f} s/lap)",
                line=dict(
                    color=COMPOUND_COLORS.get(row.Compound, COMPOUND_COLORS["UNKNOWN"]), width=3
                ),
                hovertemplate=str(row.Compound)
                + "<br>Tyre age %{x} laps<br>%{y:+.2f} s vs. fresh<extra></extra>",
            )
        )
    fig.update_layout(
        height=420,
        legend=LEGEND,
        margin=dict(l=50, r=10, t=20, b=100),
        xaxis=dict(title="Tyre age (laps)"),
        yaxis=dict(title="Lap time lost vs. a fresh tyre (s)", zeroline=True),
    )
    return fig


def pace_chart(pace: pd.DataFrame, colors: dict[str, str]) -> go.Figure:
    """Plot race pace rank against finishing position, with a reference diagonal."""
    data = pace.dropna(subset=["PaceRank", "FinishPosition"])
    if data.empty:
        return empty_chart()
    top = int(max(data.PaceRank.max(), data.FinishPosition.max()))
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[1, top],
            y=[1, top],
            mode="lines",
            name="Finished where pace suggested",
            line=dict(color=DEFAULT_TEAM_COLOR, dash="dash", width=1),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=data.PaceRank.astype(int).tolist(),
            y=data.FinishPosition.astype(int).tolist(),
            mode="markers+text",
            name="Drivers",
            text=data.Driver.tolist(),
            textposition="top center",
            customdata=data[["MedianLapSeconds", "GapSeconds"]].to_numpy(dtype=float),
            marker=dict(
                size=11,
                color=[colors.get(driver, DEFAULT_TEAM_COLOR) for driver in data.Driver],
                line=dict(color="#333333", width=1),
            ),
            hovertemplate="%{text}<br>Pace rank %{x} · finished %{y}"
            + "<br>Median lap %{customdata[0]:.3f} s"
            + "<br>+%{customdata[1]:.3f} s/lap to the best pace<extra></extra>",
        )
    )
    fig.update_layout(
        height=480,
        legend=LEGEND,
        margin=dict(l=50, r=10, t=20, b=100),
        xaxis=dict(title="Race pace rank (1 = fastest)", dtick=1, range=[0.5, top + 0.5]),
        yaxis=dict(
            title="Finishing position",
            dtick=1,
            autorange="reversed",
            range=[top + 0.5, 0.5],
        ),
    )
    return fig
