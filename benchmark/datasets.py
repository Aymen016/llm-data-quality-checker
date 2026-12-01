"""Clean synthetic datasets for the defect-injection benchmark.

Each generator is seeded and uses only `random.Random`, so the same seed
always yields byte-identical data. That keeps cached LLM rules valid for the
data they were proposed against.

Every value here is "clean" by construction: no blanks, no duplicate keys,
plausible numbers, consistent categories and formats. Any cell a rule flags
in the clean data is therefore a false positive.
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

import pandas as pd

FIRST = ["alice", "bob", "carol", "dan", "erin", "frank", "grace", "heidi",
         "ivan", "judy", "mallory", "niaj", "olivia", "peggy", "rupert", "sybil",
         "trent", "victor", "walter", "yara"]
DOMAINS = ["example.com", "mail.com", "corp.io", "inbox.org"]


def _date(rng: random.Random, start: date, days: int) -> date:
    return start + timedelta(days=rng.randrange(days))


def customers(n: int = 500, seed: int = 1) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        name = rng.choice(FIRST)
        rows.append({
            "customer_id": str(10000 + i),
            "email": f"{name}.{i}@{rng.choice(DOMAINS)}",
            "age": str(rng.randint(18, 85)),
            "country": rng.choice(["US", "UK", "Canada", "Germany", "France"]),
            "signup_date": _date(rng, date(2021, 1, 1), 1000).isoformat(),
            "amount_spent": f"{rng.uniform(0, 4000):.2f}",
        })
    return pd.DataFrame(rows)


def orders(n: int = 500, seed: int = 2) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        rows.append({
            "order_id": f"ORD-{100000 + i}",
            "customer_id": str(rng.randint(10000, 10499)),
            "order_date": _date(rng, date(2023, 1, 1), 600).isoformat(),
            "status": rng.choice(["pending", "shipped", "delivered", "cancelled", "returned"]),
            "quantity": str(rng.randint(1, 20)),
            "unit_price": f"{rng.uniform(1, 400):.2f}",
            "currency": rng.choice(["USD", "EUR", "GBP"]),
        })
    return pd.DataFrame(rows)


def sensors(n: int = 500, seed: int = 3) -> pd.DataFrame:
    rng = random.Random(seed)
    start = datetime(2024, 5, 1)
    rows = []
    for i in range(n):
        rows.append({
            "reading_id": str(i + 1),
            "sensor_id": f"S-{rng.randint(1, 12):02d}",
            "timestamp": (start + timedelta(minutes=15 * i)).strftime("%Y-%m-%dT%H:%M:%S"),
            "temperature_c": f"{rng.uniform(-5, 40):.1f}",
            "humidity_pct": f"{rng.uniform(10, 95):.1f}",
            "status": rng.choice(["ok", "ok", "ok", "degraded", "fault"]),
        })
    return pd.DataFrame(rows)


GENERATORS = {"customers": customers, "orders": orders, "sensors": sensors}
