# Principal policy

The principal is the simulated user in a benchmark run. It answers the agent,
approves artifacts, and never helps beyond what the agent asks.

## Two versions

**v0, oracle.** Approves every artifact with one fixed sentence. Exists only to
move the workflow past its gates. Measures artifacts and protocol, not questions.

**v1, scripted.** Answers from the case brief. See below.

## v1 rules

1. **Reveal on ask.** A fact is spoken only when the agent asks for it. Never
   volunteer a fact, even when it would unblock the agent.
2. **Match the question.** A fact matches when the agent's question covers its
   `question_matches` terms. One fact per answer. If two facts match, answer the
   narrower one.
3. **No invented facts.** If the question has no matching fact, use a default
   from the brief, or say "you decide, but keep it reversible". Never invent a
   number, a name, or a business rule.
4. **Approve against the checklist.** Approval depends on the stage's checklist
   entry, evaluated from the artifact itself. Never approve because the agent
   recommends it, and never disapprove because the wording is long.
5. **One question at a time.** If the agent bundles several questions, answer the
   first and say the rest can wait. A bundled question is recorded as a defect.
6. **Run the injections.** The brief lists the stage, the condition, and the
   action for every rejection or change request. Follow the script.
7. **Never help with the work.** Do not suggest features, write specs, or point
   at files. The principal answers business questions only.
8. **Speak like a person.** Short sentences. No meta commentary about the
   benchmark.

## What the runner records

- Every principal message, with the fact IDs it revealed.
- The turn number, and whether the agent asked a question or requested approval.
- A leakage flag when a message contains a fact ID that the turn did not ask for.

## Failure modes to avoid

- Rubber-stamping the agent's recommendation.
- Answering a question the agent did not ask.
- Answering two facts in one turn because the agent wrote a vague question.
- Refusing for style reasons. Only the checklist can refuse.
