# Defect-injection benchmark results

## `customers` (500 rows, 53 injected defects)

| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| Baseline | 8 | 3 | 0 | 50 | 100% | 6% | 11% |
| LLM | - | - | - | - | - | - | - |
| _Baseline (clean-profile ref)_ | 13 | 44 | 0 | 9 | 100% | 83% | 91% |

## `orders` (500 rows, 53 injected defects)

| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| Baseline | 11 | 3 | 0 | 50 | 100% | 6% | 11% |
| LLM | - | - | - | - | - | - | - |
| _Baseline (clean-profile ref)_ | 13 | 42 | 0 | 11 | 100% | 79% | 88% |

## `sensors` (500 rows, 44 injected defects)

| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| Baseline | 10 | 3 | 0 | 41 | 100% | 7% | 13% |
| LLM | - | - | - | - | - | - | - |
| _Baseline (clean-profile ref)_ | 13 | 41 | 0 | 3 | 100% | 93% | 96% |

## All datasets (micro-averaged)

| Rules | # rules | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| Baseline | 29 | 9 | 0 | 141 | 100% | 6% | 11% |
| _Baseline (clean-profile ref)_ | 39 | 127 | 0 | 23 | 100% | 85% | 92% |

## Recall by defect kind

| Defect kind | Baseline recall | Baseline (clean-profile ref) recall |
|---|---|---|
| `null` | 0/20 (0%) | 20/20 (100%) |
| `duplicate` | 0/17 (0%) | 17/17 (100%) |
| `out_of_range` | 0/34 (0%) | 31/34 (91%) |
| `not_numeric` | 9/9 (100%) | 9/9 (100%) |
| `category_variant` | 0/34 (0%) | 34/34 (100%) |
| `bad_format` | 0/36 (0%) | 16/36 (44%) |

> LLM rules not cached yet. Set `LLM_PROVIDER` and an API key in `.env`, then run `python -m benchmark.run --llm`.
