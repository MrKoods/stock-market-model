# How accurate is the reader on real filings? (2026-12-28)

**It accepted 33 of 70 filings, and 27 of those 33 (82%) had every checked fact right.** With a sample this small, the
true rate could be anywhere from about 65% to 91%.

## How it was tested
1. 70 merger filings were drawn at random from all 4,998 filed from 2005 to 2026, skipping blank-check companies and every
   filing used while building the reader. The list was committed before anyone read them.
2. A stronger AI model wrote the answer key from the full documents without seeing the reader's answers. Every answer has
   a quote, and code checked that each quote is in the filing.
3. The reader and the scoring rules were committed. Then the reader saw each filing once.
4. Where they differed, a second labeler decided without knowing which answer came from where. One answer in the key was
   changed (Gensym).

**The key was made by AI, not by a person.** The owner still has to spot-check it, so treat 82% as provisional.

## Results for the 32 accepted filings where the filer was being bought

| Fact | Right | Wrong |
|---|---|---|
| Kind of deal | 32 | 0 |
| Cash per share | 32 | 0 |
| Share ratio | 30 | 2 |
| Deadline | 31 | 1 |
| Price before the deal | 30 | 2 |
| Current price, where the filing prints one | 24 | 1 (2 more were left empty) |

## What went wrong

| Filing | Mistake |
|---|---|
| Pozen | Accepted as the company being bought. It was the buyer in substance. Both labelers called this one ambiguous |
| Virtusa | The pre-deal price was one day too early ($39.86; about $40.43 is right), and the deadline was a week late |
| Clayton Williams | The pre-deal price was one day too early ($106.40 instead of $103.98) |
| Georgia-Carolina, Simplicity | The share ratio moves with the buyer's stock price. The reader took it as fixed |
| Accelerant | The day's high was taken as the closing price ($19.95; the low was $19.92) |

## What it refuses
Of 52 filings by companies being bought, 32 were accepted (62%). The rest were refused because the readers disagreed or a
fact had no quote. Of the 18 filings by anyone else, 17 were refused, as they should be.

## Since the test
Version 5.1 asks whether the ratio moves, and refuses if it does. On the same 70 filings it now refuses both. It also
accepted a wrong pre-deal price for one filing that version 5 had refused (Andrx). These filings are no longer unseen, so
version 5.1 has no clean score.

Files: [filings](../evals/real/filings.csv), [labeling rules](../evals/real/LABELING.md),
[answer key](../evals/real/answers.json), [results](../evals/real/results-reader-v5.json).

## The buyer's-vote question (2027-01-01)
This question is asked separately, for deals paid in stock. Forty unseen filings were drawn, and 29 turned out to be a company being
bought for shares. **The reader was right on all 29:** 19 where the buyer's holders vote and 10 where they don't. With 29
filings the true rate could still be as low as about 88%.

The key was made by AI, and its model also settles ties for the reader, so the two are not fully independent. A rule without
AI checked the key, and every difference was read again. [Rules and key check](../evals/votes/RULES.md),
[key](../evals/votes/answers.json), [results](../evals/votes/results.json).
