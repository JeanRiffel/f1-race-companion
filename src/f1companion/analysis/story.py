"""Rule-based plain-English summary of a race."""

import pandas as pd

from .pace import classified_finishers, race_pace
from .recap import key_events
from .strategy import pit_stop_summary, pit_stops, stints

WORDS = {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
NEUTRALISATIONS = ["Safety Car", "Virtual Safety Car", "Red Flag"]
CLOSE_PACE_S = 0.05


def _count(number: int, noun: str) -> str:
    return f"{WORDS.get(number, str(number))} {noun}{'' if number == 1 else 's'}"


def _ordinal(number: int) -> str:
    suffix = (
        "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    )
    return f"{number}{suffix}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _name(row: pd.Series) -> str:
    return str(row.Driver) if pd.isna(row.FullName) else str(row.FullName)


def _finish_order(results: pd.DataFrame) -> pd.DataFrame:
    """Return classified finishers sorted by finishing position."""
    finished = classified_finishers(results)
    return results.loc[finished & results.Position.notna()].sort_values("Position", kind="stable")


def _result_sentences(finishers: pd.DataFrame) -> list[str]:
    if finishers.empty or finishers.Position.iloc[0] != 1:
        return []
    winner = finishers.iloc[0]
    grid = winner.GridPosition
    start = (
        "from the pit lane"
        if pd.isna(grid)
        else ("from pole position" if grid == 1 else f"from {_ordinal(int(grid))} on the grid")
    )
    out = [f"{_name(winner)} ({winner.Team}) won {start}."]
    podium = [_name(row) for _, row in finishers.iloc[1:3].iterrows()]
    if podium:
        out.append(f"{_join(podium)} completed the podium.")
    gained = (finishers.GridPosition - finishers.Position).astype("Float64")
    if gained.notna().any() and gained.max() >= 3:
        row = finishers.loc[gained.idxmax()]
        out.append(
            f"{_name(row)} gained {int(gained.max())} places, from "
            f"{_ordinal(int(row.GridPosition))} to {_ordinal(int(row.Position))}."
        )
    return out


def _event_sentence(events: pd.DataFrame) -> str:
    parts = []
    for label in NEUTRALISATIONS:
        rows = events.loc[events.Type.eq(label).fillna(False)]
        if rows.empty:
            continue
        spans = [
            f"lap {row.StartLap}"
            if row.StartLap == row.EndLap
            else f"laps {row.StartLap}-{row.EndLap}"
            for row in rows.itertuples()
        ]
        parts.append(f"{_count(len(rows), label)} ({', '.join(spans)})")
    if not parts:
        return "The race ran without a safety car or red flag."
    return f"The race had {_join(parts)}."


def _retirement_sentence(results: pd.DataFrame) -> str | None:
    retired = results.loc[results.ClassifiedPosition.eq("R").fillna(False).astype(bool)]
    if retired.empty:
        return None
    if len(retired) > 3:
        return f"{_count(len(retired), 'driver').capitalize()} retired."
    return f"{_join([_name(row) for _, row in retired.iterrows()])} retired."


def _strategy_sentence(laps: pd.DataFrame, finishers: pd.DataFrame) -> str | None:
    summary = pit_stop_summary(pit_stops(laps), finishers)
    if summary.empty:
        return None
    stops = int(summary.Stops.mode().min())
    sentence = (
        "Most finishers did not pit"
        if stops == 0
        else f"Most finishers made {_count(stops, 'pit stop')}"
    )
    winner = finishers.Driver.iloc[0]
    used = stints(laps.loc[laps.Driver.eq(winner).fillna(False)]).sort_values("Stint")
    compounds = [compound.lower() for compound in used.Compound if compound != "UNKNOWN"]
    if compounds and finishers.Position.iloc[0] == 1:
        sentence += f"; the winner's tyres went {' → '.join(compounds)}"
    return sentence + "."


def _pace_sentences(laps: pd.DataFrame, results: pd.DataFrame) -> list[str]:
    pace = race_pace(laps, results)
    ranked = pace.loc[pace.PaceRank.notna()]
    if ranked.empty:
        return []
    best = ranked.iloc[0]
    names = dict(zip(results.Driver, results.FullName.fillna(results.Driver), strict=True))
    sentence = f"On clean laps, {names[best.Driver]} had the best race pace"
    if len(ranked) > 1:
        margin = ranked.MedianLapSeconds.iloc[1] - best.MedianLapSeconds
        if margin < CLOSE_PACE_S:
            sentence += f", virtually level with {names[ranked.Driver.iloc[1]]}"
        else:
            sentence += f", {margin:.2f} seconds per lap quicker than the next driver"
    out = [sentence + "."]
    ahead = ranked.loc[ranked.PositionsVsPace.notna()]
    if not ahead.empty and ahead.PositionsVsPace.max() >= 2:
        row = ahead.loc[ahead.PositionsVsPace.idxmax()]
        out.append(
            f"{names[row.Driver]} finished {int(row.PositionsVsPace)} places higher "
            "than their race pace ranked them."
        )
    return out


def race_story(laps: pd.DataFrame, results: pd.DataFrame) -> list[str]:
    """Return short plain-English sentences describing the race.

    Each rule is skipped when its data is missing, so empty inputs return an empty list.
    """
    if results.empty:
        return []
    finishers = _finish_order(results)
    story = _result_sentences(finishers)
    if not laps.empty:
        story.append(_event_sentence(key_events(laps, results)))
    retirements = _retirement_sentence(results)
    if retirements:
        story.append(retirements)
    if not laps.empty and not finishers.empty:
        strategy = _strategy_sentence(laps, finishers)
        if strategy:
            story.append(strategy)
    if not laps.empty:
        story.extend(_pace_sentences(laps, results))
    return story
