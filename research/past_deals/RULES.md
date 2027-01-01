# Rules for the past-deals test

Written on 2026-12-28, before any past odds were compared with any outcome. A change is a dated entry at the bottom.

**Question:** are our odds closer to what happened than the market's odds, once those are corrected for simple bias?

## Deals
- Every company in SEC's index that filed a merger proxy (DEFM14A) from 2005 to 2026, one per company and year. Blank-check
  companies are left out, and so is any filing whose filer isn't the company being bought.
- **All broken deals are read, plus a random sample of the rest.** Broken deals are rare, so this saves most of the reading.
  Each sampled deal then counts for the number of deals it stands for, which keeps the true mix.
- Filings the reader disputes, or that print no current price, drop out. How many, and how many of those broke, is reported.

## What counts as what
- **1:** shareholders got at least what the deal promised: it closed, or a better deal replaced it.
- **0:** it ended and they didn't.
- Deals signed too recently to have an outcome are left out.

## Odds
- **Market, raw:** (price - before) / (offer - before) at the last price printed in the filing, held between 1% and 99%. The
  live system refuses odd-looking odds. The test keeps them, because dropping them would drop broken deals.
- **Market, corrected:** a logistic fit of the outcome on the raw odds, using training years only. This is the one to beat.
- **Ours:** a logistic model with a penalty, using the raw odds plus at most six facts known on the filing date: days to the
  deadline, all cash or not, a financing condition, a foreign or security review, whether the buyer's holders vote, and
  the size of the premium. The penalty is chosen inside the training years.
- The AI only pulls facts. It never sees or gives an opinion on the outcome when reading a proxy.

## Split
- **Training:** filed 2005 to 2016. **Test:** filed 2017 to 2026. The test years are scored once.
- **Before opening the test:** count its broken deals. Under 30, the answer is "not enough data" and the test years stay
  sealed for a later test with more data.

## Verdict
The measure is the average gain in Brier score over the corrected market odds, with a 95% range from resampling deals
10,000 times.
- **Pass:** the whole range is above zero.
- **Fail:** the whole range is below a 5% improvement, so any edge is too small to matter.
- **Not enough data:** anything else.

Returns are only reported beside this. One price per deal is not enough to measure them well.

## Changes
**2026-12-28, before any odds were worked out.** "Too recent to have an outcome" means filed after 2025-09-30. A broken
deal is mostly recognized by reports filed more than 400 days later, so among newer deals only the closed ones would show.
The random sample of deals that didn't break is 600.

**2026-12-29, after counting usable deals and before any test-year odds were scored.** The test years hold 24 usable broken
deals, so they stay sealed.
- Ten more broken deals from the test years have a full reading but no current price in the filing. The next attempt may take
  that price from a price history: the last close before the filing date. The same source and rule must be used for every
  deal that lacks a printed price, broken or not. If that gives 30 or more, the test is opened, once.
- Until then, live paper forecasts use odds fitted on the training years only (`fit_live.py`). They are a forward test, not
  proof of anything.

**2027-01-01, approved by the owner, before any of the new odds were scored.** Only training years are used below. The test
years stay sealed, and the verdict rules and the 30-deal minimum don't change. The facts of the training years had been
looked at before this was written (which facts broken deals share), so a gain there is a hint, not a result.
- **Interest.** The offer is paid later, so it is discounted at the 13-week Treasury bill rate. The wait is 44 days, the
  median in the training years from the price date to delisting, or the time to the deadline if that is shorter.
- **Break price.** If a deal breaks, the stock is assumed to go back to its old price times the S&P 500's move since the
  agreement was signed. If that leaves less than 5% between it and the offer, the old price is used unchanged.
- **Which deals count** is still decided on the printed prices, so old and new odds are compared on the same deals.
- **Buyer's vote.** The reader never collected this fact, so it was 0 for every deal. It gets its own question, asked only when
  the deal pays in stock. Cash deals count as no vote.
- **New facts.** One new list of six replaces the old six: days to the deadline, a financing condition, a foreign or security
  review, the buyer's vote, whether the stock trades above the offer, and the gap between Baa corporate and 10-year
  Treasury yields on the price date.
- **How they are compared.** Year by year: fit on every earlier year, predict the next, for 2009 to 2016. Random splits let
  later deals help predict earlier ones.
- **What is kept.** Interest and the break price, each on its own and both together, are judged by the error of the corrected
  market odds. The version with the lowest error is kept, and the old formula stays if nothing beats it. Then the new facts
  are kept only if our odds have a lower error with them than with the old facts.
- A flat guess (the average of the earlier years) is always reported beside them.

**2027-01-01, second change, approved by the owner, before scoring.** Two more facts are tried, one at a time and together, on top of
the six kept above. The list may therefore grow to eight.
- **Listed buyer:** the buyer has its own US ticker. It stands in for "another company" as opposed to a private equity firm or
  other private buyer. The reader doesn't record which of those a private buyer is.
- **Buyer's fee:** the fee the buyer pays if it walks away, divided by the fee the target pays, between 0 and 4. It is 0 if
  the filing names none. Both readings must agree on both fees (within 0.5%), or it also counts as 0.
- **Compared as before:** year by year, 2009 to 2016, by the error of our odds. A fact is kept only if the list with it has the
  lowest error. A tie keeps the shorter list.
- How often broken deals had each of these had already been counted when this was written, so a gain is a hint, not a result.
