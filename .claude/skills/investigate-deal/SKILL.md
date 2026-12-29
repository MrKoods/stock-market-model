---
name: investigate-deal
description: Investigate one merger deal that was disputed, refused or looks odd. Use when asked why a deal has no odds, or whether a reading is right.
---
1. Run `smm deal TICKER --json`. Note the status, the problems, the refusal and the filing link.
2. Open the filing. For each fact in question, find the sentence that states it and copy it exactly.
3. Check in this order: kind of deal, whose shares are paid, offer value, price before the deal (before any leak),
   deadline before extensions.
4. Look for later filings that change the terms: a raised price, an extension, a new bidder.
5. Report in this shape:
   - **Verdict:** reader wrong, filing unusual, or the market really disagrees.
   - **Evidence:** one row per fact with the reading, the filing's own words and the link.
   - **Next step:** at most one.

If the reader was wrong, add the filing's wording as a failing test or eval case on a branch. Don't correct the reading by
hand and don't write to the record. If the filing doesn't settle it, say so.
