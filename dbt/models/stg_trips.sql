-- Typed view of the raw trips. A value that does not parse becomes null.
select
    nullif(trip_id, '') as trip_id,
    try_cast(updated_at as timestamp) as updated_at,
    try_cast(VendorID as integer) as VendorID,
    try_cast(tpep_pickup_datetime as timestamp) as tpep_pickup_datetime,
    try_cast(tpep_dropoff_datetime as timestamp) as tpep_dropoff_datetime,
    try_cast(passenger_count as integer) as passenger_count,
    try_cast(trip_distance as double) as trip_distance,
    try_cast(pickup_longitude as double) as pickup_longitude,
    try_cast(pickup_latitude as double) as pickup_latitude,
    try_cast(RatecodeID as integer) as RatecodeID,
    store_and_fwd_flag,
    try_cast(dropoff_longitude as double) as dropoff_longitude,
    try_cast(dropoff_latitude as double) as dropoff_latitude,
    try_cast(payment_type as integer) as payment_type,
    try_cast(fare_amount as decimal(12, 2)) as fare_amount,
    try_cast(extra as decimal(12, 2)) as extra,
    try_cast(mta_tax as decimal(12, 2)) as mta_tax,
    try_cast(tip_amount as decimal(12, 2)) as tip_amount,
    try_cast(tolls_amount as decimal(12, 2)) as tolls_amount,
    try_cast(improvement_surcharge as decimal(12, 2)) as improvement_surcharge,
    try_cast(total_amount as decimal(12, 2)) as total_amount
from {{ source('raw', 'trips') }}
