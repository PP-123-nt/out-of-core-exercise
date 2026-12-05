"""Daily revenue: one row per pickup date and VendorID, from valid_trips.

Starter version: it reads every valid trip into memory with pandas. That works on the sample
and is killed for lack of memory on the full data. Make it work out of core, with any engine
in the image (DuckDB, Polars, pandas, pyarrow), then make it fast.
"""

import os

import duckdb

con = duckdb.connect(os.environ.get("DUCKDB_PATH", "data/trips.duckdb"), read_only=True)
# dbt views read the raw data through this attachment.
con.execute(f"attach '{os.environ.get('RAW_DUCKDB_PATH', 'data/raw.duckdb')}' as loaded (read_only)")
trips = con.sql("select * from valid_trips").df()

trips["pickup_date"] = trips["tpep_pickup_datetime"].dt.date
daily = (
    trips.groupby(["pickup_date", "VendorID"])
    .agg(
        trips=("trip_id", "size"),
        total_amount=("total_amount", "sum"),
        trip_distance=("trip_distance", "sum"),
    )
    .reset_index()
    .round(2)
)

os.makedirs("output", exist_ok=True)
daily.to_csv("output/daily_revenue.csv", index=False)
