# Stock Market Model

**An AI system that reads company merger filings, checks every fact with code, and compares each deal's chance of
closing with the odds the stock market has already priced in.**

When a company agrees to be bought for $50 a share, its stock might trade at $48 until the deal closes. The $2 gap is
the profit if the deal closes. If it breaks, the stock usually falls back toward its old price. So the gap also shows
the odds the market puts on the deal. The goal is to find deals where those odds are wrong, and to trade them **on paper
only**. [See the demo page](https://mrkoods.github.io/stock-market-model/).

[![The demo page: a real deal, with the stock price between the old price and the offer, and the market's 72% odds that it closes](docs/images/demo.png)](https://mrkoods.github.io/stock-market-model/)

## Why this matters outside the stock market

Many businesses have people copying facts out of long documents: contracts, invoices, insurance claims. AI can do that in
seconds, but its mistakes look just as confident as its right answers. This project is a working example of one way to
handle that:

1. **AI reads.** Two models pull out the same facts separately.
2. **Code checks.** Do they agree, and is each key quote really in the document?
3. **Unclear cases stop.** They are kept with a reason, not guessed.
4. **A person decides** before anything is acted on.
5. **Everything is recorded,** mistakes included.

Mergers are a tough place to try it. The filings run to hundreds of pages, one wrong fact can look like a great trade, and
each deal's ending shows whether the forecast was right. Only merger filings have been tested. Another kind of document
would need its own questions, checks and accuracy test.

## Where it stands

| Part | Status |
|---|---|
| Reading filings, cross-checking them, working out the market's odds | Works |
| Tamper-evident forecast record, cost tracking, read-only MCP server | Works |
| Accuracy on 70 real, unseen filings | [Measured](docs/accuracy.md): of 33 readings it accepted, 27 (82%) had every fact right. It refused the rest |
| Our own odds, tested on about 20 years of past deals | [Not enough data yet](docs/past-deals.md): 24 broken deals in the test years, and the rules ask for 30. The early sign is that our odds do **not** beat the market's |
| Daily run: new filings, paper forecasts, grading | Works. First forecasts published on December 29, 2026. Scheduled every weekday, and first ran on its own on December 30 |
| Yes/No alerts on the phone | [Built](docs/alerts.md), tested against a stand-in for Telegram |

**There is no evidence that this beats the market.** The live paper forecasts are a test, not a claim.

## Try it (no keys, no AI account)

Needs Python 3.11 or newer.

```bash
pip install -e .
smm demo
```

```text
NATL: NCR Atleos Corporation bought by The Brink's Company
Reading: verified by sonnet and haiku
Deal: cash and stock, deadline 2027-02-26
Offer is worth $46.49. The stock was at $44.82 on 2026-05-21, and $40.57 before the deal.
The market's odds that it closes: 72%
```

The demo replays saved AI answers about a real filing, then runs the real checks and math on them. With
[Claude Code](https://claude.com/claude-code) signed in and a contact line in `.env` (see `.env.example`),
`smm deal PTC` reads a live filing, and `smm run` does the whole daily run.

## How it works

```mermaid
flowchart LR
    F[Merger filing<br/>from the SEC] --> A[Model A reads it]
    F --> B[Model B reads it]
    A --> C{Code checks:<br/>do they agree?<br/>does an exact quote<br/>back each key fact?}
    B --> C
    C -- no --> T{Does a third,<br/>stronger model agree<br/>in full with one of them?}
    T -- no --> D[Disputed:<br/>kept with reasons,<br/>never used]
    T -- yes --> P
    C -- yes --> P{Can this kind of<br/>deal be priced?}
    P -- no --> R[Refused, with the reason]
    P -- yes --> M[The market's odds]
    M --> O[Our odds, from a small<br/>model fitted on past deals]
    O --> L[Public record]
    O --> S{Clearly better than<br/>the market's?}
    S -- yes --> H[Ask the owner:<br/>paper trade?]
```

![Four facts from a real filing, with the exact sentence behind one of them highlighted](docs/images/quotes.png)

- **The AI only reads.** It gets no tools, makes no forecast and can't place an order. Code does the math.
- **It would rather refuse than guess.** A missing deadline, an unclear offer or an odd result stops the deal.
- **The record only grows.** Each entry carries the fingerprint of the one before it, so an edit shows. A mistake is
  voided in public, not deleted.

## Tests

| | What it covers | Run it |
|---|---|---|
| Code tests | Deal math, checks, record, grading. No network, no AI calls | `pytest` |
| Real-filing test | 70 filings from 2005 to 2026, scored against an answer key with quotes | `python evals/real/score.py` |
| AI evals | 10 made-up filings with known answers, 8 of them traps, including instructions hidden in the text | `python evals/run.py` |

On the made-up filings ([results](evals/results.json)), both models read all 10 correctly. Real filings are harder. There,
the usual mistakes are a pre-deal price from one day too early and a share ratio that isn't really fixed. The
[accuracy report](docs/accuracy.md) lists every one. The answer key was written by a stronger AI model and hasn't been
checked by a person yet.

## How this project came about

It grew out of [StockAnalysis](https://github.com/MrKoods/StockAnalysis), where a team of AI agents spent months
searching price patterns for a trading edge and found almost nothing that held up. Two lessons carried over: compare
against the market's own forecast, not against zero, and use AI for what it is good at, which is reading.

The first live merger forecasts then went wrong. **7 of 15 were built on misread deals and had to be voided.** This
project is the rebuild: narrower, with checks designed around those failures. The 20 forecasts from the old project are
carried over unchanged, mistakes included.

## Find your way around

| Path | What it holds |
|---|---|
| [`src/stock_market_model/`](src/stock_market_model) | The code. Start with `pipeline.py` |
| [`research/past_deals/`](research/past_deals) | The past-deals test. Start with `RULES.md` |
| [`evals/`](evals), [`tests/`](tests) | Tests of the AI, tests of the code |
| [`docs/design.md`](docs/design.md) | How the parts fit together and what each guards against |
| [`docs/decisions.md`](docs/decisions.md) | Why it is built this way |
| [`docs/running.md`](docs/running.md) | The daily run, putting it on a schedule, and what to do when it asks |
| [`docs/mistakes.md`](docs/mistakes.md) | What went wrong and what changed |
| [`docs/accuracy.md`](docs/accuracy.md) | The real-filing test, mistake by mistake |
| [`docs/past-deals.md`](docs/past-deals.md) | The test against the market, and why it is still sealed |
| [`docs/case-study.md`](docs/case-study.md) | The whole story on one page |
| [`docs/pilot.md`](docs/pilot.md) | First test on 58 old filings |
| [`.claude/skills/`](.claude/skills) | The AI agent's three jobs |
| [`records` branch](../../tree/records) | The forecast record |

Built with Claude Code. Not investment advice. [MIT license](LICENSE).
