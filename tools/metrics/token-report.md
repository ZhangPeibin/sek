# Rule token counts

How many tokens a coding agent spends when it loads this repository's
rules. A project reads the team rules first, then the rules for its
stack; each stack row below counts both. Measured with the `o200k_base`
tokenizer from `tiktoken`.

- Commit: `57ccfaa`
- Encoding: `o200k_base`
- Regenerate: `uv run tools/metrics/token-count.py`

## Loading cost by stack

| Rule set | Files | Lines | Words | Tokens |
|---|---:|---:|---:|---:|
| Team only (every project) | 5 | 440 | 3128 | 4,202 |
| go (team + tech/go) | 8 | 790 | 5440 | 7,573 |
| flutter (team + tech/flutter) | 8 | 815 | 5700 | 7,816 |
| python (team + tech/python) | 8 | 731 | 4747 | 6,617 |
| react (team + tech/react) | 8 | 781 | 5560 | 7,623 |
| rust (team + tech/rust) | 8 | 747 | 4596 | 6,525 |

## Token usage

```text
Team only (every project)      ████████████████████████████ 4,202
go (team + tech/go)            ██████████████████████████████████████████████████ 7,573
flutter (team + tech/flutter)  ████████████████████████████████████████████████████ 7,816
python (team + tech/python)    ████████████████████████████████████████████ 6,617
react (team + tech/react)      ███████████████████████████████████████████████████ 7,623
rust (team + tech/rust)        ███████████████████████████████████████████ 6,525
```

## Per-file breakdown

### Team only (every project)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| **Total** | **440** | **3128** | **4,202** |

### go (team + tech/go)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| `tech/go/architecture.md` | 145 | 919 | 1,345 |
| `tech/go/error-handling.md` | 104 | 688 | 1,018 |
| `tech/go/testing.md` | 101 | 705 | 1,008 |
| **Total** | **790** | **5440** | **7,573** |

### flutter (team + tech/flutter)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| `tech/flutter/architecture.md` | 140 | 870 | 1,241 |
| `tech/flutter/state-management.md` | 133 | 931 | 1,241 |
| `tech/flutter/testing.md` | 102 | 771 | 1,132 |
| **Total** | **815** | **5700** | **7,816** |

### python (team + tech/python)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| `tech/python/architecture.md` | 108 | 651 | 930 |
| `tech/python/error-handling.md` | 81 | 433 | 672 |
| `tech/python/testing.md` | 102 | 535 | 813 |
| **Total** | **731** | **4747** | **6,617** |

### react (team + tech/react)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| `tech/react/component-design.md` | 120 | 767 | 1,075 |
| `tech/react/hooks.md` | 124 | 900 | 1,236 |
| `tech/react/testing.md` | 97 | 765 | 1,110 |
| **Total** | **781** | **5560** | **7,623** |

### rust (team + tech/rust)

| File | Lines | Words | Tokens |
|---|---:|---:|---:|
| `team/ai-engineering-rules.md` | 93 | 540 | 726 |
| `team/code-review.md` | 74 | 497 | 661 |
| `team/git.md` | 105 | 902 | 1,223 |
| `team/security.md` | 101 | 793 | 1,037 |
| `team/testing.md` | 67 | 396 | 555 |
| `tech/rust/architecture.md` | 105 | 570 | 849 |
| `tech/rust/error-handling.md` | 96 | 442 | 750 |
| `tech/rust/testing.md` | 106 | 456 | 724 |
| **Total** | **747** | **4596** | **6,525** |

## Notes

- Tokens are counted on the concatenation of each rule set, so the
  totals can differ slightly from the sum of per-file counts.
- A different model tokenizer will give different numbers. Treat
  `o200k_base` as a stable comparison baseline, not an exact
  budget for every model.
