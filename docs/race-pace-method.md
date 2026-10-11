# Race pace and tyre degradation: method

This page explains how the "Race pace" view turns lap times into two numbers: how quickly each tyre
compound wore out, and whether each driver finished where their speed suggested. It is written for
curious fans, so it avoids jargon where it can. The code is in
`src/f1companion/analysis/pace.py`.

## The idea in one paragraph

Lap times in a race change for three main reasons: the car gets lighter as it burns fuel (faster),
the tyres wear out (slower), and the race situation changes (safety cars, pit stops, traffic). If we
keep only "normal" laps and adjust for fuel, what is left inside one stint is mostly tyre wear. The
slope of lap time against tyre age is the degradation. The typical adjusted lap of each driver is
their race pace.

## Step 1: keep only clean laps

A lap counts only if all of these are true:

- The timing is marked accurate and the lap was not deleted.
- It is not lap 1 (standing start), and the driver did not enter or leave the pits on it.
- The track was green: no Safety Car, Virtual Safety Car, or red flag at any point of the lap.
  Local yellow flags are allowed.
- The car was on dry tyres (soft, medium, hard, or the extra dry names used until 2018, such as
  ultrasoft). Intermediate and wet laps are dropped because grip changes with the weather.
- It is no slower than 107% of that driver's typical (median) lap among the laps above. This drops
  laps lost to traffic, spins, or damage.

## Step 2: adjust for fuel

A car starts with roughly 100 kg of fuel and burns about 1.9 kg per lap. Ten kilograms cost about
0.3 seconds per lap. So we assume each lap of fuel still on board costs **0.06 seconds**, and we
adjust every lap to the fuel load of the last lap:

```
adjusted time = lap time - 0.06 x (last lap of the race - this lap)
```

Why a fixed number? Inside one stint, tyre age and lap number go up together one lap at a time, so
the data alone cannot tell how much of the change comes from fuel and how much from tyres. A
published rule-of-thumb value is the honest choice. It is a parameter (`fuel_s_per_lap`), so it is
easy to change and test.

## Step 3: degradation per compound

For every stint with at least five clean laps, we fit a straight line through adjusted lap time
against tyre age. The slope is that stint's degradation in seconds per lap: 0.10 means each lap on
that set is a tenth of a second slower than the one before.

Each compound's number is the **median** of its stint slopes. The median keeps one strange stint
(a driver saving tyres, or stuck behind a slower car) from moving the result. The chart multiplies
the slope by tyre age to show "time lost versus a fresh tyre".

## Step 4: race pace versus result

A driver's race pace is the median of their adjusted clean laps, if they have at least five. Only
classified finishers are ranked (1 = fastest). Drivers who retired still show their median, but they
get no rank, because they drove only part of the race and often in different conditions.

`Places vs. pace = pace rank - finishing position`. A positive number means the driver finished
higher than their pace ranked them, which usually points to strategy, safety-car timing, or other
drivers' problems. A negative number means they finished lower, for example after a penalty, a slow
pit stop, or a poor start.

## Assumptions

- Fuel effect is the same for every car and constant through the race (0.06 s per lap).
- Within a stint, tyre wear is roughly linear in tyre age.
- Clean laps are representative of each driver's speed.

## Limitations

- **Track evolution.** The track gains grip as rubber goes down, which makes laps faster and hides
  wear. A negative degradation value usually means this effect, or a fuel estimate that is too big
  for that race, outweighed tyre wear. The page says so when it happens.
- **Driving style.** Drivers manage tyres, save fuel, or push at different moments. The analysis
  sees lap times only, not intent.
- **Traffic and dirty air.** The 107% rule removes big losses, but small ones stay in the data.
- **Few stints.** A compound used by only one or two drivers has an uncertain median. The table
  shows how many stints and laps each number uses.
- **Mixed conditions.** Changing weather affects lap times on dry tyres too. Results for wet or
  drying races are rougher.
- **Lap-level flags.** Track status is recorded per lap, so a lap where a Safety Car started late is
  dropped entirely.
- **Not a prediction.** These are descriptions of one race, not estimates of how a tyre would behave
  at another track.
