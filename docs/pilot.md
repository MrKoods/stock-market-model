# Pilot: can past mergers be tested from filings? (2026-12-28)

**Answer: the deal terms can be read. The market's odds mostly can't, without a better source of prices. Ten years of
deals is too few.**

- **Sample:** 58 merger filings from 2015 to 2024. 18 were deals that broke, found by reading 64 candidates by hand, and
  40 closed. In 54 of them the filer was clearly the company being bought.
- **Broken deals are over-represented on purpose.** In the random draw they were 18 of 831, about 2%. That is a minimum:
  116 filings had no clear outcome, and deals that break before the filing never appear.

| Fact | Both models agreed (of 54) |
|---|---|
| Deadline | 48 |
| Offer value | 37 (21 of the 22 all-cash deals) |
| Price before the deal | 36 |
| Current price printed in the filing | 39 |
| All of them, so the odds can be worked out | 20 |

Agreement is not accuracy. These readings were not checked one by one.

**How often would a better model pass the test?** Simulated, with 3% of deals breaking. "Modest" and "strong" are
assumptions, not measurements.

| Deals in the test | Modestly better model | Strongly better model |
|---|---|---|
| 300 | 10% | 23% |
| 700 | 19% | 45% |
| 1,500 | 34% | 74% |

So the real test needs about 20 years of deals, every payment type and one price source that covers companies that no
longer trade. The scripts and every reading are in the
[old repo](https://github.com/MrKoods/StockAnalysis/tree/market-odds-desk/research/old_deals_pilot).
