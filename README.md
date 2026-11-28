# F1 Race Companion

![F1 Race Companion](docs/images/thumbnail.png)

Understand any Formula 1 race in under a minute: what happened, why, and who was fastest.

**Live demo:** _coming soon_

<!-- TODO: screenshots / GIF -->

## Features

MVP progress:

- [x] **Race recap:** position changes by lap, final results, safety cars and retirements
- [x] **Strategy:** tire stints and pit stops per driver as a timeline
- [x] **Head-to-head:** compare two drivers' fastest laps (speed, throttle, brake by distance)
- [x] **Race pace analysis:** tire degradation per compound and race pace vs. finishing position ([method](docs/race-pace-method.md))
- [x] **Story of the race:** a short plain-English summary generated from the data

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
streamlit run app/main.py
```

Optionally warm the disk cache for a season:

```bash
python scripts/precompute.py --year 2024
```

Checks:

```bash
ruff check .
ruff format --check .
pytest
```

## Architecture

Data → analysis → charts → UI. The UI never calls FastF1 directly, and analysis functions are pure so they are easy to test. See [docs/architecture.md](docs/architecture.md) and [docs/decisions.md](docs/decisions.md).

## Contributing

Start with [docs/onboarding.md](docs/onboarding.md). Rules for humans and AI coding agents are in [AGENTS.md](AGENTS.md); feature specs live in [docs/specs/](docs/specs/README.md).

## Tech stack

Python, [FastF1](https://docs.fastf1.dev), pandas, numpy, Streamlit, Plotly, pytest, ruff, GitHub Actions.

## Limitations

- Lap data is available from the 2018 season onward, and only for the race session.
- Safety Car and VSC periods use lap-level track status, so a condition that starts mid-lap marks
  the whole lap.
- Head-to-head telemetry uses each driver's recorded personal-best lap, which can differ from the
  fastest valid lap when timing data is incomplete.
- Race pace and tire degradation are estimates. They assume a fixed fuel effect and ignore track
  evolution, traffic, and tire management. See [the method](docs/race-pace-method.md).
- The first load of a race can take a minute while FastF1 downloads and caches it.

## Credits and disclaimer

Data via [FastF1](https://github.com/theOehrly/Fast-F1).

Unofficial project. Not associated in any way with the Formula 1 companies. F1, FORMULA ONE and related marks are trademarks of Formula One Licensing B.V.
