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

## 2. Both models agreed on the wrong price (found 2026-12-28, still open)

For Penumbra, both models gave $313.43 as the price before the deal. That was after rumors had started. The right one is
$300.97. The reading was marked verified, and the pricing step then refused it because the offer looked too close.

**What changes next:** evals on about 60 real filings, with this one included, and a published error rate.

## 3. The checker rejected correct numbers (found and fixed 2026-12-28)

A ratio written as `0.9500` was reported as "not in the filing", because the check looked for `0.95`. The same check was
also too loose: $36.40 passed if the text said only "36". The evals found the first problem, and fixing it exposed the
second. Both are now tests.
