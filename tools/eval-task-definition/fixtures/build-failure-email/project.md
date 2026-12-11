# Project context: Builds

Builds is a Python service that receives CI events and sends notifications.

- Python 3.12, FastAPI, PostgreSQL, Redis for short-lived counters.
- The service already receives CI webhooks and stores build records.
- The `mailer` module sends transactional email.
- The repository model already has watchers and their email preferences.
- The admin app is a separate React application. No admin change is requested.
- Tests use pytest and a local Redis test double.

The imported engineering rules are under `.sek/rules/`.
