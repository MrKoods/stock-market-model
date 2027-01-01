# Do our odds beat the market's? The past-deals test (2026-12-29)

**Not enough data yet.** The rules asked for at least 30 usable broken deals in the test years. There are 24. The test years
stay sealed, so nobody knows yet how our odds do there.

**The early sign is not good.** Inside the training years, the market's odds corrected for simple bias did better than ours
in all 20 ways of splitting the deals.

## From filings to usable deals

| Step | Count |
|---|---|
| Merger proxies filed from 2005 to 2026 | 4,998 |
| One per company and year, without blank-check companies | 4,686 |
| Outcome found: closed / ended / better deal | 3,132 / 133 / 23 |
| Outcome not found, or the filer wasn't being sold | 1,398 |
| Read by the AI, filed up to September 2025: every broken deal and 600 random others | 731 |
| Usable: readings agreed and the filing prints a recent price | 349 |

Broken deals were usable about as often as the others (60 of 131, and 289 of 600), so the filter doesn't seem to hide
failures.

| | Deals | Broken |
|---|---|---|
| Training, 2005 to 2016 | 219 | 36 |
| Test, 2017 to September 2025 (sealed) | 130 | 24 |

## What the training years show

- **Deals usually close.** About 96% of them did, once the sampling is undone.
- **The simple formula is too gloomy.** When it said 50% to 80%, about 91% of the deals closed. Correcting that cut the
  average squared error from 0.060 to 0.036.
- **Even the corrected market odds are hard to tell from a flat guess.** Always saying "96%" scores 0.037.
- **Our extra facts added nothing.** The deadline, cash or stock, financing, foreign review, a vote by the buyer's holders
  and the premium together scored 0.037 against 0.036. The fit chose the strongest penalty on offer, which means it
  trusted those facts as little as it was allowed to.

The scores for the corrected odds and for ours come from deals held out of each fit. The other two were measured on the
same deals they describe.

## Changes tried on 2027-01-01

The [rules](../research/past_deals/RULES.md) were committed before any of this was scored. Training years only: each year from
2009 to 2016 is predicted from the years before it. That leaves 133 deals, 14 of them broken, so every difference here could
be luck.

| Odds | Average squared error (lower is better) | Kept? |
|---|---|---|
| A flat guess: the average of earlier years | **0.0234** | Reported only |
| Corrected market, old formula | 0.0249 | |
| + interest | 0.0249 | No, no change |
| + break price moves with the market | 0.0243 | Yes |
| + both | 0.0243 | |
| Ours with the old facts | 0.0279 | |
| Ours with the new facts | 0.0243 | Yes |
| Ours with the new facts + listed buyer | 0.0243 | Yes, by less than 0.0001 |
| Ours with the new facts + buyer's walk-away fee | 0.0244 | No |

**Our odds are less wrong than before, but still show no skill:** they match the corrected market, and a flat guess did slightly
better than either. The sections above describe the odds before this change.

## What happens next

1. Ten more broken deals in the test years were read without trouble, but their filings print no current price. A price history
   can supply it. If that brings the count to 30, the test is opened, once.
2. Until then, live paper forecasts use the training-years odds. They are a forward test and prove nothing yet.

The rules were [committed](../research/past_deals/RULES.md) before any odds were compared with outcomes, and each later
change is dated there. The outcomes were labeled by AI with a quote from a filing, and no person has
checked them yet.
