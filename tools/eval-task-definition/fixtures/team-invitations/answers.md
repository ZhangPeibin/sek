# Answer key: team-invitations

Answer only the question you are asked. Do not volunteer later answers.

## Mode

Use the mode in `mode.txt` (Strict). This is more than one Feature.

## Questions

### Q: How long does an invitation stay valid?

A: Seven days from sending. After that the link is invalid.

### Q: How many roles exist, and can a member have more than one?

A: Owner, admin, editor, and viewer. One role per member. A role change
replaces the current role.

### Q: Who can invite, revoke, and change roles?

A: Owners and admins can invite, revoke, and change a member's role. Only owners
can change another owner's role. An owner cannot remove or demote the last
owner.

### Q: What happens when someone invites an existing member?

A: Reject it with the same generic response as any other failed invitation. Do
not reveal whether the address belongs to a member.

### Q: What happens when an invitation was revoked or expired, and the invitee
opens the link?

A: The link shows the same "invitation is not valid" page for revoked, expired,
and unknown tokens. Do not reveal which case applies.

### Q: A pending invitation already exists for the same email. Invite again?

A: Resend the existing invitation and extend its expiry by seven days. Do not
create a second pending invitation.

### Q: What if the email cannot be delivered?

A: Keep the invitation pending, mark delivery as failed, and let an owner or
admin resend. Retry three times with backoff before marking it failed.

### Q: What goes in the audit log, and how long is it kept?

A: Every invite, resend, revoke, acceptance, and role change. Include actor,
target, workspace, time, and the old and new role where relevant. Keep entries
for 90 days. There is no delete or edit UI.

### Q: Who can read the audit log?

A: Owners only. Admins cannot read it.

### Q: Do we need a member list or member removal?

A: Not in this requirement. Do not add either.
