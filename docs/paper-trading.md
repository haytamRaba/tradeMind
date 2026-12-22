# Paper trading execution

Paper portfolios hold cash and positions in their account currency. Prices and protective levels submitted in the instrument currency are converted at execution. Demo accounts use MAD. A missing FX quote prevents execution.

The simulator applies half the configured spread on each side, plus adverse slippage and commission. Buy commissions are included in average cost. Sell commissions reduce realized P&L. The defaults are 10 basis points of spread, 5 of slippage and 5 of commission. Configure them with `PAPER_SPREAD_BPS`, `PAPER_SLIPPAGE_BPS` and `PAPER_FEE_BPS`.

## Limit orders

Create a paper portfolio and store market data for the instrument before submitting an order. All limit and protective prices are in the portfolio currency.

- `POST /api/v1/paper-trading/limit-orders` accepts `portfolio`, `ticker`, `side`, `quantity`, `limit_price`, `client_key` and, for BUY, `stop_loss` and optionally `take_profit`.
- `GET /api/v1/paper-trading/limit-orders?portfolio=NAME` lists instructions.
- `POST /api/v1/paper-trading/limit-orders/ID/cancel?portfolio=NAME` cancels the unfilled remainder.
- `POST /api/v1/paper-trading/limit-orders/ID/match?portfolio=NAME` refreshes the quote and attempts a match.

The background matcher checks open instructions every 60 seconds by default. Set `PAPER_LIMIT_MATCHING_ENABLED=false` to disable it or adjust `PAPER_LIMIT_MATCHING_SECONDS`. It uses the close of a bar strictly after submission, requires the simulated execution price to respect the limit, and caps total limit fills at 1% of the bar volume. A bar can fill an instruction only once. Bars older than `PAPER_LIMIT_MAX_BAR_AGE_HOURS` are ignored. Risk limits are checked when a fill is attempted.

This is a bar-based simulation. It does not model exchange queues or reserve cash and shares for open instructions. Orders can remain open when no eligible bar or volume is available. Each fill is recorded in the paper order ledger.

Run database migrations with `alembic upgrade head` before starting the updated API.

## Casablanca sessions

The simulator uses the Africa/Casablanca time zone and the exchange's published
[cash-market hours](https://www.casablanca-bourse.com/market-data/horaires-cotation-comptant).
It requires verified daily settings for Moroccan instruments. Configure these
environment variables with JSON values using current exchange notices and instrument data.

- `CASA_TRADING_CALENDAR` maps ISO dates to `regular`, `ramadan` or `closed`.
- `CASA_TRADING_GROUPS` maps ticker symbols to exchange groups such as `01` or `03`.
- `CASA_PRICE_BANDS` maps ISO dates to ticker mappings of lower and upper price bounds in MAD.

Unconfigured dates, groups and price bands prevent execution. Continuous
trading starts after the maximum opening-fixing delay. Fixing groups require
an identified `casa_fixing` bar from a future auction-data integration.
The current Yahoo feed does not supply verified auction prints, so those
orders remain open. Exchange suspensions and dynamic reservation thresholds
require additional exchange data and are not simulated.
