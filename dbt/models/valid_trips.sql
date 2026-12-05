-- The trips that pass R1 to R4. Starter: every row, no rule applied yet.
select *
from {{ ref('stg_trips') }}
