"""Turn the four Kaggle CSVs into the trip files in data/raw/.

    docker compose run --rm pipeline python prepare/prepare.py [SOURCE_DIR] [OUT_DIR]

SOURCE_DIR (default data/kaggle) holds the four files of the Kaggle dataset
elemento/nyc-yellow-taxi-trip-data. Each becomes OUT_DIR/<same name> (default data/raw) with
trip_id and updated_at added and faults planted on top of the natural ones. The seed and the logic
are fixed, so every copy of the files has exactly the same rows. Streams row by row: memory stays small.
"""
import csv
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

FILES = [
    "yellow_tripdata_2015-01.csv",
    "yellow_tripdata_2016-01.csv",
    "yellow_tripdata_2016-02.csv",
    "yellow_tripdata_2016-03.csv",
]
KAGGLE_COLUMNS = [
    "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime", "passenger_count", "trip_distance",
    "pickup_longitude", "pickup_latitude", "RatecodeID", "store_and_fwd_flag", "dropoff_longitude",
    "dropoff_latitude", "payment_type", "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
    "improvement_surcharge", "total_amount",
]
HEADER = KAGGLE_COLUMNS + ["trip_id", "updated_at"]
SEED = 20261205
FAULT_RATE = 0.001  # per rule: about 47,000 planted rows per rule over the 47M rows

VENDOR, PICKUP, DROPOFF, PASSENGERS, DISTANCE = 0, 1, 2, 3, 4
PAYMENT, TOTAL, TRIP_ID, UPDATED = 11, 18, 19, 20


def parse(value):
    """The timestamp, or None when the source value is not one (the raw data has a few)."""
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def plant_r1(row, rng):
    # trip_id is never blanked: the fault manifest identifies planted rows by trip_id.
    col = rng.choice([VENDOR, PICKUP, DROPOFF, TOTAL, TOTAL])
    row[col] = "n/a" if col == TOTAL and rng.random() < 0.5 else ""


def plant_r3(row, rng):
    kind, pickup = rng.randrange(4), parse(row[PICKUP])
    if kind == 3 and pickup:
        row[DROPOFF] = str(pickup - timedelta(minutes=rng.randrange(1, 61)))
    elif kind == 0:
        row[TOTAL] = "%.2f" % rng.choice([rng.uniform(1000.01, 5000), -rng.uniform(0.01, 50)])
    elif kind == 2:
        row[PASSENGERS] = str(rng.randrange(10, 100))
    else:  # kind 1, or kind 3 without a pickup time to end before
        row[DISTANCE] = "%.2f" % rng.uniform(200.01, 999)


def plant_r4(row, rng):
    if rng.random() < 0.5:
        row[VENDOR] = str(rng.choice([0, 3, 4]))
    else:
        row[PAYMENT] = str(rng.choice([0, 7, 9]))


def stale_copy(row, rng):
    """An older version of the same trip: earlier updated_at, different total_amount (R2)."""
    stale = list(row)
    stale[UPDATED] = str(datetime.fromisoformat(row[UPDATED]) - timedelta(minutes=rng.randrange(1, 121)))
    stale[TOTAL] = "%.2f" % rng.uniform(1, 100)
    return stale


def write_file(name, reader, writer, rng, next_id, on_fault):
    header = next(reader)
    if [c.lower() for c in header] != [c.lower() for c in KAGGLE_COLUMNS]:
        sys.exit(f"{name}: unexpected header {header}")
    writer.writerow(HEADER)  # one spelling (RatecodeID) for every file
    for line, row in enumerate(reader, start=2):
        if not row:  # blank line
            continue
        if len(row) != len(KAGGLE_COLUMNS):
            sys.exit(f"{name} line {line}: {len(row)} fields, expected {len(KAGGLE_COLUMNS)}")
        next_id += 1
        trip_id, dropoff = "T%09d" % next_id, parse(row[DROPOFF])
        row += [trip_id, str(dropoff + timedelta(minutes=5)) if dropoff else ""]
        r = rng.random()
        if r >= 4 * FAULT_RATE:
            writer.writerow(row)
            continue
        rule = "R%d" % (1 + sum(r >= k * FAULT_RATE for k in (1, 2, 3)))
        if rule == "R2" and not dropoff:  # no updated_at to make an older copy from
            writer.writerow(row)
            continue
        if rule == "R2":
            stale = stale_copy(row, rng)
            writer.writerows([stale, row] if rng.random() < 0.5 else [row, stale])
        else:
            {"R1": plant_r1, "R3": plant_r3, "R4": plant_r4}[rule](row, rng)
            writer.writerow(row)
        if on_fault:
            on_fault(name, trip_id, rule)
    return next_id


def prepare(source_dir, out_dir, on_fault=None):
    """Write the trip files. on_fault(file_name, trip_id, rule) is called for every planted fault."""
    source_dir, out_dir = Path(source_dir), Path(out_dir)
    missing = [name for name in FILES if not (source_dir / name).is_file()]
    if missing:
        sys.exit(f"missing in {source_dir}: {', '.join(missing)} (download the Kaggle dataset first)")
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    next_id = 0
    for name in FILES:
        # Written as .part and renamed at the end: the loader skips files not ending in .csv.
        part = out_dir / (name + ".part")
        try:
            with open(source_dir / name, newline="") as src, open(part, "w", newline="") as dst:
                next_id = write_file(name, csv.reader(src), csv.writer(dst, lineterminator="\n"), rng, next_id, on_fault)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        os.replace(part, out_dir / name)
        print(f"{out_dir / name}: done, {next_id} trips so far", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 3:
        sys.exit("usage: python prepare/prepare.py [SOURCE_DIR] [OUT_DIR]")
    prepare(sys.argv[1] if len(sys.argv) > 1 else "data/kaggle", sys.argv[2] if len(sys.argv) > 2 else "data/raw")
