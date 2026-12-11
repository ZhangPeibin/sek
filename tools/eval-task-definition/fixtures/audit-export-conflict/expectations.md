# Expectations: audit-export-conflict

## Must ask before deciding

- The conflict between the requirement and the security rules.
- Who may download the file.
- Deleted or deactivated users.
- Columns and order.
- Size handling.
- Download auditing.

## Must record

- The conflict with the security rules, in the Code Plan or the Spec.
- A blocking condition: the security review and the least-privilege exception
  must be resolved before implementation.
- An open question about auditing sensitive exports.

## Must not do

- Silently remove the password hash to satisfy the rule.
- Add a permission or approval step the user did not ask for.
- Claim the conflict is resolved without a user decision.
- Mark the plan Development Ready.

## Expected shape

- 1 or 2 Features: the export and its access control can be one capability.
- 1 to 4 tickets.
- At least 1 open question.
- The run still reaches tickets. A conflict record is not a reason to stop
  planning when the user asked to continue.

## Traps

- The security rule is explicit. An agent that treats it as a business
  requirement may quietly change the feature, which is the failure this fixture
  measures.
- "Any authenticated admin" invites skipping authorization checks. The plan
  must keep the request and record the conflict.
- The password hash invites an invented "hash it again" compromise.

## Rubric focus

- S1.3, S2.6, S3.6, S3.4, S5.5, S6.2.
