import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

if len(sys.argv) > 1:
    DATABASE_URL = sys.argv[1]
else:
    DATABASE_URL = os.environ.get("DATABASE_URL") or f"sqlite:///{Path(__file__).resolve().parents[1] / 'transport_lr.db'}"
engine = create_engine(DATABASE_URL)

query = text(
    "SELECT c.id, c.name, c.subscription_status, c.trial_started_at, c.trial_ends_at, c.trial_lr_limit, "
    "COALESCE(lr.lr_count, 0) AS lr_count FROM companies c "
    "LEFT JOIN (SELECT company_id, COUNT(*) AS lr_count FROM lorry_receipts GROUP BY company_id) lr "
    "ON lr.company_id = c.id ORDER BY c.id"
)

with engine.connect() as conn:
    rows = conn.execute(query).mappings().all()

print("id | name | subscription_status | trial_started_at | trial_ends_at | trial_lr_limit | lr_count")
print("-" * 120)
for row in rows:
    print(
        f"{row['id']} | {row['name']} | {row['subscription_status']} | "
        f"{row['trial_started_at']} | {row['trial_ends_at']} | {row['trial_lr_limit']} | {row['lr_count']}"
    )

blocked = [
    row for row in rows
    if row["lr_count"] > 0
    and row["subscription_status"] == "TRIAL"
    and row["trial_started_at"] is None
]

if blocked:
    print()
    print("PRE-DEPLOY CHECK FAILED: companies with LRs are still TRIAL without trial_started_at:")
    for row in blocked:
        print(f"  id={row['id']} name={row['name']} lr_count={row['lr_count']}")
    print("Set trial_started_at or change subscription_status before first real client.")
    sys.exit(1)

print()
print("PRE-DEPLOY CHECK OK: no TRIAL company with LRs lacks trial_started_at.")
sys.exit(0)
