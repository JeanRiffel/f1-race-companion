"""Clean-lap filters, fuel-corrected degradation slopes, and race pace ranking."""

import pandas as pd
import pytest
from factories import pace_race, race_data
from pandas.testing import assert_frame_equal

from f1companion.analysis import clean_laps, compound_degradation, race_pace, stint_degradation
from f1companion.analysis.pace import CLEAN, COMPOUND_DEGRADATION, PACE, STINT_DEGRADATION


def assert_schema(frame, contract):
    assert list(frame) == list(contract)
    assert {k: str(v) for k, v in frame.dtypes.items()} == contract


@pytest.mark.parametrize("empty", [False, True])
def test_schemas_and_no_mutation(empty):
    race = pace_race()
    laps = race.laps.iloc[:0] if empty else race.laps
    results = race.results.iloc[:0] if empty else race.results
    before_laps, before_results = laps.copy(deep=True), results.copy(deep=True)
    stint_deg = stint_degradation(laps)
    before_stints = stint_deg.copy(deep=True)
    outputs = [
        (clean_laps(laps), CLEAN),
        (stint_deg, STINT_DEGRADATION),
        (compound_degradation(stint_deg), COMPOUND_DEGRADATION),
        (race_pace(laps, results), PACE),
    ]
    for out, contract in outputs:
        assert_schema(out, contract)
        assert out.empty == empty
    assert_frame_equal(laps, before_laps)
    assert_frame_equal(results, before_results)
    assert_frame_equal(stint_deg, before_stints)


def test_default_filters_drop_first_pit_and_safety_car_laps():
    clean = clean_laps(pace_race().laps)
    assert clean.loc[clean.Driver.eq("AAA"), "LapNumber"].tolist() == [
        *range(2, 10),
        12,
        13,
        14,
        *range(16, 21),
    ]
    assert clean.loc[clean.Driver.eq("DDD"), "LapNumber"].tolist() == [2, 3, 4]


@pytest.mark.parametrize(
    "column,value",
    [
        ("IsAccurate", False),
        ("Deleted", True),
        ("LapTimeSeconds", float("nan")),
        ("TyreLife", float("nan")),
        ("Stint", pd.NA),
        ("TrackStatus", "5"),
        ("TrackStatus", "26"),
        ("TrackStatus", "7"),
        ("TrackStatus", pd.NA),
        ("Compound", "INTERMEDIATE"),
        ("Compound", "UNKNOWN"),
        ("Compound", pd.NA),
        ("LapTimeSeconds", 120.0),
    ],
)
def test_each_filter_rule(column, value):
    laps = pace_race().laps
    target = laps.Driver.eq("AAA") & laps.LapNumber.eq(5)
    laps.loc[target, column] = value
    clean = clean_laps(laps)
    assert not (clean.Driver.eq("AAA") & clean.LapNumber.eq(5)).any()
    assert len(clean) == len(clean_laps(pace_race().laps)) - 1


def test_yellow_flag_lap_is_kept():
    laps = pace_race().laps
    laps.loc[laps.LapNumber.eq(5), "TrackStatus"] = "12"
    assert 5 in clean_laps(laps).LapNumber.tolist()


def test_fuel_correction_is_relative_to_the_last_lap():
    clean = clean_laps(pace_race().laps)
    last = clean.loc[clean.Driver.eq("AAA") & clean.LapNumber.eq(20)].iloc[0]
    assert last.CorrectedSeconds == pytest.approx(last.LapTimeSeconds)
    early = clean.loc[clean.Driver.eq("AAA") & clean.LapNumber.eq(2)].iloc[0]
    assert early.CorrectedSeconds == pytest.approx(90 + 0.1 * 2)


@pytest.mark.parametrize("fuel", [0.0, 0.06, 0.09])
def test_exact_slopes_recovered(fuel):
    out = stint_degradation(pace_race(fuel).laps, fuel_s_per_lap=fuel)
    assert out.Driver.tolist() == ["AAA", "AAA", "BBB", "BBB", "CCC", "CCC"]
    assert out.Compound.tolist() == ["MEDIUM", "HARD"] * 3
    assert out.SecondsPerLap.tolist() == pytest.approx([0.1, 0.05] * 3, abs=1e-9)
    assert out.Laps.tolist() == [8, 8] * 3
    assert out.MaxTyreLife.tolist() == [9.0, 10.0] * 3


def test_uncorrected_fuel_hides_wear():
    out = stint_degradation(pace_race(0.06).laps, fuel_s_per_lap=0.0)
    assert out.SecondsPerLap.tolist() == pytest.approx([0.04, -0.01] * 3, abs=1e-9)


def test_min_laps_and_single_driver():
    laps = pace_race().laps
    assert stint_degradation(laps, min_laps=9).empty
    single = stint_degradation(laps.loc[laps.Driver.eq("CCC")])
    assert single.Driver.tolist() == ["CCC", "CCC"]


def test_constant_tyre_life_has_no_slope():
    laps = pace_race().laps.assign(TyreLife=1.0)
    assert stint_degradation(laps).empty


def test_compound_summary_is_median_and_softest_first():
    stints = pd.DataFrame(
        dict(
            Driver=["A", "B", "C", "D"],
            Team=["T"] * 4,
            Stint=[1, 1, 2, 1],
            Compound=["HARD", "SOFT", "SOFT", "SOFT"],
            Laps=[10, 5, 6, 7],
            MaxTyreLife=[20.0, 8.0, 9.0, 12.0],
            SecondsPerLap=[0.03, 0.1, 0.5, 0.2],
        )
    ).astype(STINT_DEGRADATION)
    out = compound_degradation(stints)
    assert out.Compound.tolist() == ["SOFT", "HARD"]
    assert out.SecondsPerLap.tolist() == pytest.approx([0.2, 0.03])
    assert out.Stints.tolist() == [3, 1]
    assert out.Laps.tolist() == [18, 10]
    assert out.MaxTyreLife.tolist() == [12.0, 20.0]


def test_race_pace_ranks_and_compares_with_result():
    race = pace_race()
    out = race_pace(race.laps, race.results)
    assert out.Driver.tolist() == ["AAA", "BBB", "CCC", "DDD"]
    assert out.PaceRank.tolist()[:3] == [1, 2, 3]
    assert out.GapSeconds.tolist()[:3] == pytest.approx([0.0, 0.3, 0.6])
    assert out.FinishPosition.tolist() == [2, 1, 3, 4]
    assert out.PositionsVsPace.tolist()[:3] == [-1, 1, 0]
    assert out.CleanLaps.tolist() == [16, 16, 16, 3]
    last = out.iloc[3]
    assert pd.isna(last.PaceRank) and pd.isna(last.PositionsVsPace)
    assert pd.isna(last.MedianLapSeconds) and pd.isna(last.GapSeconds)


def test_retired_driver_keeps_median_but_is_not_ranked():
    race = pace_race()
    out = race_pace(race.laps, race.results, min_laps=3).set_index("Driver")
    assert out.loc["DDD", "CleanLaps"] == 3
    assert out.loc["DDD", "MedianLapSeconds"] == pytest.approx(90.9 + 0.3)
    assert pd.isna(out.loc["DDD", "PaceRank"]) and pd.isna(out.loc["DDD", "GapSeconds"])
    results = race.results.assign(ClassifiedPosition=["R", "1", "2", "3"])
    out = race_pace(race.laps, results).set_index("Driver")
    assert pd.isna(out.loc["AAA", "PaceRank"])
    assert out.loc["BBB", "PaceRank"] == 1 and out.loc["BBB", "GapSeconds"] == 0
    assert out.loc["CCC", "PaceRank"] == 2


def test_race_pace_ties_and_missing_finish():
    race = pace_race()
    laps = race.laps.copy()
    laps.loc[laps.Driver.eq("CCC"), "LapTimeSeconds"] -= 0.6
    results = race.results.copy()
    results.loc[results.Driver.eq("CCC"), "Position"] = pd.NA
    out = race_pace(laps, results).set_index("Driver")
    assert out.loc["AAA", "PaceRank"] == out.loc["CCC", "PaceRank"] == 1
    assert out.loc["BBB", "PaceRank"] == 3
    assert pd.isna(out.loc["CCC", "PositionsVsPace"])


def test_race_pace_without_enough_laps():
    race = race_data()
    out = race_pace(race.laps, race.results)
    assert out.Driver.tolist() == race.results.Driver.tolist()
    assert out.PaceRank.isna().all()
    out = race_pace(race.laps.iloc[:0], race.results)
    assert out.CleanLaps.tolist() == [0, 0, 0, 0]


def test_race_pace_single_driver():
    race = pace_race()
    out = race_pace(race.laps.loc[race.laps.Driver.eq("BBB")], race.results)
    assert out.Driver.iloc[0] == "BBB"
    assert out.PaceRank.iloc[0] == 1 and out.GapSeconds.iloc[0] == 0
    assert out.PaceRank.iloc[1:].isna().all()


def test_pre_2019_dry_compounds_count_and_sort_softest_first():
    laps = pace_race().laps
    laps["Compound"] = laps.Compound.replace({"MEDIUM": "SUPERHARD", "HARD": "ULTRASOFT"})
    out = compound_degradation(stint_degradation(laps))
    assert out.Compound.tolist() == ["ULTRASOFT", "SUPERHARD"]
    assert out.SecondsPerLap.tolist() == pytest.approx([0.05, 0.1])
