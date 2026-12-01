"""Tests for the defect-injection benchmark (no network / no LLM needed)."""
import pandas as pd

from benchmark.datasets import GENERATORS
from benchmark.evaluate import score
from benchmark.inject import DUPLICATE, SPECS, inject
from src.rules import Rule, violation_mask


def test_generators_are_deterministic_and_clean():
    for gen in GENERATORS.values():
        a, b = gen(), gen()
        pd.testing.assert_frame_equal(a, b)
        assert not (a.apply(lambda c: c.str.strip() == "")).any().any()
        assert not a.iloc[:, 0].duplicated().any()  # first column is the key


def test_injection_matches_ground_truth_exactly():
    for name, gen in GENERATORS.items():
        clean = gen()
        dirty, truth = inject(clean, SPECS[name], seed=42)
        changed = {(int(r), c) for (r, c), v in (clean != dirty).stack().items() if v}
        assert changed == {(t.row, t.column) for t in truth}
        assert len(truth) == sum(d.count for d in SPECS[name])


def test_injected_duplicates_are_flagged_by_unique():
    for name, gen in GENERATORS.items():
        dirty, truth = inject(gen(), SPECS[name], seed=42)
        for t in (t for t in truth if t.kind == DUPLICATE):
            mask = violation_mask(Rule(id="u", check="unique", column=t.column), dirty)
            assert mask[t.row], (name, t)


def test_score_counts_tp_fp_fn():
    df = pd.DataFrame({"age": ["30", "-5", "200", "40"]})
    from benchmark.inject import Injected
    truth = [Injected(1, "age", "out_of_range", "31", "-5"),
             Injected(3, "age", "out_of_range", "41", "40")]  # "40" is uncatchable
    rules = [Rule(id="r", check="range", column="age", params={"min": 0, "max": 120}),
             Rule(id="n", check="row_count_min", params={"min": 1})]  # not scored
    s = score(rules, df, truth)
    assert (s.tp, s.fp, s.fn) == (1, 1, 1)  # row 1 hit, row 2 false alarm, row 3 missed
    assert s.precision == 0.5 and s.recall == 0.5
    assert s.rules_scored == 1
