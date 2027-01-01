# Decisions

Newest last. A changed decision gets a new entry, not an edit.

| # | Date | Decision | Why | What it costs |
|---|---|---|---|---|
| 1 | 2026-12-28 | Mergers only | The price gives a clear forecast to beat, and the facts are in long documents. The old project's earnings desk read no documents | Fewer events, so slower evidence |
| 2 | 2026-12-28 | The AI reads, a statistical model will set the odds | A language model may remember how a past deal ended, which would fake a good test result | The AI's judgment about a deal isn't used directly |
| 3 | 2026-12-28 | A fixed workflow, with one agent beside it | The steps never change, so an agent choosing them adds cost and surprises. The old project ran a team of agents | Less flexible |
| 4 | 2026-12-28 | Two different models read each filing | Different models are less likely to make the same slip | Twice the reading cost. Shared mistakes still pass |
| 5 | 2026-12-28 | Refuse when unsure | A wrong input looks exactly like a great trade. Three of the seven bad forecasts were marked as paper buys | Some good deals are skipped |
| 6 | 2026-12-28 | Test on about 20 years of past deals, once, with "not enough data" allowed | Only about 2% of sampled deals broke. In simulations, 10 years of deals would usually miss a real edge | Needs prices for companies that no longer trade |
| 7 | 2026-12-28 | Beat the corrected market odds, not the raw formula | In a simulation, a model with no insight beat the raw formula in most runs, just by fixing its bias | A harder test to pass |
| 8 | 2026-12-28 | The record is a chained text file on its own branch | Anyone can read and check it, and automatic updates stay out of the code history | Not proof against the owner until it has an outside time stamp |
| 9 | 2026-12-28 | Old forecasts are carried over with their original fingerprints | Leaving out the bad ones would hide the mistake | |
| 10 | 2026-12-28 | Paper only, and no order code in the repo | Nothing has been shown to work yet | |
| 11 | 2026-12-28 | A third, stronger model settles disputes, and only by agreeing in full with one of the first two | Most disputes were one model's slip. On filings already seen, accepted readings rose from 32 to 48 of 73 | Costs more on disputed filings |
| 12 | 2026-12-28 | Test filings are drawn, labeled and scored under rules committed first | Tuning on the test would make the score meaningless | A test set can be used cleanly once |
| 13 | 2026-12-28 | No hidden reasoning when reading | It tripled the cost and changed almost no answers on nine filings | |
| 14 | 2026-12-29 | A deal past its deadline is not graded as broken | Deadlines are often extended. An earlier version graded it broken after 60 days | A person has to look |
| 15 | 2026-12-29 | n8n carries alerts and answers, and decides nothing | The rules stay in tested code. A phone message can't do more than answer one waiting question | One more program to run, so it is optional |
| 16 | 2026-12-29 | An ended deal is graded broken only after 120 days, and only if no new merger agreement was signed | On 150 past deals the rule had never seen, 65 of 66 clear calls were right. The miss was Monmouth, which got a better deal within three months | Slower grades. On the same 150, 94 now go to a person and none of the 56 clear calls is wrong, but those deals are no longer unseen |
| 17 | 2026-12-29 | The past-deals test stays sealed | It has 24 broken deals and the rules ask for 30 | No answer yet on whether our odds beat the market |
| 18 | 2026-12-29 | Live paper forecasts start, with odds fitted on 2005 to 2016 only | Forecasts made before the outcome are the cleanest test there is | These odds are close to a copy of the market's, so little is learned about an edge |
| 19 | 2026-12-29 | A paper trade needs our odds to beat the market's by 2 points | Our odds barely differ from the market's, and a tiny gap is noise | With today's odds model there may be no suggestions at all |
| 20 | 2027-01-01 | If a deal breaks, the stock is assumed to return to its old price plus the market's move since | On past deals, year by year, it cut the corrected market's error from 0.0249 to 0.0243. That is within luck. It also makes the loss in a trade more realistic | Assumes every stock moves one for one with the S&P 500 |
| 21 | 2027-01-01 | Interest is left out of the odds | The rule written beforehand was to keep only what lowered the error, and it didn't. The wait is usually about 44 days | Rates were near zero in most of those years, so the test could hardly see it. Worth another look with newer deals |
| 22 | 2027-01-01 | A new list of six facts replaces the old one | Error 0.0243 against 0.0279 for the old facts | Still no better than the corrected market, or than a flat guess (0.0234) |
| 23 | 2027-01-01 | The pre-deal price must match the stock's own price history | The most common reading mistake is a price from one day too early | Deals with an unclear history are held for a person |
| 24 | 2027-01-01 | Live forecasts are scored only when every deal from the same month is finished | Closed deals are graded within days and broken ones after months, so an early score would flatter us | The first score comes much later |
| 25 | 2027-01-01 | The buyer's-vote question stays in the odds | On 29 unseen stock deals it was right every time ([test](../evals/votes/RULES.md)) | The answer key was made by AI. With 29 deals the true rate could still be near 88% |
| 26 | 2027-01-01 | Odds are updated when they move 2 points, or after 30 days | One forecast per deal ignored everything that happened afterwards | Only prices are followed so far, not new filings. Updates stay out of the score, because the odds were fitted on deals at their first filing |
| 27 | 2027-01-01 | A strange-looking deal is forecast if a third reading, by the strongest model, agrees in full | The old limits refused 14 of the 36 broken training deals, the ones where judgment matters most | A mistake all three models share would still pass, so the odd price is shown in the trade question |
| 28 | 2027-01-01 | Whether the buyer is listed joins the odds. The buyer's walk-away fee doesn't | The rule written beforehand keeps the lowest error: 0.02431 with it, 0.02434 without, 0.02436 with the fee | The gain is far too small to mean anything |

**Closest published work:** Jajal et al., [Global Merger-Arbitrage Forecasting with Language
Models](https://arxiv.org/abs/2607.09921) (July 2026), report that their system beat corrected market odds on more than
400 large deals. So the idea is not new, and it may be possible. They let a language model forecast. This project lets it
only read, so that it can be tested on old deals without the memory problem in decision 2.
