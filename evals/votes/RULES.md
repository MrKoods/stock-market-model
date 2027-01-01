# Rules for the buyer's-vote test

Written 2027-01-01, before any of these filings was read by the reader or a labeler.

**Question:** when `reader.buyer_vote` answers, how often is it right? And how often does it refuse to answer?

- **Filings:** the 40 in `filings.csv`, drawn at random by `draw.py` from deals that seem to pay in stock.
- **Dropped:** filings where the filer isn't being bought by another company for at least some of that company's shares. How
  many is reported.
- **True** means the buyer's own shareholders, or those of its listed parent, must approve the merger or the issue of shares
  before the deal can close. A vote already given in writing counts as true.
- **Answer key:** a stronger AI model reads the opening 80,000 characters and every later passage on closing conditions and
  required votes, and gives a quote. Code checks the quote. A separate rule without AI then looks for the words
  "joint proxy statement" in the filing, which normally means both companies vote. Where the two differ, the filing is read
  again and the reason is written down. That happens before the reader's answers are seen.
- **The reader** sees each filing once, with the buyer's name from the key. Nothing is changed and rerun on these filings.
- **Good enough:** at least 90% of its answers right. Below that, the fact is taken out of the odds until it is fixed.
- The key is made by AI, and its model is also the one that settles ties for the reader, so the two are not fully
  independent. No person has checked it.

## The key, checked before the reader ran (2027-01-01)

29 of the 40 filings count: 19 where the buyer's holders vote and 10 where they don't. The other 11 aren't a company being bought
for shares. In 9 of the 29 the "joint proxy" rule disagreed or the quote wasn't found word for word. Each was read again, and
no answer changed.

- **No vote, though the words appear:** Resource Apartment REIT III, Icoria, Gilman Ciocia and Susser. Their filings use "joint
  proxy" loosely. Icoria's only vote condition is its own holders'. Susser's says outright that the buyer's holders don't vote.
- **Vote, though the words don't appear:** Kansas City Southern, Viacom and GrubHub. The buyer's holders got separate papers.
- **Quote spans a line or cell break:** WashingtonFirst and Janus. Both filings clearly describe the buyer's vote.
