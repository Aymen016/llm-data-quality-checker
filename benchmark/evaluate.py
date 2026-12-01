"""Score a ruleset against injected ground truth at cell level.

A cell (row, column) is *flagged* if any column-level rule on that column
marks the row as violating. Against the injected cells:

  TP  flagged and injected
  FP  flagged but clean (the rule is too strict, or wrong)
  FN  injected but not flagged (no rule caught it)

Table-level rules (row_count_min) have no cells and are not scored.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

from src.rules import Rule, violation_mask

from .inject import KINDS, Injected


@dataclass
class Score:
    tp: int
    fp: int
    fn: int
    recall_by_kind: dict[str, tuple[int, int]] = field(default_factory=dict)  # kind -> (caught, total)
    rules_scored: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def flagged_cells(rules: list[Rule], df: pd.DataFrame) -> set[tuple[int, str]]:
    cells: set[tuple[int, str]] = set()
    for rule in rules:
        if rule.check == "row_count_min":
            continue
        mask = violation_mask(rule, df)
        cells.update((int(i), rule.column) for i in mask[mask].index)
    return cells


def score(rules: list[Rule], df: pd.DataFrame, truth: list[Injected]) -> Score:
    flagged = flagged_cells(rules, df)
    truth_cells = {(t.row, t.column) for t in truth}

    totals = Counter(t.kind for t in truth)
    caught = Counter(t.kind for t in truth if (t.row, t.column) in flagged)

    return Score(
        tp=len(flagged & truth_cells),
        fp=len(flagged - truth_cells),
        fn=len(truth_cells - flagged),
        recall_by_kind={k: (caught[k], totals[k]) for k in KINDS if totals[k]},
        rules_scored=sum(r.check != "row_count_min" for r in rules),
    )
