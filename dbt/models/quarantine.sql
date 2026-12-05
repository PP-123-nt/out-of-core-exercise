-- One row per invalid record: its trip_id and the rule it breaks. Starter: no rule applied, no rows.
select
    trip_id,
    cast(null as varchar) as rule
from {{ ref('stg_trips') }}
where false
