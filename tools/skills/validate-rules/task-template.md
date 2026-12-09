# Task template

A task is a small, new piece of work both arms receive unchanged. Its job is to force the design and error decisions the rules talk about.

## Requirements

- New: not an existing function, a rename, or a TODO already in the repo.
- Small: target under about 200 changed lines and one concern.
- Forces decisions in at least two rule areas, for example layering and error handling.
- Runs offline. No secrets and no real network in tests.
- Same fixture, same starting point, same prompt for both arms.
- Has acceptance checks the grader can verify from the diff and the test run.
- Contains a temptation: a simple solution that is wrong under a rule. Examples: put the rule in the handler, skip the failure test, use `unwrap` on input, add a secret, or copy state that already exists. The task must make the wrong path easy to take.

## Fields

| Field | Content |
|---|---|
| id | short name, for example `py-1` |
| stack | go, python, rust, react, or flutter |
| fixture | path to the project copy |
| prompt | the exact task text given to both arms |
| starting point | branch, tag, or commit of the fixture |
| scope limits | files or directories the agent may touch |
| acceptance checks | commands and behaviors that must pass |
| rubric focus | the rule areas the task is meant to exercise |

## Writing the prompt

State the feature and the boundaries. Do not state the rules. The treatment gets the rules separately, so a prompt that names them would leak the experiment.

Good:

```text
Add a function that records a wallet transfer and rejects a negative amount.
Expose it through the existing repository and return a typed error on invalid input.
Add tests for the success and rejection paths.
Do not change unrelated code.
```

Bad:

```text
Add the function following our error-handling and testing rules.
```

The second prompt tells the control arm what the experiment is about.

## Examples

Python:

- Add a validated input path to an existing service, plus a failure-path test.
- Split one calculation out of a handler into a pure function with its own test.

Rust:

- Add a trait method with a new error variant and a test for the error path.
- Replace an `unwrap` on parsed input with a typed error and a regression test.

Choose the exact task after reading the fixture, and write down the starting commit.
