"""Event-driven backtester for the deterministic strategy set.

Every bar is evaluated with causal indicator values only.  Orders fill at the
bar close (or at the stop/target level when that level is crossed intrabar),
and position sizing mirrors the live paper-trading risk rules closely enough
to compare strategies without pretending to be a tick-level simulator.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from math import floor, sqrt
from typing import Any

import pandas as pd

from app.analysis.indicators import calculate_indicator_series
from app.strategies.base import TradeSignal
from app.strategies.strategy_engine import STRATEGY_REGISTRY, StrategyEngine


@dataclass(frozen=True)
class BacktestConfig:
    initial_cash: float = 100_000.0
    risk_per_trade: float = 0.01
    max_position_pct: float = 0.10
    stop_atr_multiple: float = 2.0
    take_profit_atr_multiple: float = 3.0
    commission_per_trade: float = 0.0


@dataclass
class BacktestTrade:
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    quantity: int
    pnl: float
    return_pct: float
    exit_reason: str


@dataclass
class BacktestResult:
    strategy: str
    initial_cash: float
    final_equity: float
    total_return_pct: float
    annualized_return_pct: float
    buy_and_hold_return_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float | None
    win_rate_pct: float
    profit_factor: float | None
    total_trades: int
    wins: int
    losses: int
    average_trade_return_pct: float
    exposure_pct: float
    trades: list[dict[str, Any]] = field(default_factory=list)
    equity_curve: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def prepare_frame(bars: list[dict[str, Any]]) -> pd.DataFrame:
    """Normalize raw bars into a sorted, numeric DataFrame."""
    if not bars:
        raise ValueError("At least one market bar is required for a backtest")
    frame = pd.DataFrame(bars)
    required = {"timestamp", "open", "high", "low", "close", "volume"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Bars are missing columns: {', '.join(sorted(missing))}")
    frame = frame.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="raise")
    frame = frame.sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="raise").astype(float)
    frame = frame.reset_index(drop=True)
    if len(frame) < 2:
        raise ValueError("At least two market bars are required for a backtest")
    return frame


def generate_signals(
    frame: pd.DataFrame, strategy: str = "consensus"
) -> tuple[list[TradeSignal], list[float | None]]:
    """Evaluate a strategy (or the full consensus) at every bar."""
    indicators = calculate_indicator_series(frame)
    if strategy == "consensus":
        engine = StrategyEngine()
        evaluator = engine.evaluate
    elif strategy in STRATEGY_REGISTRY:
        strategy_impl = STRATEGY_REGISTRY[strategy]()
        evaluator = strategy_impl.evaluate
    else:
        raise ValueError(
            f"Unknown strategy '{strategy}'. Choose consensus or one of "
            f"{', '.join(sorted(STRATEGY_REGISTRY))}"
        )

    signals: list[TradeSignal] = []
    atr_values: list[float | None] = []
    closes = frame["close"].tolist()
    for index in range(len(frame)):
        values = {
            name: _value_at(indicators[name], index) for name in indicators.columns
        }
        if strategy == "consensus":
            signals.append(evaluator(closes[index], values).signal)
        else:
            signals.append(evaluator(closes[index], values).signal)
        atr_values.append(values.get("atr_14"))
    return signals, atr_values


def simulate_signals(
    frame: pd.DataFrame,
    signals: list[TradeSignal],
    atr_values: list[float | None],
    *,
    strategy: str = "consensus",
    config: BacktestConfig | None = None,
) -> BacktestResult:
    """Run the fill/exit simulation for pre-computed per-bar signals."""
    config = config or BacktestConfig()
    cash = float(config.initial_cash)
    position: dict[str, Any] | None = None
    trades: list[BacktestTrade] = []
    equity_curve: list[dict[str, Any]] = []
    peak_equity = cash

    for index, bar in frame.iterrows():
        timestamp = bar["timestamp"].isoformat()
        signal = signals[index]

        if position is not None:
            exit_price, reason = _exit_triggered(bar, position)
            if exit_price is not None:
                cash = _close_position(
                    cash, position, exit_price, timestamp, reason, trades, config
                )
                position = None
            elif signal == TradeSignal.SELL:
                cash = _close_position(
                    cash, position, float(bar["close"]), timestamp, "signal", trades, config
                )
                position = None

        if position is None and signal == TradeSignal.BUY:
            atr = atr_values[index]
            if atr is not None and atr > 0:
                entry_price = float(bar["close"])
                stop_loss = entry_price - atr * config.stop_atr_multiple
                take_profit = entry_price + atr * config.take_profit_atr_multiple
                if stop_loss > 0:
                    equity = cash
                    risk_budget = equity * config.risk_per_trade
                    risk_per_share = entry_price - stop_loss
                    maximum_value = min(
                        risk_budget / risk_per_share * entry_price,
                        equity * config.max_position_pct,
                        cash,
                    )
                    quantity = max(0, floor(maximum_value / entry_price))
                    if quantity > 0:
                        cash -= quantity * entry_price + config.commission_per_trade
                        position = {
                            "entry_time": timestamp,
                            "entry_price": entry_price,
                            "quantity": quantity,
                            "stop_loss": stop_loss,
                            "take_profit": take_profit,
                            "entry_commission": config.commission_per_trade,
                        }

        position_value = (
            position["quantity"] * float(bar["close"]) if position is not None else 0.0
        )
        equity = cash + position_value
        peak_equity = max(peak_equity, equity)
        drawdown = (equity / peak_equity - 1) * 100 if peak_equity > 0 else 0.0
        equity_curve.append(
            {
                "timestamp": timestamp,
                "equity": round(equity, 2),
                "cash": round(cash, 2),
                "position_value": round(position_value, 2),
                "drawdown_pct": round(drawdown, 4),
            }
        )

    if position is not None:
        last = frame.iloc[-1]
        cash = _close_position(
            cash,
            position,
            float(last["close"]),
            last["timestamp"].isoformat(),
            "end_of_data",
            trades,
            config,
        )
        position = None
        if equity_curve:
            equity_curve[-1]["equity"] = round(cash, 2)
            equity_curve[-1]["cash"] = round(cash, 2)
            equity_curve[-1]["position_value"] = 0.0

    return _build_result(
        strategy=strategy,
        config=config,
        final_equity=cash,
        trades=trades,
        equity_curve=equity_curve,
        frame=frame,
    )


def run_backtest(
    bars: list[dict[str, Any]],
    *,
    strategy: str = "consensus",
    config: BacktestConfig | None = None,
) -> BacktestResult:
    """Convenience wrapper: prepare bars, generate signals, simulate."""
    frame = prepare_frame(bars)
    signals, atr_values = generate_signals(frame, strategy)
    return simulate_signals(
        frame, signals, atr_values, strategy=strategy, config=config
    )


def _exit_triggered(
    bar: pd.Series, position: dict[str, Any]
) -> tuple[float | None, str]:
    stop_loss = position["stop_loss"]
    take_profit = position["take_profit"]
    if float(bar["low"]) <= stop_loss:
        # Gap-down protection: fill at the open when it is already below the stop.
        return min(float(bar["open"]), stop_loss), "stop_loss"
    if take_profit is not None and float(bar["high"]) >= take_profit:
        # Gap-up protection: fill at the open when it is already above the target.
        return max(float(bar["open"]), take_profit), "take_profit"
    return None, ""


def _close_position(
    cash: float,
    position: dict[str, Any],
    exit_price: float,
    exit_time: str,
    reason: str,
    trades: list[BacktestTrade],
    config: BacktestConfig,
) -> float:
    quantity = int(position["quantity"])
    proceeds = quantity * exit_price - config.commission_per_trade
    cash += proceeds
    pnl = (
        (exit_price - position["entry_price"]) * quantity
        - position["entry_commission"]
        - config.commission_per_trade
    )
    trades.append(
        BacktestTrade(
            entry_time=position["entry_time"],
            exit_time=exit_time,
            entry_price=round(position["entry_price"], 4),
            exit_price=round(exit_price, 4),
            quantity=quantity,
            pnl=round(pnl, 2),
            return_pct=round(
                (exit_price / position["entry_price"] - 1) * 100, 4
            ),
            exit_reason=reason,
        )
    )
    return cash


def _build_result(
    *,
    strategy: str,
    config: BacktestConfig,
    final_equity: float,
    trades: list[BacktestTrade],
    equity_curve: list[dict[str, Any]],
    frame: pd.DataFrame,
) -> BacktestResult:
    initial = float(config.initial_cash)
    total_return = (final_equity / initial - 1) * 100 if initial > 0 else 0.0
    buy_hold = (
        (float(frame["close"].iloc[-1]) / float(frame["close"].iloc[0]) - 1) * 100
        if len(frame) > 1
        else 0.0
    )
    equity_series = pd.Series([point["equity"] for point in equity_curve], dtype=float)
    daily_returns = equity_series.pct_change().dropna()
    sharpe = None
    if len(daily_returns) > 1 and daily_returns.std(ddof=1) > 0:
        sharpe = float(
            daily_returns.mean() / daily_returns.std(ddof=1) * sqrt(252)
        )
    max_drawdown = min(
        (point["drawdown_pct"] for point in equity_curve), default=0.0
    )
    wins = [trade for trade in trades if trade.pnl > 0]
    losses = [trade for trade in trades if trade.pnl < 0]
    gross_profit = sum(trade.pnl for trade in wins)
    gross_loss = sum(trade.pnl for trade in losses)
    profit_factor = (
        gross_profit / abs(gross_loss) if gross_loss < 0 else None
    )
    years = max(len(equity_curve) / 252, 1 / 252)
    annualized = (
        (final_equity / initial) ** (1 / years) - 1
    ) * 100 if initial > 0 else 0.0
    exposure_bars = sum(1 for point in equity_curve if point["position_value"] > 0)
    return BacktestResult(
        strategy=strategy,
        initial_cash=initial,
        final_equity=round(final_equity, 2),
        total_return_pct=round(total_return, 4),
        annualized_return_pct=round(annualized, 4),
        buy_and_hold_return_pct=round(buy_hold, 4),
        max_drawdown_pct=round(max_drawdown, 4),
        sharpe_ratio=round(sharpe, 4) if sharpe is not None else None,
        win_rate_pct=round(len(wins) / len(trades) * 100, 2) if trades else 0.0,
        profit_factor=round(profit_factor, 4) if profit_factor is not None else None,
        total_trades=len(trades),
        wins=len(wins),
        losses=len(losses),
        average_trade_return_pct=(
            round(sum(trade.return_pct for trade in trades) / len(trades), 4)
            if trades
            else 0.0
        ),
        exposure_pct=round(
            exposure_bars / len(equity_curve) * 100 if equity_curve else 0.0, 2
        ),
        trades=[asdict(trade) for trade in trades],
        equity_curve=equity_curve,
    )


def _value_at(series: pd.Series, index: int) -> float | None:
    value = series.iloc[index]
    if pd.isna(value):
        return None
    return float(value)
