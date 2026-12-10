# Rule token counts

How many tokens a coding agent spends when it loads this repository's
rules. A project reads the team rules first, then the rules for its
stack; each stack row below counts both. Measured with the `o200k_base`
tokenizer from `tiktoken`.

- Commit: `73afe46`
- Encoding: `o200k_base`
- Regenerate: `uv run tools/metrics/token-count.py`

## Loading cost by stack

| Rule set | Files | Lines | Words | Tokens |
|---|---:|---:|---:|---:|
| Team only (every project) | 6 | 526 | 3522 | 4,776 |
| go (team + rules/tech/go) | 9 | 876 | 5834 | 8,147 |
| flutter (team + rules/tech/flutter) | 9 | 901 | 6094 | 8,390 |
| python (team + rules/tech/python) | 9 | 825 | 5205 | 7,282 |
| react (team + rules/tech/react) | 9 | 867 | 5954 | 8,197 |
| rust (team + rules/tech/rust) | 9 | 833 | 4990 | 7,099 |

## Token usage

```text
Team only (every project)      ██████████████████████████████ 4,776
go (team + rules/tech/go)      ██████████████████████████████████████████████████ 8,147
flutter (team + rules/tech/flutter) ████████████████████████████████████████████████████ 8,390
python (team + rules/tech/python) █████████████████████████████████████████████ 7,282
react (team + rules/tech/react) ███████████████████████████████████████████████████ 8,197
rust (team + rules/tech/rust)  ████████████████████████████████████████████ 7,099
```

## Per-file breakdown

### Team only (every project)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| **Total** | **526** | **3522** | **4,776** |

### go (team + rules/tech/go)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| `rules/tech/go/architecture.md` | 145 | 919 | 1,345 |
| `rules/tech/go/error-handling.md` | 104 | 688 | 1,018 |
| `rules/tech/go/testing.md` | 101 | 705 | 1,008 |
| **Total** | **876** | **5834** | **8,147** |

### flutter (team + rules/tech/flutter)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| `rules/tech/flutter/architecture.md` | 140 | 870 | 1,241 |
| `rules/tech/flutter/state-management.md` | 133 | 931 | 1,241 |
| `rules/tech/flutter/testing.md` | 102 | 771 | 1,132 |
| **Total** | **901** | **6094** | **8,390** |

### python (team + rules/tech/python)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| `rules/tech/python/architecture.md` | 116 | 715 | 1,021 |
| `rules/tech/python/error-handling.md` | 81 | 433 | 672 |
| `rules/tech/python/testing.md` | 102 | 535 | 813 |
| **Total** | **825** | **5205** | **7,282** |

### react (team + rules/tech/react)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| `rules/tech/react/component-design.md` | 120 | 767 | 1,075 |
| `rules/tech/react/hooks.md` | 124 | 900 | 1,236 |
| `rules/tech/react/testing.md` | 97 | 765 | 1,110 |
| **Total** | **867** | **5954** | **8,197** |

### rust (team + rules/tech/rust)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `rules/team/ai-engineering-rules.md` | 93 | 540 | 730 |
| `rules/team/code-review.md` | 74 | 497 | 665 |
| `rules/team/code-style.md` | 86 | 394 | 566 |
| `rules/team/git.md` | 105 | 902 | 1,223 |
| `rules/team/security.md` | 101 | 793 | 1,037 |
| `rules/team/testing.md` | 67 | 396 | 555 |
| `rules/tech/rust/architecture.md` | 105 | 570 | 849 |
| `rules/tech/rust/error-handling.md` | 96 | 442 | 750 |
| `rules/tech/rust/testing.md` | 106 | 456 | 724 |
| **Total** | **833** | **4990** | **7,099** |

## Notes

- Tokens are counted on the concatenation of each rule set, so the
  totals can differ slightly from the sum of per-file counts.
- A different model tokenizer will give different numbers. Treat
  `o200k_base` as a stable comparison baseline, not an exact
  budget for every model.
