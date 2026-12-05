#!/usr/bin/env bash
# Compares output/ with data/sample/expected/ using the official scoring rules and prints what a
# sample run would be penalised for. Exit 0 means no penalty.
# Usage: ./check_output.sh [output folder] [expected folder]
set -euo pipefail
cd "$(dirname "$0")"

exec python3 - "${1:-output}" "${2:-data/sample/expected}" <<'PY'
import csv
import sys
from collections import Counter, defaultdict

U = 60  # seconds of penalty per missed rule and per tenth of the output wrong
out, expected = sys.argv[1], sys.argv[2]


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


try:
    got_q, got_d = rows(f"{out}/quarantine.csv"), rows(f"{out}/daily_revenue.csv")
    got_quarantined = Counter(r["trip_id"] for r in got_q)
    exp_q, exp_d = rows(f"{expected}/quarantine.csv"), rows(f"{expected}/daily_revenue.csv")
except (OSError, KeyError) as e:
    print(f"did not finish: missing or unreadable output ({e})")
    sys.exit(1)

# A rule is missed when fewer than 99% of its bad rows are in quarantine.csv. The rule named is not scored.
bad = defaultdict(Counter)
for r in exp_q:
    bad[r["rule"]][r["trip_id"]] += 1
missed = 0
for rule in sorted(bad):
    total = sum(bad[rule].values())
    caught = sum(min(n, got_quarantined[t]) for t, n in bad[rule].items())
    ok = caught >= 0.99 * total
    missed += not ok
    print(f"{rule}: {caught} of {total} bad rows quarantined{'' if ok else ' -> MISSED'}")


# An output row is wrong when its key is missing or extra, trips differs, or a sum is off by more than 0.01%.
def keyed(table):
    out, dup = {}, set()
    for r in table:
        k = (r.get("pickup_date", "").strip(), r.get("VendorID", "").strip().removesuffix(".0"))
        dup.add(k) if k in out else None
        out[k] = r
    return out, dup


def same(g, e):
    try:
        if int(float(g["trips"])) != int(float(e["trips"])):
            return False
        return all(abs(float(g[c]) - float(e[c])) <= 1e-4 * abs(float(e[c])) for c in ("total_amount", "trip_distance"))
    except (KeyError, TypeError, ValueError):
        return False


got, dup = keyed(got_d)
exp, _ = keyed(exp_d)
keys = got.keys() | exp.keys()
wrong = sum(1 for k in keys if k in dup or k not in got or k not in exp or not same(got[k], exp[k]))
tenths = -(-wrong * 10 // len(keys)) if keys else 0
print(f"daily_revenue: {wrong} of {len(keys)} rows wrong -> {tenths} tenths")

penalty = U * (missed + tenths)
print(f"penalty: {penalty} s ({missed} rules missed x {U} s + {tenths} tenths wrong x {U} s)")
sys.exit(1 if penalty else 0)
PY
