"""Self-check for prepare.py: python prepare/test_prepare.py (prints "ok")."""
import csv
import random
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from prepare import FILES, HEADER, KAGGLE_COLUMNS, prepare

ROWS_PER_FILE = 20000


def write_inputs(folder):
    rng = random.Random(1)
    for name in FILES:
        header = list(KAGGLE_COLUMNS)
        if name.startswith("yellow_tripdata_2015"):
            header[7] = "RateCodeID"  # the 2015 file spells it this way
        with open(folder / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            for i in range(ROWS_PER_FILE):
                pickup = datetime(2016, 1, 1) + timedelta(seconds=rng.randrange(86400 * 30))
                if i % 1000 == 0:
                    w.writerow([])  # a blank line, skipped
                # every 50th row has no dropoff time, as some raw rows do
                dropoff = "" if i % 50 == 0 else pickup + timedelta(seconds=rng.randrange(60, 3600))
                w.writerow([rng.choice([1, 2]), pickup, dropoff, rng.randrange(1, 7), "%.2f" % rng.uniform(0, 30),
                            "-73.99", "40.75", 1, "N", "-73.98", "40.76", rng.randrange(1, 5),
                            "10.00", "0.50", "0.50", "0.00", "0.00", "0.30", "%.2f" % rng.uniform(3, 100)])


def num(v):
    try:
        return float(v)
    except ValueError:
        return None


def breaks(rule, row):
    """Whether the row breaks the rule as README section 4 states it (R2 is checked across rows)."""
    if rule == "R1":
        return any(num(row[c]) is None for c in ("VendorID", "total_amount")) or not all(
            row[c] for c in ("trip_id", "tpep_pickup_datetime", "tpep_dropoff_datetime"))
    if rule == "R3":
        return not (0 <= num(row["total_amount"]) <= 1000 and 0 <= num(row["trip_distance"]) <= 200
                    and 0 <= int(row["passenger_count"]) <= 9
                    and row["tpep_dropoff_datetime"] >= row["tpep_pickup_datetime"])
    if rule == "R4":
        return row["VendorID"] not in ("1", "2") or row["payment_type"] not in ("1", "2", "3", "4", "5", "6")


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    write_inputs(tmp / "in")
    faults = []
    prepare(tmp / "in", tmp / "a", lambda *f: faults.append(f))
    prepare(tmp / "in", tmp / "b")
    for name in FILES:
        assert (tmp / "a" / name).read_bytes() == (tmp / "b" / name).read_bytes(), f"{name}: not deterministic"
    assert not list((tmp / "a").glob("*.part"))

    by_id = defaultdict(list)
    for name in FILES:
        with open(tmp / "a" / name, newline="") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == HEADER, reader.fieldnames
            for row in reader:
                by_id[row["trip_id"]].append(row)

    planted = {trip_id: rule for _, trip_id, rule in faults}
    counts = Counter(planted.values())
    assert set(counts) == {"R1", "R2", "R3", "R4"} and min(counts.values()) > 30, counts
    assert len(by_id) == 4 * ROWS_PER_FILE
    for trip_id, rows in by_id.items():
        rule = planted.get(trip_id)
        assert len(rows) == (2 if rule == "R2" else 1), trip_id
        if rule == "R2":
            assert rows[0]["updated_at"] != rows[1]["updated_at"], trip_id
        elif rule:
            assert breaks(rule, rows[0]), (rule, rows[0])
        elif rows[0]["updated_at"]:
            assert not any(breaks(r, rows[0]) for r in ("R1", "R3", "R4")), rows[0]
print("ok")
