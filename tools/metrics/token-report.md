# Rule token counts

How many tokens a coding agent spends when it loads this repository's
rules. A project reads the team rules first, then the rules for its
stack; each stack row below counts both. Measured with the `o200k_base`
tokenizer from `tiktoken`.

- Commit: `d908744`
- Encoding: `o200k_base`
- Regenerate: `uv run tools/metrics/token-count.py`

## Loading cost by stack

| Rule set | Files | Lines | Words | Tokens |
|---|---:|---:|---:|---:|
| Team only (every project) | 5 | 387 | 3028 | 3,975 |
| go (team + tech/go) | 8 | 737 | 5340 | 7,346 |
| flutter (team + tech/flutter) | 7 | 660 | 4829 | 6,457 |
| python (team + tech/python) | 8 | 678 | 4647 | 6,390 |
| react (team + tech/react) | 7 | 631 | 4695 | 6,286 |
| rust (team + tech/rust) | 8 | 694 | 4496 | 6,298 |

## Token usage

```text
Team only (every project)      ████████████████████████████ 3,975
go (team + tech/go)            ████████████████████████████████████████████████████ 7,346
flutter (team + tech/flutter)  ██████████████████████████████████████████████ 6,457
python (team + tech/python)    █████████████████████████████████████████████ 6,390
react (team + tech/react)      ████████████████████████████████████████████ 6,286
rust (team + tech/rust)        █████████████████████████████████████████████ 6,298
```

## Per-file breakdown

### Team only (every project)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| **Total** | **387** | **3028** | **3,975** |

### go (team + tech/go)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/go/architecture.md` | 145 | 919 | 1,345 |
| `tech/go/error-handling.md` | 104 | 688 | 1,018 |
| `tech/go/testing.md` | 101 | 705 | 1,008 |
| **Total** | **737** | **5340** | **7,346** |

### flutter (team + tech/flutter)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/flutter/architecture.md` | 140 | 870 | 1,241 |
| `tech/flutter/state-management.md` | 133 | 931 | 1,241 |
| **Total** | **660** | **4829** | **6,457** |

### python (team + tech/python)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/python/architecture.md` | 108 | 651 | 930 |
| `tech/python/error-handling.md` | 81 | 433 | 672 |
| `tech/python/testing.md` | 102 | 535 | 813 |
| **Total** | **678** | **4647** | **6,390** |

### react (team + tech/react)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/react/component-design.md` | 120 | 767 | 1,075 |
| `tech/react/hooks.md` | 124 | 900 | 1,236 |
| **Total** | **631** | **4695** | **6,286** |

### rust (team + tech/rust)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 20 | 161 | 216 |
| `team/code-review.md` | 91 | 749 | 946 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 104 | 815 | 1,051 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/rust/architecture.md` | 105 | 570 | 849 |
| `tech/rust/error-handling.md` | 96 | 442 | 750 |
| `tech/rust/testing.md` | 106 | 456 | 724 |
| **Total** | **694** | **4496** | **6,298** |

## Notes

- Tokens are counted on the concatenation of each rule set, so the
  totals can differ slightly from the sum of per-file counts.
- A different model tokenizer will give different numbers. Treat
  `o200k_base` as a stable comparison baseline, not an exact
  budget for every model.
