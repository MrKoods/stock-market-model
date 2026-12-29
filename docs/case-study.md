# Case study: an AI that reads merger filings and knows when to stop

**The problem.** When a company agrees to be bought, its stock price shows the odds the market gives the deal. To check those
odds you need five or six facts from a filing that runs to hundreds of pages. AI can read it in seconds, but one wrong
fact looks exactly like a great trade.

**What I started from.** An earlier version of this idea made 15 live merger forecasts. All 15 were marked "verified". Seven
were wrong: a cash-or-stock choice had been added together, deadlines had been invented, and prices came from the wrong day.
No money was involved, and all seven were voided in public.

**What I built.**
- Two different AI models read each filing. Code checks that they agree and that an exact quote backs each key fact. A third
  model can settle a dispute only by agreeing in full with one of the first two.
- The AI only reads. A small statistical model sets the odds, and a person approves any paper trade.
- A daily run finds new filings, records forecasts in a tamper-evident file, and grades deals when they end.
- Optional phone alerts with Yes and No buttons, through n8n.

**How I know how good it is.**

| Question | Answer |
|---|---|
| Does it read correctly? | 70 real filings it had never seen: it accepted 33, and 27 of those (82%) had every checked fact right |
| Does it refuse the wrong filings? | It refused 17 of 18 filings where the company wasn't being bought |
| Does it grade correctly? | On 150 past deals the rule had never seen, 65 of 66 clear calls were right. The other 84 were left for a person |
| Does it beat the market? | **Not known, and the early sign is no.** The test has 24 broken deals and its rules ask for 30, so the test years are still sealed |

**What I would tell another engineer.**
1. *Two models agreeing is not proof.* If the form asks the wrong question, both answer it wrongly in the same way.
2. *When an AI says "not in the text", check what text it got.* Half the reading problems were my search, not the model.
3. *Write the rules of a test before you see any result.* With 24 broken deals it would have been easy to look anyway.
4. *Compare with the right thing.* The market's simple formula is too gloomy. A model with no insight can "beat" it just by
   fixing that, so the test compares against a corrected version.

**What it doesn't do.** It places no orders, and the answer keys for these tests were written by AI and not yet checked by a
person.

Details: [accuracy](accuracy.md), [past-deals test](past-deals.md), [mistakes](mistakes.md), [decisions](decisions.md),
[design](design.md).
