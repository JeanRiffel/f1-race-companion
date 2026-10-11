"""Tyre degradation per compound and race pace compared with the result."""

import streamlit as st

import services
from components.race_header import race_header
from f1companion.analysis import (
    compound_degradation,
    driver_colors,
    format_lap_time,
    race_pace,
    stint_degradation,
)
from f1companion.charts import degradation_chart, pace_chart


def render() -> None:
    """Render the degradation estimate, pace-versus-result chart, and method notes."""
    try:
        race = services.get_race(*st.session_state["race_key"])
    except services.F1DataError as err:
        services.show_data_error(err)
    race_header(race.info)
    st.subheader("Tyre degradation")
    st.caption(
        "Tyres lose grip as they wear, so lap times creep up over a stint. Each line shows how "
        "much slower a lap gets, on average, as that compound ages. Steeper means faster wear."
    )
    if race.laps.empty:
        st.info("Lap data is unavailable for this race, so race pace cannot be estimated.")
        return
    degradation = compound_degradation(stint_degradation(race.laps))
    if degradation.empty:
        st.info("Not enough clean green-flag laps on slick tyres to estimate degradation.")
    else:
        st.plotly_chart(degradation_chart(degradation), width="stretch")
        if degradation.SecondsPerLap.lt(0).any():
            st.caption(
                "A negative value means laps got quicker as the tyre aged. That usually means the "
                "track was gaining grip faster than the tyre wore, or the fuel estimate is too big."
            )
        st.dataframe(
            degradation,
            hide_index=True,
            column_config={
                "SecondsPerLap": st.column_config.NumberColumn(
                    "Seconds lost per lap", format="%+.3f"
                ),
                "Stints": st.column_config.NumberColumn("Stints used"),
                "Laps": st.column_config.NumberColumn("Clean laps"),
                "MaxTyreLife": st.column_config.NumberColumn("Oldest tyre (laps)", format="%.0f"),
            },
        )
    st.subheader("Race pace vs. result")
    st.caption(
        "Race pace is a driver's typical (median) clean lap. Drivers above the dashed line "
        "finished higher than their pace ranked them, often thanks to strategy, safety cars, or "
        "others' problems; drivers below it finished lower."
    )
    if race.results.empty:
        st.info("Driver classification is unavailable, so pace cannot be compared with results.")
        return
    pace = race_pace(race.laps, race.results)
    if pace.PaceRank.isna().all():
        st.info("Not enough clean laps to rank drivers by race pace.")
    else:
        st.plotly_chart(pace_chart(pace, driver_colors(race.results)), width="stretch")
        table = pace.drop(columns=["Team"]).assign(
            MedianLapSeconds=pace.MedianLapSeconds.map(format_lap_time)
        )
        st.dataframe(
            table,
            hide_index=True,
            column_config={
                "FinishPosition": st.column_config.NumberColumn("Finished"),
                "PaceRank": st.column_config.NumberColumn("Pace rank"),
                "MedianLapSeconds": st.column_config.TextColumn("Median clean lap"),
                "GapSeconds": st.column_config.NumberColumn("Gap (s/lap)", format="%.3f"),
                "CleanLaps": st.column_config.NumberColumn("Clean laps"),
                "PositionsVsPace": st.column_config.NumberColumn(
                    "Places vs. pace", format="%+d", help="Positive: finished ahead of pace rank."
                ),
            },
        )
    with st.expander("How is this calculated?"):
        st.write(
            "Only clean laps count: green flag, slick tyres, no pit entry or exit, not the first "
            "lap, and no slower than 107% of the driver's typical lap."
        )
        st.write(
            "Cars get lighter as they burn fuel, which hides tyre wear. Each lap is adjusted by "
            "an assumed 0.06 seconds per lap of fuel still on board."
        )
        st.write(
            "Degradation is the trend of adjusted lap time against tyre age within each stint of "
            "at least five clean laps; each compound shows the median over its stints. Drivers "
            "need five clean laps to get a pace rank, and retirements keep their classified "
            "position. These are estimates: traffic, track grip, and driver management also move "
            "lap times."
        )


render()
