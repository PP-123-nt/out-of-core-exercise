# Out-of-core Exercise

Dataset: https://www.kaggle.com/datasets/elemento/nyc-yellow-taxi-trip-data

## 1. The incident

Two taxi-meter vendors delivered their overnight trip files, and the daily revenue dashboard is wrong.
The pipeline that loads the files works. Its tests catch nothing, and its analysis step dies for lack of
memory. Your team fixes it under the same memory limit as every other team.

**Goal: correct the pipeline first, then make it the fastest.**

## 2. Before the session

1. Install [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Windows and macOS). Every
   command below runs through Docker Compose, so it is the same on Windows, macOS and Linux.
2. Clone this repo and build the image (a few minutes; the only step that needs the internet):

   ```sh
   docker compose build
   ```

3. Load the sample that ships with the repo:

   ```sh
   docker compose run --rm pipeline meltano run load-sample
   ```

4. Download the [Kaggle dataset](https://www.kaggle.com/datasets/elemento/nyc-yellow-taxi-trip-data),
   unzip it and put its four CSVs in `data/kaggle/`: `yellow_tripdata_2015-01.csv` and
   `yellow_tripdata_2016-01.csv` to `yellow_tripdata_2016-03.csv` (about 7.7 GB). Turn them into the
   trip files in `data/raw/`, then load those. This runs once, takes a while, and is not timed:

   ```sh
   docker compose run --rm pipeline python prepare/prepare.py
   docker compose run --rm pipeline meltano run load
   ```

   The prep adds `trip_id` and `updated_at` and plants the faults with a fixed seed, so every team gets
   exactly the same rows. It needs about 9.5 GB of free disk for `data/raw/`, on top of the download.
   If it stops with an error, run it again before loading: it rewrites all four files. Once loaded,
   `data/kaggle/` is no longer needed.

5. Check the limits. This prints the memory and CPU limits in force and proves the memory cap by
   killing a process that asks for more:

   ```sh
   docker compose run --rm pipeline ./check.sh
   ```

A load adds rows; it does not replace them. To load again, delete its DuckDB file first:
`docker compose run --rm pipeline rm data/raw.duckdb` (or `data/sample_raw.duckdb` for the sample). On
Linux the files the container writes belong to root, so delete them through the container like this.

The limits are fixed in `compose.yaml`: 1 GB of memory, no swap and 2 CPUs. `check.sh` shows what is
in force.

## 3. The pipeline

| Stage | Tool | Where | Given | Yours |
|---|---|---|---|---|
| Extract and load | Meltano | `meltano.yml` | Loads every CSV in `data/raw/` into `raw.trips` in `data/raw.duckdb`, every column as text. dbt attaches that file read-only and writes its models to `data/trips.duckdb` | Run it once. Not timed, not yours to change |
| Test and quarantine | dbt on DuckDB | `dbt/` | `stg_trips` (typed view of `raw.trips`), `valid_trips` (every row), `quarantine` (no rows), two example tests | One test and one quarantine condition per rule |
| Analysis | Python | `analysis/run.py` | Reads all of `valid_trips` into pandas and writes the daily revenue table | Make it work out of core, then fast |

The timed run is `./run.sh`: the dbt build, then the analysis, then it exports `quarantine` and copies
dbt's `run_results.json`. It starts from the loaded data.

## 4. Step 1: correct (about 15 minutes)

The four rules. A record is valid when it passes all four; nothing else is hidden.

| Rule | A valid record | Typical dbt test |
|---|---|---|
| R1 | has `trip_id`, `VendorID`, both timestamps and `total_amount` | not null |
| R2 | is the only row with its `trip_id`; among duplicates the row with the latest `updated_at` is valid | unique |
| R3 | has `total_amount` from 0 to 1000 inclusive, `trip_distance` from 0 to 200, `passenger_count` from 0 to 9, and ends at or after it starts | a range test |
| R4 | has `VendorID` 1 or 2 and `payment_type` 1 to 6 | accepted values |

An invalid record is quarantined, never repaired. A `total_amount` of 0.00 is valid. A value that is not
a number or a date becomes null in `stg_trips`, so the same rules cover it.

For each rule:

1. Add a test on `valid_trips` in `dbt/models/schema.yml` (the two example tests show the form). A test
   that fails warns and reports how many rows broke it; it does not stop the run.
2. Add the condition to `dbt/models/quarantine.sql` (one row per invalid record: `trip_id` and the rule)
   and remove those records from `dbt/models/valid_trips.sql`.

Then run on the sample and compare with the expected answer in `data/sample/expected/`:

```sh
docker compose run --rm pipeline ./run.sh sample
docker compose run --rm pipeline ./check_output.sh
```

Repeat until `check_output.sh` reports `penalty: 0 s`. The unchanged starter misses all four rules.
The sample does not hold every way a rule can be broken, so implement each rule exactly as written.

## 5. Step 2: survive

Run on the full data:

```sh
docker compose run --rm pipeline ./run.sh
```

The starter analysis is killed for lack of memory (exit status 137): it reads every trip into pandas.
Rewrite `analysis/run.py` so it works out of core, with any engine in the image (DuckDB, Polars, pandas,
pyarrow). The output must keep the same file and columns.

## 6. Step 3: fast (most of the sprint)

Every team runs the same stages on the same data under the same limit. Your time comes from choices
like these. Look at the per-step times `run.sh` prints and ask:

- Which models are tables and which are views?
- Which columns does the output need?
- Where are text columns cast, and how often?
- How are duplicates removed?
- What are the engine's memory limit, thread count and spill folder set to?
- Does the analysis read the data once?
- Which engine runs it?

Check `check_output.sh` after every change: a fast wrong answer costs more than it saves.

## 7. Output, timing and score

`./run.sh` writes three files to `output/`:

| File | Content |
|---|---|
| `daily_revenue.csv` | One row per pickup date and `VendorID`: `pickup_date`, `VendorID`, `trips`, `total_amount` (sum), `trip_distance` (sum), valid records only |
| `quarantine.csv` | `trip_id` and `rule`, one row per quarantined record |
| `run_results.json` | dbt's own record of the build: every test, pass or fail, rows affected. Shown in the debrief, not scored |

It prints `==> <step>: <seconds> s, exit <status>` after each step, then the total wall time, the peak
memory of the container and the exit status. The total is your run time. The peak includes the file
cache, so a full run often shows the whole 1024 MiB; only exit status 137 means killed for memory.

**Submit** by running `./run.sh` on the full data on your own laptop and showing the instructor the
terminal output: every step's time, the total wall time, the peak memory and the exit status. Run times
depend on each laptop's hardware.

**Score**, in seconds, lower is better:

`score = run time + 60 × (rules missed) + 60 × (tenths of the output wrong)`

- A rule is missed when fewer than 99% of its bad rows are in `quarantine.csv`. The rule you name for a
  row is not scored.
- An output row is wrong when its key is missing or extra, `trips` differs, or a sum is off by more than
  0.01%. The share of wrong rows is rounded up to tenths. Quarantining valid rows shows up here.
- Did not finish: non-zero exit, killed for memory, over 600 s, or a missing or unreadable output file.
  It ranks below every run that finished.
- A correct pipeline has no penalty, so correct teams are ranked by run time alone. Your standing in a
  phase is your best run in that phase.

`check_output.sh` applies the same rules to the sample.

## 8. What you may change

You may change the dbt project (`dbt/`, including the DuckDB settings in `dbt/profiles.yml`), the
analysis (`analysis/`) and `run.sh`.

You may not change the limits (`compose.yaml`), the image (`Dockerfile`: only the packages already in it
exist), the data prep (`prepare/`) or the load (`meltano.yml`, `raw.trips`).

## 9. Schedule

| Time | What happens |
|---|---|
| 00:00 | Briefing and environment check (`check.sh`) |
| 00:15 | Sprint starts |
| 01:05 | A late file arrives: put it in `data/late/` and run `docker compose run --rm pipeline meltano run load-late`. It lands in `raw.trips_late`, same columns and rules. From now on your run must include it. The sample has no late table: guard your use of it (for example with dbt's `adapter.get_relation`) so `./run.sh sample` still runs |
| 01:20 | Debrief and leaderboard |

Final ranking: teams with a finished run after 01:05 (main files plus the late file), by score; then the
others, by their sprint score.

## 10. Data credit and licence

The trip files are prepared from the NYC Yellow Taxi Trip Data on Kaggle
(`elemento/nyc-yellow-taxi-trip-data`), public records of the NYC Taxi and Limousine Commission, licence
"U.S. Government Works". `prepare/prepare.py` adds `trip_id`, `updated_at` and the faults (§2 step 4).
The sample in `data/sample/` is synthetic.
