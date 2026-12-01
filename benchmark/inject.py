"""Inject known defects into a clean DataFrame and record exactly where.

Ground truth is a set of (row_index, column) cells plus the defect kind, so
the evaluator can score at cell level and break recall down by defect kind.
Each cell gets at most one defect.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

import pandas as pd

# Defect kinds. Every one is expressible in the engine's check vocabulary,
# so a perfect ruleset could reach 100% recall.
NULL = "null"                 # blank a required value              -> not_null
DUPLICATE = "duplicate"       # copy an earlier row's key           -> unique
OUT_OF_RANGE = "out_of_range" # implausible number (-5, 999, ...)   -> range
NOT_NUMERIC = "not_numeric"   # "N/A", "abc" in a numeric column    -> range
CATEGORY = "category_variant" # "USA" / "us" for "US"               -> allowed_values
FORMAT = "bad_format"         # "bob@", "2023/01/05"                -> regex

KINDS = [NULL, DUPLICATE, OUT_OF_RANGE, NOT_NUMERIC, CATEGORY, FORMAT]


@dataclass(frozen=True)
class Defect:
    column: str
    kind: str
    count: int
    values: tuple = ()  # candidate replacement values; unused for null/duplicate


@dataclass
class Injected:
    row: int
    column: str
    kind: str
    original: str
    value: str


NOT_NUMERIC_VALUES = ("N/A", "abc", "unknown", "12,5", "--")

# Per dataset: which defects to inject. Counts are out of 500 rows.
SPECS: dict[str, list[Defect]] = {
    "customers": [
        Defect("customer_id", NULL, 4),
        Defect("customer_id", DUPLICATE, 6),
        Defect("email", NULL, 5),
        Defect("email", FORMAT, 8, ("bob@", "alice.example.com", "carol@@mail.com",
                                    "dan at corp.io", "erin@inbox")),
        Defect("age", OUT_OF_RANGE, 6, ("-5", "999", "-1", "150", "-30")),
        Defect("age", NOT_NUMERIC, 3, NOT_NUMERIC_VALUES),
        Defect("country", CATEGORY, 10, ("USA", "United States", "us", "U.K.",
                                         "england", "Deutschland", "canada")),
        Defect("signup_date", FORMAT, 6, ("2023/01/05", "05-01-2023", "Jan 5 2023",
                                          "20230105")),
        Defect("amount_spent", OUT_OF_RANGE, 5, ("-50.00", "-0.01", "-1200.00")),
    ],
    "orders": [
        Defect("order_id", DUPLICATE, 6),
        Defect("order_id", FORMAT, 5, ("ORD100123", "ord-100555", "100777", "ORD-12")),
        Defect("customer_id", NULL, 6),
        Defect("order_date", FORMAT, 6, ("2023/03/04", "04.03.2023", "March 4, 2023")),
        Defect("status", CATEGORY, 10, ("Shipped", "DELIVERED", "canceled", "Pending ",
                                        "in transit")),
        Defect("quantity", OUT_OF_RANGE, 6, ("0", "-2", "5000", "-1")),
        Defect("quantity", NOT_NUMERIC, 3, NOT_NUMERIC_VALUES),
        Defect("unit_price", OUT_OF_RANGE, 5, ("-9.99", "-0.50", "-120.00")),
        Defect("currency", CATEGORY, 6, ("usd", "US$", "Euro", "£")),
    ],
    "sensors": [
        Defect("reading_id", DUPLICATE, 5),
        Defect("sensor_id", NULL, 5),
        Defect("sensor_id", FORMAT, 5, ("S1", "s-03", "S-1", "sensor-07")),
        Defect("timestamp", FORMAT, 6, ("2024-05-01 12:00", "01/05/2024 12:00",
                                        "1714564800")),
        Defect("temperature_c", OUT_OF_RANGE, 6, ("-273.0", "999.9", "120.0", "-80.0")),
        Defect("temperature_c", NOT_NUMERIC, 3, NOT_NUMERIC_VALUES),
        Defect("humidity_pct", OUT_OF_RANGE, 6, ("-4.0", "104.5", "250.0")),
        Defect("status", CATEGORY, 8, ("OK", "Fault", "error", "degraded ", "offline")),
    ],
}


def inject(df: pd.DataFrame, spec: list[Defect], seed: int = 0
           ) -> tuple[pd.DataFrame, list[Injected]]:
    """Return a corrupted copy of `df` and the list of injected cells."""
    rng = random.Random(seed)
    dirty = df.copy()
    used: set[tuple[int, str]] = set()
    truth: list[Injected] = []

    # Duplicates go last so no later defect overwrites the cell they copied.
    for d in sorted(spec, key=lambda d: d.kind == DUPLICATE):
        free = [i for i in df.index if (i, d.column) not in used]
        # Duplicates copy an earlier row's value, so the injected cell is the
        # later occurrence -- the one `unique` flags. Skip row 0 (no earlier row).
        if d.kind == DUPLICATE:
            free = [i for i in free if i > 0]
        rows = rng.sample(free, d.count)
        for i in sorted(rows):
            original = dirty.at[i, d.column]
            if d.kind == NULL:
                value = ""
            elif d.kind == DUPLICATE:
                # copy from an earlier row that was not itself corrupted
                sources = [j for j in range(i) if (j, d.column) not in used]
                value = dirty.at[rng.choice(sources), d.column]
            else:
                value = rng.choice(d.values)
            dirty.at[i, d.column] = value
            used.add((i, d.column))
            truth.append(Injected(i, d.column, d.kind, original, value))

    return dirty, truth
