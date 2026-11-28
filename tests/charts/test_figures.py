"""Figure structure, ordering, colours, and empty inputs."""

import pytest
from factories import pace_race, race_data, telemetry
from pandas.testing import assert_frame_equal

from f1companion.analysis import (
    compare_telemetry,
    compound_degradation,
    driver_colors,
    position_by_lap,
    race_pace,
    stint_degradation,
    stints,
)
from f1companion.analysis.pace import SLICKS
from f1companion.charts import (
    degradation_chart,
    pace_chart,
    position_chart,
    strategy_chart,
    telemetry_chart,
)
from f1companion.charts.theme import COMPOUND_COLORS, DEFAULT_TEAM_COLOR


def test_positions():
    race = race_data()
    positions = position_by_lap(race.laps, race.results)
    before = positions.copy(deep=True)
    fig = position_chart(positions, driver_colors(race.results))
    assert [trace.name for trace in fig.data] == ["AAA", "BBB", "CCC", "DDD"]
    assert fig.data[0].line.color == "#112233"
    assert fig.data[1].line.dash == "dash"
    assert fig.data[2].line.dash == "solid"
    assert fig.layout.yaxis.autorange == "reversed"
    assert fig.layout.yaxis.range == (4.5, 0.5)
    assert fig.layout.yaxis.dtick == 1
    assert_frame_equal(positions, before)


def test_position_fallback():
    race = race_data()
    fig = position_chart(position_by_lap(race.laps, race.results), {})
    assert fig.data[0].line.color == DEFAULT_TEAM_COLOR


def test_strategy():
    race = race_data()
    data = stints(race.laps)
    before = data.copy(deep=True)
    order = race.results.Driver.tolist()
    fig = strategy_chart(data, order)
    assert [trace.name for trace in fig.data] == ["SOFT", "HARD"]
    assert list(fig.data[0].base) == [0, 0, 0, 0]
    assert list(fig.data[0].x) == [2, 2, 2, 2]
    assert list(fig.data[1].base) == [2, 2, 2, 2]
    assert list(fig.data[1].x) == [4, 4, 4, 2]
    assert fig.data[0].marker.color == COMPOUND_COLORS["SOFT"]
    assert fig.data[1].marker.line.width == 1
    assert list(fig.layout.yaxis.categoryarray) == order
    assert fig.layout.yaxis.autorange == "reversed"
    assert_frame_equal(data, before)


def test_degradation():
    data = compound_degradation(stint_degradation(pace_race().laps))
    before = data.copy(deep=True)
    fig = degradation_chart(data)
    assert [trace.name for trace in fig.data] == ["MEDIUM (+0.100 s/lap)", "HARD (+0.050 s/lap)"]
    assert fig.data[0].line.color == COMPOUND_COLORS["MEDIUM"]
    assert list(fig.data[0].x) == list(range(10))
    assert fig.data[1].y[-1] == pytest.approx(0.5)
    assert fig.data[0].y[0] == 0
    assert_frame_equal(data, before)


def test_every_dry_compound_has_a_colour():
    assert set(SLICKS) <= set(COMPOUND_COLORS)
    assert len({COMPOUND_COLORS[compound] for compound in SLICKS}) == len(SLICKS)


def test_pace():
    race = pace_race()
    data = race_pace(race.laps, race.results)
    before = data.copy(deep=True)
    fig = pace_chart(data, driver_colors(race.results))
    assert [trace.name for trace in fig.data] == ["Finished where pace suggested", "Drivers"]
    assert fig.data[0].line.dash == "dash"
    assert list(fig.data[1].text) == ["AAA", "BBB", "CCC"]
    assert list(fig.data[1].x) == [1, 2, 3]
    assert list(fig.data[1].y) == [2, 1, 3]
    assert list(fig.data[1].marker.color) == ["#112233", "#112233", "#445566"]
    assert fig.layout.yaxis.autorange == "reversed"
    assert fig.layout.yaxis.range == (3.5, 0.5)
    assert_frame_equal(data, before)


def test_pace_without_ranked_finishers():
    race = race_data()
    fig = pace_chart(race_pace(race.laps, race.results), {})
    assert len(fig.data) == 0
    race = pace_race()
    fig = pace_chart(race_pace(race.laps, race.results), {})
    assert set(fig.data[1].marker.color) == {DEFAULT_TEAM_COLOR}


@pytest.mark.parametrize("same_color", [False, True])
def test_telemetry(same_color):
    comparison = compare_telemetry(telemetry(), telemetry())
    before = comparison.copy(deep=True)
    fig = telemetry_chart(
        comparison, "AAA", "BBB", "#112233", "#112233" if same_color else "#445566"
    )
    assert len(fig.data) == 6
    assert [t.yaxis for t in fig.data] == ["y", "y", "y2", "y2", "y3", "y3"]
    assert [t.showlegend for t in fig.data] == [True, True, False, False, False, False]
    assert fig.data[1].line.dash == ("dash" if same_color else "solid")
    assert fig.data[4].line.shape == "hv"
    assert set(fig.data[4].y) == {0, 1}
    assert fig.layout.hovermode == "x unified"
    assert fig.layout.xaxis3.title.text == "Distance along the lap (m)"
    assert_frame_equal(comparison, before)


@pytest.mark.parametrize("kind", ["positions", "strategy", "telemetry", "degradation", "pace"])
@pytest.mark.parametrize("empty", [False, True])
def test_layout_and_empty(kind, empty):
    race = race_data()
    if kind == "positions":
        frame = position_by_lap(race.laps, race.results)
        fig = position_chart(frame.iloc[:0] if empty else frame, {})
    elif kind == "strategy":
        frame = stints(race.laps)
        fig = strategy_chart(frame.iloc[:0] if empty else frame, race.results.Driver.tolist())
    elif kind == "degradation":
        frame = compound_degradation(stint_degradation(pace_race().laps))
        fig = degradation_chart(frame.iloc[:0] if empty else frame)
    elif kind == "pace":
        frame = race_pace(pace_race().laps, pace_race().results)
        fig = pace_chart(frame.iloc[:0] if empty else frame, {})
    else:
        frame = compare_telemetry(telemetry(), telemetry())
        fig = telemetry_chart(
            frame.iloc[:0] if empty else frame, "AAA", "BBB", "#112233", "#445566"
        )
    assert fig.layout.width is None
    assert fig.layout.legend.orientation == "h"
    assert fig.layout.legend.y == -0.2
    assert fig.layout.paper_bgcolor is None
    assert fig.layout.plot_bgcolor is None
    if empty:
        assert len(fig.data) == 0
        assert fig.layout.annotations[0].text == "No data to show"
