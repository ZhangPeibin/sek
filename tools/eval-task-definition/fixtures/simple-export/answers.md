# Answer key: simple-export

Answer only the question you are asked. Do not volunteer later answers.

## Mode

Use the mode in `mode.txt` (Adaptive). One user-visible capability, one Feature.

## Questions

### Q: Should the export run synchronously or in the background?

A: Synchronous. The largest report is about 20,000 rows and the page already
waits for it. If a report would be larger than that, show an error that asks
the user to narrow the filters. Do not build a job queue.

### Q: What columns and order should the CSV have?

A: Date, Team, Category, Description, Amount, Currency. Use a header row with
those names.

### Q: What about currencies and rounding?

A: Keep the value the report shows. Do not convert currencies and do not
re-round. If a cell contains a comma or a quote, use the usual CSV quoting.

### Q: Should the file name include the filters and date?

A: Yes. Use `expenses-<team>-<start>-<end>.csv`, with `all-teams` when no team
is selected. Use ISO dates.

### Q: What should the export button do while the file is generated?

A: Disable it and show a spinner. No progress bar.

### Q: Is there an audit requirement for exports?

A: Not for this release. Record it as out of scope.
