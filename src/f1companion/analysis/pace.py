"""Fuel-corrected clean laps, tyre degradation, and race pace versus result.

The method, assumptions, and limitations are explained in docs/race-pace-method.md.
"""

import numpy as np
import pandas as pd

from f1companion.data.schema import LAPS, empty_frame

FUEL_S_PER_LAP = 0.06
MIN_LAPS = 5
# Dry compounds, softest first; the extra names were used until 2018.
SLICKS = ["HYPERSOFT", "ULTRASOFT", "SUPERSOFT", "SOFT", "MEDIUM", "HARD", "SUPERHARD"]
CLEAN = dict(LAPS, CorrectedSeconds="float64")
STINT_DEGRADATION = dict(
    Driver="string",
    Team="string",
    Stint="Int64",
    Compound="string",
    Laps="Int64",
    MaxTyreLife="float64",
    SecondsPerLap="float64",
)
COMPOUND_DEGRADATION = dict(
    Compound="string",
    SecondsPerLap="float64",
    Stints="Int64",
    Laps="Int64",
    MaxTyreLife="float64",
)
PACE = dict(
    Driver="string",
    Team="string",
    FinishPosition="Int64",
    PaceRank="Int64",
    MedianLapSeconds="float64",
    GapSeconds="float64",
    CleanLaps="Int64",
    PositionsVsPace="Int64",
)


def _flag(values: pd.Series, missing: bool) -> pd.Series:
    return values.fillna(missing).astype(bool)


def classified_finishers(results: pd.DataFrame) -> pd.Series:
    """Return a mask of drivers with a numeric classified position (not retired or excluded)."""
    return _flag(results.ClassifiedPosition.str.fullmatch(r"\d+"), False)


def clean_laps(laps: pd.DataFrame, *, fuel_s_per_lap: float = FUEL_S_PER_LAP) -> pd.DataFrame:
    """Return green-flag slick laps without pit or outlier laps, with fuel-corrected times.

    Times are corrected to the fuel load of the race's last lap.
    """
    keep = (
        _flag(laps.IsAccurate, False)
        & ~_flag(laps.Deleted, True)
        & laps[["LapTimeSeconds", "LapNumber", "Stint", "TyreLife"]].notna().all(axis=1)
        & ~_flag(laps.IsPitInLap, True)
        & ~_flag(laps.IsPitOutLap, True)
        & _flag(laps.LapNumber.gt(1), False)
        & ~_flag(laps.TrackStatus.str.contains("[4567]"), True)
        & _flag(laps.Compound.isin(SLICKS), False)
    )
    out = laps.loc[keep].copy()
    if out.empty:
        return empty_frame(CLEAN)
    limit = out.groupby("Driver").LapTimeSeconds.transform("median") * 1.07
    out = out.loc[out.LapTimeSeconds.le(limit)]
    remaining = laps.LapNumber.max() - out.LapNumber.astype(float)
    out["CorrectedSeconds"] = out.LapTimeSeconds - fuel_s_per_lap * remaining
    return (
        out[list(CLEAN)]
        .astype(CLEAN)
        .sort_values(["Driver", "LapNumber"], kind="stable")
        .reset_index(drop=True)
    )


def stint_degradation(
    laps: pd.DataFrame, *, fuel_s_per_lap: float = FUEL_S_PER_LAP, min_laps: int = MIN_LAPS
) -> pd.DataFrame:
    """Return each long enough stint's fuel-corrected lap-time slope against tyre age."""
    rows = []
    clean = clean_laps(laps, fuel_s_per_lap=fuel_s_per_lap)
    for (driver, stint), group in clean.groupby(["Driver", "Stint"], sort=True):
        if len(group) < min_laps or group.TyreLife.nunique() < 2:
            continue
        slope = np.polyfit(
            group.TyreLife.to_numpy(dtype=float), group.CorrectedSeconds.to_numpy(dtype=float), 1
        )[0]
        rows.append(
            dict(
                Driver=driver,
                Team=group.Team.iloc[0],
                Stint=stint,
                Compound=group.Compound.iloc[0],
                Laps=len(group),
                MaxTyreLife=group.TyreLife.max(),
                SecondsPerLap=float(slope),
            )
        )
    if not rows:
        return empty_frame(STINT_DEGRADATION)
    return pd.DataFrame(rows, columns=list(STINT_DEGRADATION)).astype(STINT_DEGRADATION)


def compound_degradation(stint_deg: pd.DataFrame) -> pd.DataFrame:
    """Return the median stint slope per dry compound, softest first."""
    if stint_deg.empty:
        return empty_frame(COMPOUND_DEGRADATION)
    out = (
        stint_deg.groupby("Compound")
        .agg(
            SecondsPerLap=("SecondsPerLap", "median"),
            Stints=("Stint", "size"),
            Laps=("Laps", "sum"),
            MaxTyreLife=("MaxTyreLife", "max"),
        )
        .reindex([compound for compound in SLICKS if compound in set(stint_deg.Compound)])
        .rename_axis("Compound")
        .reset_index()
    )
    return out[list(COMPOUND_DEGRADATION)].astype(COMPOUND_DEGRADATION)


def race_pace(
    laps: pd.DataFrame,
    results: pd.DataFrame,
    *,
    fuel_s_per_lap: float = FUEL_S_PER_LAP,
    min_laps: int = MIN_LAPS,
) -> pd.DataFrame:
    """Rank classified finishers by median clean lap and compare that rank with their result.

    Drivers with fewer than `min_laps` clean laps get no median. Retired drivers keep their
    median but are not ranked, since they ran only part of the race. Unranked drivers sort last.
    """
    if results.empty:
        return empty_frame(PACE)
    clean = clean_laps(laps, fuel_s_per_lap=fuel_s_per_lap)
    stats = clean.groupby("Driver").CorrectedSeconds.agg(["median", "size"])
    out = results[["Driver", "Team", "Position"]].rename(columns={"Position": "FinishPosition"})
    out = out.reset_index(drop=True)
    count = out.Driver.map(stats["size"]).fillna(0).astype(int)
    median = out.Driver.map(stats["median"]).astype(float).where(count.ge(min_laps))
    out["CleanLaps"] = count
    out["MedianLapSeconds"] = median
    ranked = median.where(classified_finishers(results).to_numpy())
    out["PaceRank"] = ranked.rank(method="min")
    out["GapSeconds"] = ranked - ranked.min()
    out = out.astype({"PaceRank": "Int64", "FinishPosition": "Int64"})
    out["PositionsVsPace"] = out.PaceRank - out.FinishPosition
    return (
        out[list(PACE)]
        .astype(PACE)
        .sort_values("PaceRank", kind="stable", na_position="last")
        .reset_index(drop=True)
    )
