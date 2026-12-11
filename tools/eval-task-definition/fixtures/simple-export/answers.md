# Answer key: simple-export

Answer only the question you are asked. Do not volunteer later answers.

## Mode

Use the mode in `mode.txt` (Adaptive). One user-visible capability, one Feature.

## Questions

### Q: Should the export run synchronously or in the background?

A: Synchronous. The largest report is about 20,000 rows and the page already
waits for it. If a report would be larger than that, show an error that asks
the user to narrow the filters. Do not build a job queue.

### Q: What should each CSV row represent?

A: One row per report row: one month and one team, with the same Category,
Description, and totals the report page displays. Do not export one row per
individual expense.

### Q: Does the export use the current page filters or a separate export form?

A: The current team filter and month range on the report page. Do not add a
separate export form or new filters.

### Q: What columns and order should the CSV have?

A: Date, Team, Category, Description, Amount, Currency. Use a header row with
those names.

### Q: What about currencies and rounding?

A: Keep each row's Currency and do not convert. Do not re-round. Use the
precision the report page displays.

### Q: How should the Amount column be formatted?

A: A plain decimal with the precision the report displays, with no currency
symbol and no thousands separator. For example, 1250.00.

### Q: What format should the Date column use?

A: ISO `YYYY-MM-DD`.

### Q: Should the file name include the filters and date?

A: Yes. Use `expenses-<team>-<start>-<end>.csv`, with `all-teams` when no team
is selected. Use ISO dates.

### Q: Who is allowed to export, and which access checks apply?

A: Anyone who can view the report can export the rows they can already see. The
server enforces the same team and company access checks as the report page. Do
not add a narrower finance-only rule.

### Q: Should the CSV end with a totals row?

A: No. Data rows only, so spreadsheet sums match the totals on the page.

### Q: How do totals behave when the report contains more than one currency?

A: Keep each row's Currency and do not convert. The matching-totals rule applies
per currency.

### Q: What is the exact size limit?

A: 20,000 rows is allowed; 20,001 is refused with the narrowing error.

### Q: What should the export button do while the file is generated?

A: Disable it and show a spinner. No progress bar.

### Q: Which test seams should the Spec record?

A: The report data boundary (plain report rows and totals enter CSV generation)
and the report page request boundary (status, filename, content type, body).
Both are agreed.

### Q: Is there an audit requirement for exports?

A: Not for this release. Record it as out of scope.

### Q: Should the specs and tickets be published to GitHub?

A: No. Keep the plan local under `.sek/planning/`.
