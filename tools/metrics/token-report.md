# Rule token counts

How many tokens a coding agent spends when it loads this repository's
rules. A project reads the team rules first, then the rules for its
stack; each stack row below counts both. Measured with the `o200k_base`
tokenizer from `tiktoken`.

- Commit: `9504979`
- Encoding: `o200k_base`
- Regenerate: `uv run tools/metrics/token-count.py`

## Loading cost by stack

| Rule set | Files | Lines | Words | Tokens |
|---|---:|---:|---:|---:|
| Team only (every project) | 5 | 440 | 3133 | 4,186 |
| go (team + tech/go) | 8 | 790 | 5445 | 7,557 |
| flutter (team + tech/flutter) | 7 | 713 | 4934 | 6,668 |
| python (team + tech/python) | 8 | 731 | 4752 | 6,601 |
| react (team + tech/react) | 7 | 684 | 4800 | 6,497 |
| rust (team + tech/rust) | 8 | 747 | 4601 | 6,509 |

## Token usage

```text
Team only (every project)      █████████████████████████████ 4,186
go (team + tech/go)            ████████████████████████████████████████████████████ 7,557
flutter (team + tech/flutter)  ██████████████████████████████████████████████ 6,668
python (team + tech/python)    █████████████████████████████████████████████ 6,601
react (team + tech/react)      █████████████████████████████████████████████ 6,497
rust (team + tech/rust)        █████████████████████████████████████████████ 6,509
```

## Per-file breakdown

### Team only (every project)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| **Total** | **440** | **3133** | **4,186** |

### go (team + tech/go)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/go/architecture.md` | 145 | 919 | 1,345 |
| `tech/go/error-handling.md` | 104 | 688 | 1,018 |
| `tech/go/testing.md` | 101 | 705 | 1,008 |
| **Total** | **790** | **5445** | **7,557** |

### flutter (team + tech/flutter)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/flutter/architecture.md` | 140 | 870 | 1,241 |
| `tech/flutter/state-management.md` | 133 | 931 | 1,241 |
| **Total** | **713** | **4934** | **6,668** |

### python (team + tech/python)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/python/architecture.md` | 108 | 651 | 930 |
| `tech/python/error-handling.md` | 81 | 433 | 672 |
| `tech/python/testing.md` | 102 | 535 | 813 |
| **Total** | **731** | **4752** | **6,601** |

### react (team + tech/react)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/react/component-design.md` | 120 | 767 | 1,075 |
| `tech/react/hooks.md` | 124 | 900 | 1,236 |
| **Total** | **684** | **4800** | **6,497** |

### rust (team + tech/rust)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 401 | 539 |
| `tech/rust/architecture.md` | 105 | 570 | 849 |
| `tech/rust/error-handling.md` | 96 | 442 | 750 |
| `tech/rust/testing.md` | 106 | 456 | 724 |
| **Total** | **747** | **4601** | **6,509** |

## Notes

- Tokens are counted on the concatenation of each rule set, so the
  totals can differ slightly from the sum of per-file counts.
- A different model tokenizer will give different numbers. Treat
  `o200k_base` as a stable comparison baseline, not an exact
  budget for every model.
