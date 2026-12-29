"""Stock Market Model: reads merger filings, checks the facts, and compares each deal's odds with the market's.

config     folders and settings          reader     filing -> deal terms, read twice and cross-checked
sec        SEC EDGAR client              pricing    deal terms + prices -> the market's odds
llm        the only door to the AI       outcomes   did the deal close or break?
trace      cost, speed and failures      ledger     the append-only forecast record
prices     closing prices                scoring    were the odds better than the market's?
pipeline   the steps above, in order     mcp_server read-only tools for other AI apps
"""

__version__ = "0.1.0"
