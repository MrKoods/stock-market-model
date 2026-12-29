---
name: weekly-review
description: Write the weekly review of the forecast record, AI costs and failures. Use when asked for the weekly review or how the system is doing.
---
1. Run `smm record`. If it isn't intact, stop and report only that.
2. Run `smm costs`, and read `state/traces.jsonl` for failed calls this week.
3. List what changed in the record this week: new, graded and voided forecasts, with reasons.
4. Write at most one page:
   - **In one line:** healthy, or what needs attention.
   - **Record:** open, graded and void counts, and this week's changes.
   - **AI calls:** number, failures and cost, compared with last week if known.
   - **One thing to fix,** or "nothing".

Don't draw a conclusion about beating the market from graded forecasts. The past-deals test decides that. Give counts with
every percentage.
