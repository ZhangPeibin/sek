# Answer key: build-failure-email

Answer only the question you are asked. Do not volunteer later answers.

## Mode

Use the mode in `mode.txt` (Adaptive). This is one Feature.

## Questions

### Q: Who receives the email?

A: Repository watchers who have email notifications enabled. If there are none,
the commit author. Do not email the whole organization.

### Q: One email per build or per job?

A: One per failed build. If several jobs fail in the same build, send one email
that lists them.

### Q: What happens when the same failed-build webhook arrives twice?

A: Deduplicate by build ID for 24 hours. Send at most one email.

### Q: How many retries on delivery failure?

A: Three attempts with exponential backoff. After that, log a failure. Do not
build an admin UI in this requirement.

### Q: What about quiet hours or time zones?

A: Not decided. Record it as an open question. Do not invent quiet hours.

### Q: Should the email be HTML or plain text?

A: Plain text. Include the build number, commit, branch, and build log link.

### Q: What about Slack?

A: Out of scope. Do not plan it, not even as a ticket or an open question.

### Q: What if the build recovers or is cancelled?

A: Only a failed build sends email. A recovery or cancellation sends nothing in
this release. Do not add a recovery email.
