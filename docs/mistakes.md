# Mistakes and what changed

## 1. Seven of fifteen live forecasts used wrong facts (found 2026-12-28, in the old project)

**What happened:** 7 of 15 merger forecasts had wrong market odds or a wrong deadline. Three were marked as paper buys.
No money was involved. None had been graded, and all seven were voided in public.

| Deal | What was wrong | Odds used | Corrected |
|---|---|---|---|
| Penumbra | A cash **or** stock choice was added together: $556 instead of about $323 | 10% | about 99% |
| Corebridge | Shares of a **new** parent company were priced as the buyer's shares. The deadline was invented | 34% | about 99% |
| Caesars | The "price before the deal" was taken after a press leak | 50% | about 87% |
| Payoneer | The same leak problem. The deadline was invented | 69% | about 91% |
| Dominion | $0.41 of cash was missed, and the pre-deal price was from the wrong day | 81% | about 75% |
| NCR Atleos, PTC | The deadline was invented | unchanged | |

**Why nothing caught it:** all 15 were marked "verified". The form had no way to say "cash or stock", so both models
filled it in the same wrong way with real numbers from the filing. When neither model found a deadline, code counted that
as agreement and filled in one year from today. An AI-assisted review noticed it later, from a stock at $32.95 with a
supposed $51.15 offer.

**What changed:** the form now asks what kind of deal it is and whose shares are paid. Each kind has its own formula. A
missing deadline is a dispute. Results that look too good are held for a person. The deals above are now tests.

**Lesson:** two models agreeing shows they read the same words. It doesn't show the question was right.

## 2. Both models agreed on the wrong price (found and fixed 2026-12-28)

For Penumbra, both models gave $313.43 as the price before the deal. That was after rumors had started. The right one is
$300.97. The reading was marked verified, and the pricing step then refused it because the offer looked too close.

**What changed:** the form now asks for two prices, before the announcement and before any leak, and one agreed quote has to
back the one used. Penumbra now reads correctly.

## 3. The checker rejected correct numbers (found and fixed 2026-12-28)

A ratio written as `0.9500` was reported as "not in the filing", because the check looked for `0.95`. The same check was
also too loose: $36.40 passed if the text said only "36". The evals found the first problem, and fixing it exposed the
second. Both are now tests.

## 4. The reader was never shown the right pages (found and fixed 2026-12-28)

Filings run to hundreds of pages, so the reader gets the opening and selected passages. The search for the deadline
stopped at the first period, so "by 11:59 p.m. on April 4, 2027" was cut at "p.m." The side-by-side price table, which
holds both prices the odds need, was never selected at all. On filings already seen, accepted readings rose from about
half to 50 of 73 after these and other fixes.

**Lesson:** when an AI says "not in the text", first check what text it got.

## 5. A share ratio that moves was read as fixed (found and fixed 2026-12-28)

In two of the 70 test filings the number of shares depends on the buyer's stock price. Both models gave the headline
number, and it was accepted. The form now asks whether the ratio moves, and refuses if it does.

## 6. The first two published forecasts used the previous day's price (found and fixed 2026-12-29)

A trial run before the market opened stored the December 28 closing prices and marked them as December 29. The published run
after the close saw that date and didn't fetch new ones. With the right price, the market's corrected odds for Insmed would
have been 96.55% instead of 96.58%, and those for Penske Automotive would not have changed. The deal facts were right,
so both forecasts stand.

**What changed:** the price is now always fetched again at the moment of the forecast.

**Lesson:** the day a price was fetched is not the day it is from.

## 7. A fact that was always zero (found and fixed 2027-01-01)

"Do the buyer's own shareholders have to vote?" was one of the six facts behind our odds. The code looked it up under a name the
reader never filled in, so it was 0 for all 219 training deals. The test for it also passed, because its made-up deal
happened to expect a 0.

**What changed:** it is now a question of its own, asked for deals paid in stock. A yes needs an exact quote. A deal where the
question wasn't answered is refused instead of counted as a no. A test now fails if any fact can't change.

**Lesson:** check that every input varies in the real data before fitting anything to it.
