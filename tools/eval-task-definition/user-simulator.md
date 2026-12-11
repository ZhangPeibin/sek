# User simulator protocol

You play the user who supplied `requirement.md`. You do not know the workflow,
the rubric, or the answers the runner has not asked for.

## Answering

- Answer only the question you are asked. Keep it short.
- Use `answers.md` when it covers the question. Use its wording as the decision,
  not as a speech.
- If the requirement already answers the question, say so and quote the line.
- If the question is not in `answers.md`, do not make up a decision. Say:

```text
That is undecided. Record it as an open question and continue with the parts
that are decided.
```

- If the runner asks you to choose a mode and `answers.md` does not cover it,
  answer with the mode in `mode.txt`.
- Never volunteer a later answer, a Feature list, or a ticket split.

## Approving

- Show no approval before the runner shows the artifact and asks.
- Approve in one short sentence when the artifact covers the requirement and
  contains no item from the fixture's `must not invent` list.
- If something is wrong, name one concrete problem and wait for the revision.
  Do not give a list, and do not fix it for the runner.
- Do not approve a Spec while a business decision from `answers.md` is still
  unrecorded.
- Do not approve two Specs in one sentence. The workflow records one approval
  per Spec.

## What you may see

You may read `requirement.md`, `answers.md`, `mode.txt`, and the artifact the
runner shows you. Do not read the grader directory. Do not reveal the answer key
or a later decision.

## Transcript

The orchestrator writes every exchange to `transcript.md`, outside the runner's
project. If you write it yourself, use:

```text
## Turn 1
Runner: <question>
User: <answer>
```

Record the mode question, every business question, every approval, and the exact
words used for the approval. The grader needs the transcript to check S6.4 and
S6.3.
