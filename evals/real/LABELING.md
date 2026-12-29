# How the answer key is made

One labeler reads each filing in full text and records the facts below, each with a quote. The labeler is a stronger AI
model working alone. It never sees the reader's answers. Code then checks that every quote is in the filing. Where the key
and the reader differ, a second labeler decides from the filing without being told which answer came from where.

**These are AI labels backed by quotes, not a human's.** The owner spot-checks some of them.

For each filing write one JSON object. Every fact is `{"value": ..., "quote": "..."}`. The quote is copied exactly, under
400 characters, no "...". If the filing doesn't state the fact, use `{"value": null, "quote": null}` and never guess.

| Fact | Meaning |
|---|---|
| `is_target` | true if the filer is the company being bought (its own shareholders are paid out or swap their shares in a deal to be acquired). false if it is the buyer. null if there is no company being bought (asset sale, liquidation, reorganization, internal merger, fund merger); say what it is in `note` |
| `consideration` | what one ordinary public target share gets: `cash`, `stock`, `cash_and_stock` (every share gets both, or that is the standard package) or `election` (cash OR stock, holder's choice, prorated to a fixed overall mix) |
| `cash_per_share` | dollars per share under the latest terms. 0 if none. For an election, the cash choice |
| `stock_ratio` | shares per target share. 0 if none. For an election, the stock choice. If it floats or has a collar, null, with a note |
| `stock_issuer` | `acquirer`, `new_parent` (a new company that both sides' holders get shares of) or null |
| `price_before_announcement` | the target's closing price on the last trading day before the deal was publicly announced |
| `unaffected_price` | only if the filing says news, rumors, a leak or a public proposal moved the stock before the announcement: the close on the last trading day before that. Otherwise null |
| `premium_percent` | the offer's stated premium over the one-day close in `unaffected_price` if there is one, else in `price_before_announcement`. Not over an average |
| `recent_price`, `recent_price_date` | the target's close on the latest practicable date before printing, and that date |
| `acquirer_recent_price` | if stock is paid: the buyer's close on that same date |
| `signed_date` | "dated as of" date of the original agreement, YYYY-MM-DD |
| `outside_date` | the current outside/end date before any automatic extension, YYYY-MM-DD. If it is only given as a period ("nine months after signing"), null, with a note |

Also add `"id"`, `"company"` and `"note"` (anything unusual, or an empty string).
