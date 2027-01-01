# Design

One fixed Python workflow does the work, in the same order every time. One AI agent works beside it on jobs that need
judgment: investigating an odd deal, the weekly review and suggesting improvements. It can't change the record.

| Step | File | What it guards against |
|---|---|---|
| Find the filing | `sec.py` | Using a news story instead of the source |
| Read it twice | `reader.py`, `llm.py` | One model's slip. Two different models get the same question, and a third settles disputes |
| Check the readings | `reader.py` | Invented numbers. An exact quote must back each key fact, and "both found nothing" is a dispute |
| Get prices | `prices.py`, `market.py` | A pre-deal price from the wrong day. It must match the stock's own history |
| Work out the market's odds | `pricing.py` | Wrong math. There is one formula per kind of deal, and anything else is refused |
| Record | `ledger.py` | Quiet edits, late forecasts and repeats |
| Grade | `outcomes.py` | Grading on an unrelated filing. It must name the buyer and say what happened to the merger |
| Score | `scoring.py` | Luck. Results are compared deal by deal with the market's odds, and a deal forecast twice counts once |

| Our own odds | `odds.py` | Overreach. It starts from the market's odds, and a penalty pulls every change toward zero |
| Suggest a paper trade | `trade.py` | Trading for its own sake. Expected profit after costs must beat Treasury bills |
| Ask the owner | `alerts.py`, `workflows/` | An answer from anyone else, or a late one. See [alerts](alerts.md) |

`pipeline.py` joins the steps up to the market's odds. `daily.py` is the daily run: `smm run --publish`. Every step in it is
safe to repeat, one bad filing can't stop the rest, and with no fitted odds model it makes no forecasts.

**When the code can't tell how a deal ended, it asks a person.** That covers a rival bid, two filings that disagree, a
deal long past its deadline, or a closing notice that doesn't name the buyer. `smm settle` records the person's answer.

## The market's odds

    odds = (price now - price before the deal) / (offer - price before the deal)

If the stock was at $40 before the deal, the offer is $50 and it now trades at $48, the market's odds are 80%. This is a
rough number. Before it is used, the old price is moved with the S&P 500 since the deal was signed, and the result is corrected
for the bias seen in past deals. Interest is ignored: on past deals, counting it changed nothing.

## Where trust ends

- **Filings are untrusted text.** The prompt says so, the model has no tools to misuse, and code checks the numbers.
  A false number written into the filing itself could still pass, because the word-for-word check would find it.
- **The record is not proof against its owner.** The chain exposes any edit that doesn't rebuild every later entry.
  Whoever controls the repo could rebuild it. The
  `records` branch refuses force pushes, so a rebuilt chain would need that protection switched off first. There is no
  outside time stamp yet.
- **Two models agreeing is not proof.** See mistakes 1 and 2.

## Files that stay on the PC

`.env` (keys), `state/` (one line per AI call) and `data/raw/`. The record is on the `records` branch, checked out at
`records/`:

    git worktree add records records
    smm record
