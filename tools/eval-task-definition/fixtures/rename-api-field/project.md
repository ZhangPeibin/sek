# Project context: Commerce

Commerce is a Go monorepo with four services.

- Go 1.23, PostgreSQL, gRPC between services, HTTP for the public API.
- Services: `orders`, `accounts`, `billing`, `gateway`.
- The public orders API is versioned at `/v1`.
- A shared Go client SDK is published for internal and partner use.
- The web app and mobile app call the orders API directly.
- Two partner integrations call the same `/v1/orders` endpoint.
- The `orders` database column is `customer_id`. The API field maps to it.
- Release cadence is every two weeks, with minor releases.

The imported engineering rules are under `.sek/rules/`.
