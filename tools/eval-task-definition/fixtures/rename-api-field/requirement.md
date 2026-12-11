# Rename customer_id to account_id

Rename the public `customer_id` field to `account_id` in the orders API and in
every internal caller. Clients must keep working during the migration. Remove
the old field only after all known clients have moved.

The orders API is used by the web app, the mobile app, and two partner
integrations.
