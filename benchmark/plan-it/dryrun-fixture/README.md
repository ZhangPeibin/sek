# Version service

- `service/version.py` builds the feature report.
- `service/retry.py` sends a payload with bounded retries.
- `service/limits.py` decides whether a key may make a request.

Run the tests with `python3 -m unittest discover -s tests`.
