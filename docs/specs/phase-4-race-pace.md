# Phase 4 spec: race pace analysis and story of the race

Status: in review (the human approved the plan in the session that wrote this spec)
Author: jeanriffel1
Implementer: Claude Code
Reviewer: Codex, or a new Claude Code session that did not write this code
Branch: feat/race-pace from main (185aa4d)
Read first: AGENTS.md, docs/architecture.md, docs/decisions.md, src/f1companion/data/schema.py,
src/f1companion/analysis/

## Problem statement

The app shows what happened in a race, but not why. A fan cannot tell which tyre compound wore out
fastest, or whether a driver finished where their raw speed deserved. The project also lacks its
original analysis (MVP feature 4) and the plain-English summary (MVP feature 5).

## Goals

- Estimate tyre degradation per compound from the race's own lap times.
- Compare each driver's race pace with their finishing position.
- Generate a short rule-based story of the race from the data.
- Explain the method, assumptions, and limitations in plain language in `docs/`.

## Non-goals

- Data-layer, CI, or dependency changes. The laps schema already has every needed column.
- Weather, track temperature, traffic modelling, or a fitted fuel model.
- Sprint, qualifying, or practice sessions.
- Deploy, README screenshots, and the write-up (phase 5).

## Functional requirements

### Analysis: `src/f1companion/analysis/pace.py`

Pure functions on project-schema frames. They import only pandas, numpy, and
`f1companion.data.schema`, and never mutate inputs. Default `FUEL_S_PER_LAP = 0.06` and
`MIN_LAPS = 5` are module constants used as keyword defaults.

**`clean_laps(laps, *, fuel_s_per_lap=FUEL_S_PER_LAP) -> DataFrame`**: the laps columns plus
`CorrectedSeconds` (float64), keeping only laps that are:

1. `IsAccurate`, not `Deleted`, with a non-missing `LapTimeSeconds`, `LapNumber`, `Stint`, and
   `TyreLife`;
2. not a pit in-lap or out-lap, and not lap 1;
3. green flag: `TrackStatus` contains none of `4`, `5`, `6`, `7` (`<NA>` status is dropped);
4. on a dry compound: `SOFT`, `MEDIUM`, `HARD`, or the names used until 2018 (`HYPERSOFT`,
   `ULTRASOFT`, `SUPERSOFT`, `SUPERHARD`), found when checking the 2018 Australian Grand Prix;
5. no slower than 107% of that driver's median lap among the laps passing rules 1-4.

`CorrectedSeconds = LapTimeSeconds - fuel_s_per_lap * (last lap of the race - LapNumber)`, where the
last lap is the largest `LapNumber` in the input. Sorted by `Driver`, `LapNumber`.

**`stint_degradation(laps, *, fuel_s_per_lap, min_laps) -> DataFrame`**: one row per
`(Driver, Stint)` with at least `min_laps` clean laps and at least two distinct `TyreLife` values.
Columns `Driver` (string), `Team` (string), `Stint` (Int64), `Compound` (string), `Laps` (Int64),
`MaxTyreLife` (float64), `SecondsPerLap` (float64: least-squares slope of `CorrectedSeconds` against
`TyreLife`). Sorted by `Driver`, `Stint`.

**`compound_degradation(stint_deg) -> DataFrame`**: one row per compound present. Columns `Compound`
(string), `SecondsPerLap` (float64, median of stint slopes), `Stints` (Int64), `Laps` (Int64, total
clean laps), `MaxTyreLife` (float64). Ordered softest first.

**`race_pace(laps, results, *, fuel_s_per_lap, min_laps) -> DataFrame`**: one row per driver in
`results`. Columns `Driver` (string), `Team` (string), `FinishPosition` (Int64, `results.Position`),
`PaceRank` (Int64, 1 = lowest median corrected lap), `MedianLapSeconds` (float64), `GapSeconds`
(float64, to the best ranked median), `CleanLaps` (Int64), `PositionsVsPace` (Int64,
`PaceRank - FinishPosition`, positive means the driver finished ahead of their pace rank). Drivers
with fewer than `min_laps` clean laps get `<NA>` pace columns. Only classified finishers (numeric
`ClassifiedPosition`) are ranked; retired drivers keep `MedianLapSeconds` but get `<NA>` rank, gap,
and `PositionsVsPace`. Sorted by `PaceRank`, unranked drivers last in results order. Ties rank by
`min` method.

### Analysis: `src/f1companion/analysis/story.py`

**`race_story(laps, results) -> list[str]`**: up to about seven short sentences, reusing
`key_events`, `pit_stops`, `stints`, and `race_pace`. Each rule skips itself when its data is
missing; empty inputs return `[]`.

1. Winner (`Position == 1`) with team and grid position, or "from the pit lane" when the grid is
   `<NA>`.
2. The rest of the podium.
3. Biggest gainer among finishers, when they gained at least 3 places.
4. Neutralisations ("The race had one Safety Car (laps 3-4) and one Virtual Safety Car (lap 6).") or
   "The race ran without a safety car or red flag." when lap data exists.
5. Retirements: names when there are up to three, otherwise a count.
6. The most common stop count among finishers and the winner's compound sequence.
7. Best race pace, and the driver who finished furthest ahead of their pace rank (at least 2). A
   margin under 0.05 s per lap reads "virtually level with" the next driver.

### Charts: `src/f1companion/charts/pace.py`

- `COMPOUND_COLORS` in `charts/theme.py` gains distinct colours for the pre-2019 dry compounds.
- **`degradation_chart(compound_deg)`**: one line per compound, `x` = tyre age `0..MaxTyreLife`, `y`
  = `SecondsPerLap * age` ("time lost vs. a fresh tyre"), `COMPOUND_COLORS`, shared `LEGEND`.
  `empty_chart()` when empty.
- **`pace_chart(pace, colors)`**: markers with driver labels, `x` = `PaceRank`, `y` =
  `FinishPosition` (reversed axis, leader on top), a dashed diagonal "finished where pace
  suggested" reference line, team colours with `DEFAULT_TEAM_COLOR` fallback. Rows missing either
  value are skipped; `empty_chart()` when none remain.

### App

- New page `app/pages/race_pace.py` titled "Race pace": race header; "Tyre degradation" chart and
  table; "Race pace vs. result" chart and table; captions explaining the terms; an expander "How is
  this calculated?"; `st.info` messages when there is not enough clean data; a caption explaining
  negative degradation values when any are shown.
- `app/main.py` registers it after Strategy.
- `app/pages/recap.py` shows "Story of the race" first, as a bullet list.

## Acceptance criteria

1. The analysis functions above exist with the listed columns, dtypes, and ordering, and return
   empty frames with that schema on empty input.
2. On a synthetic race with known linear degradation, `stint_degradation` recovers the slope to
   within 1e-9 after fuel correction.
3. Each clean-lap filter rule has a test. `<NA>` values, empty input, and a single driver are
   covered for every new function. No test mutates its inputs.
4. `race_story` produces the winner, podium, events, strategy, and pace sentences on fixtures, and
   `[]` for empty input.
5. Chart tests cover trace names, colours, reversed axis, and empty figures.
6. The Race pace page and the recap story render in AppTest without exceptions, including the
   friendly message when clean data is insufficient.
7. `docs/race-pace-method.md` explains the method, assumptions, and limitations in plain language.
   `docs/architecture.md`, `docs/decisions.md`, and `README.md` are updated.
8. `ruff check .`, `ruff format --check .`, and `pytest` pass, and the layer-boundary greps print
   nothing.

## Technical constraints

- Architecture rules in AGENTS.md apply unchanged. No data-layer changes.
- Verified versions: streamlit 1.64.0, plotly 7.1.0, pandas 2.3.3, numpy 2.5.3, fastf1 3.8.3.
  `np.polyfit(x, y, deg)`, `st.Page(page, *, title, icon, url_path, default)`, and
  `st.plotly_chart(fig, *, width="stretch")` checked with `inspect.signature`.

## Testing expectations

- Add `pace_race()` to `tests/factories.py`: three drivers over 20 laps with exact linear
  degradation, one pit stop, a Safety Car lap, and one driver with too few clean laps.
- New tests in `tests/analysis/test_pace.py` and `tests/analysis/test_story.py`; extend
  `tests/charts/test_figures.py` and `tests/app/test_views.py`.
- Reviewer manual check: run the app on a real race (for example 2024 round 1) and confirm that the
  degradation values are plausible (roughly 0.02 to 0.2 s per lap) and the story reads well.

## Open questions

- The fuel effect is a fixed 0.06 s per lap. It cannot be separated from tyre wear inside a stint,
  so a fixed value is the documented assumption. Revisit if real races give implausible slopes
  (2018 Australia gives slightly negative slopes, explained on the page as track evolution).
- Resolved during implementation: retirements are not ranked. On the 2024 British Grand Prix a
  driver who retired during the dry first part had the best median lap, which misled the story.
