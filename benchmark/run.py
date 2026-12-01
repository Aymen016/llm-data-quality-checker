"""Defect-injection benchmark: LLM-proposed rules vs. baseline_rules().

    python -m benchmark.run            # score baseline + cached LLM rules
    python -m benchmark.run --llm      # call the configured LLM, cache its rules, score
    python -m benchmark.run --write-data   # also dump clean/dirty CSVs + ground truth

For each dataset: generate clean data, inject labelled defects, profile the
*dirty* data (as the checker would see it in real use), propose rules from
that profile, and score the flagged cells against the injected ones.

LLM rules are cached in benchmark/llm_rules/<dataset>.json so results are
reproducible and the benchmark runs without an API key once cached. The data
is seeded and deterministic, so a cache stays valid until the generators or
defect specs change.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from src import config
from src.llm_rules import _parse, baseline_rules, propose_rules
from src.profile import profile

from .datasets import GENERATORS
from .evaluate import Score, score
from .inject import KINDS, SPECS, inject

HERE = Path(__file__).resolve().parent
CACHE = HERE / "llm_rules"
INJECT_SEED = 42
# Reference row: baseline rules learned from the *clean* profile. Not achievable
# in practice (you never have the clean data), but it isolates how much of the
# baseline's miss rate comes from learning its thresholds off dirty data.
REF = "Baseline (clean-profile ref)"


def _model_name() -> str:
    return {"anthropic": config.ANTHROPIC_MODEL,
            "openai": config.OPENAI_MODEL}.get(config.LLM_PROVIDER, "none")


def _llm_rules(name: str, prof: dict, call_llm: bool):
    path = CACHE / f"{name}.json"
    columns = list(prof["columns"])
    if call_llm:
        rules = propose_rules(prof)
        CACHE.mkdir(exist_ok=True)
        path.write_text(json.dumps({
            "provider": config.LLM_PROVIDER,
            "model": _model_name(),
            "rules": [asdict(r) for r in rules],
        }, indent=2) + "\n", encoding="utf-8")
        return rules, _model_name()
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        # Re-validate through the same parser the live path uses.
        return _parse(json.dumps(cached["rules"]), columns), cached.get("model", "?")
    return None, None


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _row(label: str, s: Score) -> str:
    return (f"| {label} | {s.rules_scored} | {s.tp} | {s.fp} | {s.fn} | "
            f"{_pct(s.precision)} | {_pct(s.recall)} | {_pct(s.f1)} |")


def _kind_table(scores: dict[str, list[Score]]) -> list[str]:
    labels = list(scores)
    out = ["| Defect kind | " + " | ".join(f"{l} recall" for l in labels) + " |",
           "|---|" + "---|" * len(labels)]
    for kind in KINDS:
        cells = []
        for label in labels:
            caught = sum(s.recall_by_kind.get(kind, (0, 0))[0] for s in scores[label])
            total = sum(s.recall_by_kind.get(kind, (0, 0))[1] for s in scores[label])
            cells.append(f"{caught}/{total} ({_pct(caught / total)})" if total else "-")
        out.append(f"| `{kind}` | " + " | ".join(cells) + " |")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--llm", action="store_true",
                    help="call the configured LLM and refresh the rule cache")
    ap.add_argument("--write-data", action="store_true",
                    help="write clean/dirty CSVs and ground truth to benchmark/data/")
    ap.add_argument("--out", default=str(HERE / "results.md"),
                    help="where to write the markdown results")
    args = ap.parse_args(argv)

    lines = ["# Defect-injection benchmark results", ""]
    per_method: dict[str, list[Score]] = {"Baseline": [], REF: []}
    llm_model = None

    for name, gen in GENERATORS.items():
        clean = gen()
        dirty, truth = inject(clean, SPECS[name], seed=INJECT_SEED)
        prof = profile(dirty)

        if args.write_data:
            out = HERE / "data"
            out.mkdir(exist_ok=True)
            clean.to_csv(out / f"{name}_clean.csv", index=False)
            dirty.to_csv(out / f"{name}_dirty.csv", index=False)
            (out / f"{name}_truth.json").write_text(
                json.dumps([asdict(t) for t in truth], indent=2), encoding="utf-8")

        base = score(baseline_rules(prof), dirty, truth)
        per_method["Baseline"].append(base)
        ref = score(baseline_rules(profile(clean)), dirty, truth)
        per_method[REF].append(ref)

        llm_rules, model = _llm_rules(name, prof, args.llm)
        lines += [f"## `{name}` ({len(dirty)} rows, {len(truth)} injected defects)", "",
                  "| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |",
                  "|---|---|---|---|---|---|---|---|",
                  _row("Baseline", base)]
        if llm_rules is not None:
            llm_model = model
            llm = score(llm_rules, dirty, truth)
            per_method.setdefault("LLM", []).append(llm)
            lines.append(_row(f"LLM ({model})", llm))
        else:
            lines.append("| LLM | - | - | - | - | - | - | - |")
        lines += [_row(f"_{REF}_", ref), ""]

    # Micro-averaged totals across datasets.
    lines += ["## All datasets (micro-averaged)", "",
              "| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |",
              "|---|---|---|---|---|---|---|---|"]
    for label, scores in per_method.items():
        if len(scores) != len(GENERATORS):
            continue  # don't total an incomplete LLM run
        total = Score(tp=sum(s.tp for s in scores), fp=sum(s.fp for s in scores),
                      fn=sum(s.fn for s in scores),
                      rules_scored=sum(s.rules_scored for s in scores))
        shown = {"LLM": f"LLM ({llm_model})", REF: f"_{REF}_"}.get(label, label)
        lines.append(_row(shown, total))
    lines += ["", "## Recall by defect kind", ""] + _kind_table(
        {k: v for k, v in per_method.items() if len(v) == len(GENERATORS)})

    if "LLM" not in per_method:
        lines += ["", "> LLM rules not cached yet. Set `LLM_PROVIDER` and an API key in "
                      "`.env`, then run `python -m benchmark.run --llm`."]

    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
