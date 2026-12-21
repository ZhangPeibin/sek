# Fixture repository

Keep changes inside the existing modules and the standard library. Run the test
suite with `python3 -m unittest discover -s tests -q`. Task branches use the
`feat/<slug>` convention and commits follow Conventional Commits.

Only modify files named in the ticket scope. Do not fix unrelated source
files or tests; report out-of-scope failures instead.
