"""Rule-based race story sentences and their missing-data fallbacks."""

import pandas as pd
import pytest
from factories import pace_race, race_data
from pandas.testing import assert_frame_equal

from f1companion.analysis import race_story
from f1companion.analysis.story import _ordinal


def test_pace_race_story():
    race = pace_race()
    before_laps, before_results = race.laps.copy(deep=True), race.results.copy(deep=True)
    assert race_story(race.laps, race.results) == [
        "Driver BBB (Team One) won from pole position.",
        "Driver AAA and Driver CCC completed the podium.",
        "The race had one Safety Car (lap 15).",
        "Driver DDD retired.",
        "Most finishers made one pit stop; the winner's tyres went medium → hard.",
        "On clean laps, Driver AAA had the best race pace, "
        "0.30 seconds per lap quicker than the next driver.",
    ]
    assert_frame_equal(race.laps, before_laps)
    assert_frame_equal(race.results, before_results)


def test_fixture_story_without_enough_pace_laps():
    race = race_data()
    assert race_story(race.laps, race.results) == [
        "Driver AAA (Team One) won from 2nd on the grid.",
        "Driver BBB and Driver CCC completed the podium.",
        "The race had one Safety Car (laps 3-4) and one Virtual Safety Car (lap 6).",
        "Driver DDD retired.",
        "Most finishers made one pit stop; the winner's tyres went soft → hard.",
    ]


def test_empty_inputs():
    race = race_data()
    assert race_story(race.laps.iloc[:0], race.results.iloc[:0]) == []
    assert race_story(race.laps, race.results.iloc[:0]) == []
    assert race_story(race.laps.iloc[:0], race.results) == [
        "Driver AAA (Team One) won from 2nd on the grid.",
        "Driver BBB and Driver CCC completed the podium.",
        "Driver DDD retired.",
    ]


def test_pit_lane_winner_and_gainer():
    race = race_data()
    results = race.results.copy()
    results.loc[results.Driver.eq("AAA"), "GridPosition"] = pd.NA
    results.loc[results.Driver.eq("CCC"), "GridPosition"] = 7
    story = race_story(race.laps, results)
    assert story[0] == "Driver AAA (Team One) won from the pit lane."
    assert story[2] == "Driver CCC gained 4 places, from 7th to 3rd."


def test_single_finisher_and_no_neutralisation():
    race = pace_race()
    laps = race.laps.assign(TrackStatus="1")
    results = race.results.loc[race.results.Driver.isin(["BBB", "DDD"])]
    story = race_story(laps.loc[laps.Driver.eq("BBB")], results)
    assert story[:3] == [
        "Driver BBB (Team One) won from pole position.",
        "The race ran without a safety car or red flag.",
        "Driver DDD retired.",
    ]
    assert story[-1] == "On clean laps, Driver BBB had the best race pace."


def test_finishing_ahead_of_pace_and_no_stops():
    race = pace_race()
    results = race.results.copy()
    order = {"CCC": 1, "BBB": 2, "AAA": 3}
    for driver, position in order.items():
        results.loc[results.Driver.eq(driver), ["Position", "ClassifiedPosition"]] = [
            position,
            str(position),
        ]
    laps = race.laps.assign(IsPitInLap=False)
    story = race_story(laps, results)
    assert "Most finishers did not pit; the winner's tyres went medium → hard." in story
    assert story[-1] == "Driver CCC finished 2 places higher than their race pace ranked them."


def test_close_race_pace():
    race = pace_race()
    laps = race.laps.copy()
    laps.loc[laps.Driver.eq("BBB"), "LapTimeSeconds"] -= 0.27
    assert race_story(laps, race.results)[-1] == (
        "On clean laps, Driver AAA had the best race pace, virtually level with Driver BBB."
    )


def test_many_retirements_without_winner():
    race = race_data()
    results = race.results.assign(ClassifiedPosition="R")
    story = race_story(race.laps, results)
    assert story == [
        "The race had one Safety Car (laps 3-4) and one Virtual Safety Car (lap 6).",
        "Four drivers retired.",
    ]


def test_missing_full_name_uses_abbreviation():
    race = race_data()
    results = race.results.copy()
    results.loc[results.Driver.eq("AAA"), "FullName"] = pd.NA
    assert race_story(race.laps, results)[0] == "AAA (Team One) won from 2nd on the grid."


@pytest.mark.parametrize(
    "number,text",
    [(1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"), (13, "13th"), (22, "22nd")],
)
def test_ordinal(number, text):
    assert _ordinal(number) == text
