# Stock Market Model

**An AI system that reads company merger filings, checks every fact with code, and compares each deal's chance of
closing with the odds the stock market has already priced in.**

When a company agrees to be bought for $50 a share, its stock might trade at $48 until the deal closes. The $2 gap is
the profit if the deal closes. If it breaks, the stock usually falls back toward its old price. So the gap also shows
the odds the market puts on the deal. The goal is to find deals where those odds are wrong, and to trade them **on paper
only**.

## Where it stands

| Part | Status |
|---|---|
| Reading filings, cross-checking them, working out the market's odds | Works |
| Tamper-evident forecast record, cost tracking, read-only MCP server | Works |
| Accuracy measured on real filings | Next. Today's evals use short made-up filings |
| Our own odds, tested on about 20 years of past deals | Not built. **There is no evidence yet that it beats the market** |
| Live alerts with phone approval, public demo | Planned |

New forecasts are off until the reader is measured on real filings and the past-deals test is done.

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
`smm deal PTC` reads a live filing.

## How it works

```mermaid
flowchart LR
    F[Merger filing<br/>from the SEC] --> A[Model A reads it]
    F --> B[Model B reads it]
    A --> C{Code checks:<br/>do they agree?<br/>is every key number<br/>in the text?}
    B --> C
    C -- no --> D[Disputed:<br/>kept with reasons,<br/>never used]
    C -- yes --> P{Can this kind of<br/>deal be priced?}
    P -- no --> R[Refused, with the reason]
    P -- yes --> M[The market's odds]
```

- **The AI only reads.** It gets no tools, makes no forecast and can't place an order. Code does the math.
- **It would rather refuse than guess.** A missing deadline, an unclear offer or an odd result stops the deal.
- **The record only grows.** Each entry carries the fingerprint of the one before it, so an edit shows. A mistake is
  voided in public, not deleted.

## Tests

| | What it covers | Run it |
|---|---|---|
| Code tests | Deal math, checks, record, grading. No network, no AI calls | `pytest` |
| AI evals | 10 made-up filings with known answers, 8 of them traps, including instructions hidden in the text | `python evals/run.py` |

Latest eval run ([results](evals/results.json)): both models read all 10 correctly, and no wrong reading was accepted.
Made-up filings are easier than real ones, so treat that as the minimum. On real filings the reader has made at least
one mistake that both models agreed on ([mistake 2](docs/mistakes.md)).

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
| [`evals/`](evals), [`tests/`](tests) | Tests of the AI, tests of the code |
| [`docs/design.md`](docs/design.md) | How the parts fit together and what each guards against |
| [`docs/decisions.md`](docs/decisions.md) | Why it is built this way |
| [`docs/mistakes.md`](docs/mistakes.md) | What went wrong and what changed |
| [`docs/pilot.md`](docs/pilot.md) | First test on 58 old filings |
| [`.claude/skills/`](.claude/skills) | The AI agent's three jobs |
| [`records` branch](../../tree/records) | The forecast record |

Built with Claude Code. Not investment advice. [MIT license](LICENSE).
