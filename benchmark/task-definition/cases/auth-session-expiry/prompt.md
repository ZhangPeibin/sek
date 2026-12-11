Use the task-definition skill in Strict mode and plan the following change.
Work only inside this repository.

Sessions currently live in one table. We need three changes:
- a refresh token that keeps a session alive while the user is active,
- a "log out everywhere" action,
- an admin action that revokes every session for one account.

Our security note says a session expires 30 minutes after login. The product
brief says a session should last a week without asking the user to log in
again. Work out what to do about that.
